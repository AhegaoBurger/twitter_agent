# src/clients/telegram_client.py
"""
Telegram bot client for human-in-the-loop approval system.
Handles sending tweets for approval and processing human feedback.
"""

import asyncio
import json
import os
import signal
from typing import Optional, Dict, Any, Callable
from datetime import datetime, timedelta
import logging
from telegram import (
    Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
import config

logger = logging.getLogger(__name__)

# Global singleton instance
_telegram_client_instance = None
_instance_lock = asyncio.Lock()


class TelegramApprovalClient:
    """Manages the Telegram bot for tweet approval workflow."""

    _instance = None
    _initialized = False

    def __new__(cls):
        """Implement singleton pattern."""
        if cls._instance is None:
            cls._instance = super(TelegramApprovalClient, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize the Telegram bot client (only once)."""
        if TelegramApprovalClient._initialized:
            return

        self.bot_token = config.TELEGRAM_BOT_TOKEN
        self.approved_user_ids = config.TELEGRAM_APPROVED_USER_IDS
        self.approval_timeout_minutes = config.APPROVAL_TIMEOUT_MINUTES

        # Validate token
        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not configured")

        # Store pending approvals in memory
        self.pending_approvals: Dict[str, Dict[str, Any]] = {}
        self.approval_callbacks: Dict[str, Callable] = {}

        # Initialize the bot
        self.bot = Bot(token=self.bot_token)
        self.app: Optional[Application] = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.bot_thread = None
        self.is_running = False

        TelegramApprovalClient._initialized = True
        logger.info("TelegramApprovalClient singleton initialized")

    async def start_bot(self):
        """Start the Telegram bot in async mode."""
        if self.is_running:
            logger.warning("Bot is already running, skipping start")
            return

        if not self.bot_token:
            logger.error("Cannot start bot: TELEGRAM_BOT_TOKEN is not configured")
            return

        logger.info("Starting Telegram bot...")

        try:
            # Clean up any existing application
            if self.app:
                try:
                    await self.app.stop()
                    await self.app.shutdown()
                except Exception as e:
                    logger.warning(f"Error stopping existing app: {e}")

            self.app = Application.builder().token(self.bot_token).build()

            # Add command handlers
            self.app.add_handler(CommandHandler("start", self._handle_start))
            self.app.add_handler(CommandHandler("status", self._handle_status))
            self.app.add_handler(CommandHandler("help", self._handle_help))

            # Add callback query handler for button responses
            self.app.add_handler(CallbackQueryHandler(self._handle_button_callback))

            # Add message handler for feedback
            self.app.add_handler(MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                self._handle_feedback_message
            ))

            # Start polling with error handling
            await self.app.initialize()
            await self.app.start()

            if self.app.updater:
                await self.app.updater.start_polling(
                    drop_pending_updates=True,  # Drop any pending updates
                    allowed_updates=Update.ALL_TYPES
                )
                self.is_running = True
                logger.info("✅ Telegram bot started successfully and polling for updates")
            else:
                logger.error("Failed to start updater")
                self.is_running = False

        except Exception as e:
            logger.error(f"❌ Error starting Telegram bot: {e}")
            self.is_running = False
            # Don't raise here, just log the error

    def run_bot_async(self):
        """Run the bot in a separate thread."""
        if self.is_running:
            logger.warning("Bot is already running, skipping async start")
            return

        import threading

        def run_async_bot():
            try:
                self.loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self.loop)

                # Note: Signal handlers can only be set in main thread
                # So we skip them here and rely on proper cleanup instead

                self.loop.run_until_complete(self.start_bot())
                self.loop.run_forever()
            except Exception as e:
                logger.error(f"Error in bot thread: {e}")
            finally:
                self.is_running = False
                if self.loop:
                    try:
                        self.loop.close()
                    except:
                        pass

        self.bot_thread = threading.Thread(target=run_async_bot, daemon=True, name="TelegramBot")
        self.bot_thread.start()

        # Wait a bit to ensure the bot has started
        import time
        time.sleep(2)

        if self.is_running:
            logger.info("Telegram bot thread started successfully")
        else:
            logger.error("Telegram bot failed to start")

    async def _handle_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle the /start command."""
        if not update.effective_user:
            return

        user_id = update.effective_user.id

        if user_id not in self.approved_user_ids:
            if update.message:
                await update.message.reply_text(
                    "⛔ Unauthorized. Your user ID is not approved for this bot.\n"
                    f"Your ID: {user_id}"
                )
            return

        if update.message:
            await update.message.reply_text(
                "🦁 *Cecil DAO Tweet Approval Bot*\n\n"
                "I'll send you tweets for approval before they're posted.\n\n"
                "Commands:\n"
                "/status - Check pending approvals\n"
                "/help - Show this help message\n\n"
                "When you receive a tweet for approval, you can:\n"
                "✅ Approve - Post the tweet\n"
                "❌ Reject - Cancel the tweet\n"
                "✏️ Edit - Request changes\n",
                parse_mode=ParseMode.MARKDOWN
            )

    async def _handle_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle the /status command."""
        if not update.effective_user:
            return

        user_id = update.effective_user.id

        if user_id not in self.approved_user_ids:
            return

        if not self.pending_approvals:
            if update.message:
                await update.message.reply_text("No pending approvals at the moment.")
            return

        status_text = f"📊 *Pending Approvals:* {len(self.pending_approvals)}\n\n"

        for approval_id, data in self.pending_approvals.items():
            time_left = self._get_time_remaining(data['timestamp'])
            status_text += f"• ID: {approval_id[:8]}...\n"
            status_text += f"  Type: {data.get('post_type', 'unknown')}\n"
            status_text += f"  Time left: {time_left}\n\n"

        if update.message:
            await update.message.reply_text(status_text, parse_mode=ParseMode.MARKDOWN)

    async def _handle_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle the /help command."""
        await self._handle_start(update, context)

    async def _handle_button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle button callbacks for approval/rejection/edit."""
        query = update.callback_query
        if not query or not query.from_user:
            return

        user_id = query.from_user.id

        if user_id not in self.approved_user_ids:
            await query.answer("Unauthorized", show_alert=True)
            return

        await query.answer()

        # Parse callback data
        if not query.data:
            return

        data = json.loads(query.data)
        action = data['action']
        approval_id = data['id']

        if approval_id not in self.pending_approvals:
            await query.edit_message_text(
                "⏰ This approval request has expired or was already processed."
            )
            return

        approval_data = self.pending_approvals[approval_id]

        if action == 'approve':
            await self._handle_approval(query, approval_id, approval_data)
        elif action == 'reject':
            await self._handle_rejection(query, approval_id, approval_data)
        elif action == 'edit':
            await self._handle_edit_request(query, approval_id, approval_data)

    async def _handle_approval(self, query, approval_id: str, approval_data: Dict):
        """Handle tweet approval."""
        # Update message to show approval
        await query.edit_message_text(
            f"✅ *APPROVED*\n\n"
            f"{approval_data['content']}\n\n"
            f"_Tweet will be posted to X shortly._",
            parse_mode=ParseMode.MARKDOWN
        )

        # Execute callback if exists
        if approval_id in self.approval_callbacks:
            self.approval_callbacks[approval_id]('approved', None)

        # Clean up
        del self.pending_approvals[approval_id]
        if approval_id in self.approval_callbacks:
            del self.approval_callbacks[approval_id]

        logger.info(f"Tweet approved: {approval_id}")

    async def _handle_rejection(self, query, approval_id: str, approval_data: Dict):
        """Handle tweet rejection."""
        # Update message to show rejection
        await query.edit_message_text(
            f"❌ *REJECTED*\n\n"
            f"~~{approval_data['content']}~~\n\n"
            f"_This tweet will not be posted._",
            parse_mode=ParseMode.MARKDOWN
        )

        # Execute callback if exists
        if approval_id in self.approval_callbacks:
            self.approval_callbacks[approval_id]('rejected', None)

        # Clean up
        del self.pending_approvals[approval_id]
        if approval_id in self.approval_callbacks:
            del self.approval_callbacks[approval_id]

        logger.info(f"Tweet rejected: {approval_id}")

    async def _handle_edit_request(self, query, approval_id: str, approval_data: Dict):
        """Handle edit request."""
        # Store that we're waiting for feedback
        approval_data['awaiting_feedback'] = True
        approval_data['feedback_chat_id'] = query.message.chat_id

        await query.edit_message_text(
            f"✏️ *EDIT REQUESTED*\n\n"
            f"Current tweet:\n{approval_data['content']}\n\n"
            f"Please reply with your feedback or suggested changes.\n"
            f"_Type your message and send it._",
            parse_mode=ParseMode.MARKDOWN
        )

        logger.info(f"Edit requested for: {approval_id}")

    async def _handle_feedback_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle feedback messages for tweets awaiting edits."""
        if not update.effective_user:
            return

        user_id = update.effective_user.id

        if user_id not in self.approved_user_ids:
            return

        if not update.message:
            return

        # Find approval awaiting feedback from this chat
        chat_id = update.message.chat_id
        approval_id = None
        approval_data = None

        for aid, data in self.pending_approvals.items():
            if (data.get('awaiting_feedback') and
                data.get('feedback_chat_id') == chat_id):
                approval_id = aid
                approval_data = data
                break

        if not approval_id or not update.message.text:
            # No pending feedback request
            return

        feedback = update.message.text

        # Send confirmation
        await update.message.reply_text(
            f"📝 *Feedback Received*\n\n"
            f"Your feedback:\n_{feedback}_\n\n"
            f"The bot will regenerate the tweet based on your input.",
            parse_mode=ParseMode.MARKDOWN
        )

        # Execute callback with feedback
        if approval_id in self.approval_callbacks:
            self.approval_callbacks[approval_id]('feedback', feedback)

        # Clean up
        del self.pending_approvals[approval_id]
        if approval_id in self.approval_callbacks:
            del self.approval_callbacks[approval_id]

        logger.info(f"Feedback received for: {approval_id}")

    def request_approval(
        self,
        content: str,
        post_type: str,
        metadata: Optional[Dict] = None,
        callback: Optional[Callable] = None
    ) -> str:
        """
        Send a tweet for approval via Telegram.

        Args:
            content: The tweet content to approve
            post_type: Type of post (news_triggered, scheduled, etc.)
            metadata: Additional metadata about the tweet
            callback: Function to call with approval result

        Returns:
            Approval ID for tracking
        """
        import uuid
        import hashlib

        # Generate unique approval ID
        approval_id = hashlib.md5(
            f"{content}{datetime.now().isoformat()}".encode()
        ).hexdigest()[:12]

        # Store approval data
        self.pending_approvals[approval_id] = {
            'content': content,
            'post_type': post_type,
            'metadata': metadata or {},
            'timestamp': datetime.now(),
            'awaiting_feedback': False
        }

        if callback:
            self.approval_callbacks[approval_id] = callback

        # Send approval request asynchronously
        if self.loop and self.is_running:
            try:
                asyncio.run_coroutine_threadsafe(
                    self._send_approval_request(approval_id),
                    self.loop
                )
            except Exception as e:
                logger.error(f"Error sending approval request: {e}")
        else:
            logger.error("Bot loop not initialized or not running. Cannot send approval request.")

        return approval_id

    async def _send_approval_request(self, approval_id: str):
        """Send the actual approval request message."""
        data = self.pending_approvals[approval_id]

        # Format the message
        message_text = self._format_approval_message(data)

        # Create inline keyboard
        keyboard = self._create_approval_keyboard(approval_id)

        # Send to all approved users
        for user_id in self.approved_user_ids:
            try:
                await self.bot.send_message(
                    chat_id=user_id,
                    text=message_text,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=keyboard
                )
                logger.info(f"Approval request sent to user {user_id}")
            except Exception as e:
                logger.error(f"Failed to send approval to user {user_id}: {e}")

    def _format_approval_message(self, data: Dict) -> str:
        """Format the approval message with tweet details."""
        content = data['content']
        post_type = data['post_type']
        metadata = data.get('metadata', {})

        # Calculate character count
        char_count = len(content)

        # Format post type nicely with specific handling for proactive engagements
        type_emoji = {
            'news_triggered': '📰',
            'scheduled': '⏰',
            'weekly_thread': '🧵',
            'weekly_poll': '📊',
            'mention_reply': '💬',
            'timeline_engagement': '👀',
            'timeline_engagement_revised': '👀',
            'hashtag_engagement': '#️⃣',
            'hashtag_engagement_revised': '#️⃣'
        }.get(post_type, '📝')

        message = f"{type_emoji} *New Tweet for Approval*\n\n"
        message += f"*Type:* {post_type.replace('_', ' ').title()}\n"
        message += f"*Length:* {char_count}/280 characters\n"

        # Handle proactive engagement context
        if post_type in ['timeline_engagement', 'timeline_engagement_revised']:
            message += f"\n🔄 *Replying to Timeline Tweet:*\n"
            if metadata.get('original_tweet'):
                message += f"_{metadata['original_tweet'][:200]}{'...' if len(metadata.get('original_tweet', '')) > 200 else ''}_\n"
            if metadata.get('author_id'):
                message += f"*From User ID:* {metadata['author_id']}\n"

        elif post_type in ['hashtag_engagement', 'hashtag_engagement_revised']:
            message += f"\n🔄 *Replying to Hashtag Tweet:*\n"
            if metadata.get('hashtag'):
                message += f"*Hashtag:* {metadata['hashtag']}\n"
            if metadata.get('original_tweet'):
                message += f"_{metadata['original_tweet'][:200]}{'...' if len(metadata.get('original_tweet', '')) > 200 else ''}_\n"
            if metadata.get('tweet_metrics'):
                metrics = metadata['tweet_metrics']
                message += f"*Tweet Stats:* {metrics.get('likes', 0)} likes, {metrics.get('retweets', 0)} retweets\n"

        # Add other metadata
        if metadata.get('source_url') and post_type not in ['timeline_engagement', 'hashtag_engagement',
                                                             'timeline_engagement_revised', 'hashtag_engagement_revised']:
            message += f"*Source:* [Article/Link]({metadata['source_url']})\n"
        elif metadata.get('source_url'):
            message += f"*Original Tweet:* [View on X]({metadata['source_url']})\n"

        if metadata.get('image_url'):
            message += f"*Image:* [Generated Image]({metadata['image_url']})\n"

        message += f"\n📝 *Content:*\n\n{content}\n\n"

        # Add context-specific notes
        if post_type in ['timeline_engagement', 'timeline_engagement_revised']:
            message += "ℹ️ _This is a proactive reply to a followed account's tweet_\n"
        elif post_type in ['hashtag_engagement', 'hashtag_engagement_revised']:
            message += "ℹ️ _This is a proactive reply to a tweet found via hashtag search_\n"

        # Add timeout warning
        timeout_time = self.approval_timeout_minutes
        message += f"\n⏱️ _This request will expire in {timeout_time} minutes_"

        return message

    def _create_approval_keyboard(self, approval_id: str) -> InlineKeyboardMarkup:
        """Create inline keyboard for approval actions."""
        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Approve",
                    callback_data=json.dumps({'action': 'approve', 'id': approval_id})
                ),
                InlineKeyboardButton(
                    "❌ Reject",
                    callback_data=json.dumps({'action': 'reject', 'id': approval_id})
                )
            ],
            [
                InlineKeyboardButton(
                    "✏️ Request Edit",
                    callback_data=json.dumps({'action': 'edit', 'id': approval_id})
                )
            ]
        ]
        return InlineKeyboardMarkup(keyboard)

    def _get_time_remaining(self, timestamp: datetime) -> str:
        """Get human-readable time remaining for approval."""
        elapsed = datetime.now() - timestamp
        remaining = timedelta(minutes=self.approval_timeout_minutes) - elapsed

        if remaining.total_seconds() <= 0:
            return "Expired"

        minutes = int(remaining.total_seconds() / 60)
        if minutes > 60:
            return f"{minutes // 60}h {minutes % 60}m"
        return f"{minutes}m"

    def check_approval_timeout(self, approval_id: str) -> bool:
        """Check if an approval request has timed out."""
        if approval_id not in self.pending_approvals:
            return True

        data = self.pending_approvals[approval_id]
        elapsed = datetime.now() - data['timestamp']

        return elapsed.total_seconds() > (self.approval_timeout_minutes * 60)

    def cleanup_expired_approvals(self):
        """Remove expired approval requests."""
        expired = []
        for approval_id, data in self.pending_approvals.items():
            if self.check_approval_timeout(approval_id):
                expired.append(approval_id)

        for approval_id in expired:
            if approval_id in self.approval_callbacks:
                # Call callback with timeout status
                self.approval_callbacks[approval_id]('timeout', None)
                del self.approval_callbacks[approval_id]
            del self.pending_approvals[approval_id]

        if expired:
            logger.info(f"Cleaned up {len(expired)} expired approvals")

    def stop_bot(self):
        """Stop the Telegram bot."""
        if not self.is_running:
            logger.info("Bot is not running, nothing to stop")
            return

        logger.info("Stopping Telegram bot...")
        self.is_running = False

        if self.app and self.loop:
            try:
                # Stop the application
                future = asyncio.run_coroutine_threadsafe(
                    self._stop_app(),
                    self.loop
                )
                future.result(timeout=5)  # Wait max 5 seconds
            except Exception as e:
                logger.error(f"Error stopping bot: {e}")
            finally:
                if self.loop:
                    self.loop.stop()

        logger.info("Telegram bot stopped")

    async def _stop_app(self):
        """Stop the application gracefully."""
        if self.app:
            try:
                if self.app.updater:
                    await self.app.updater.stop()
                await self.app.stop()
                await self.app.shutdown()
            except Exception as e:
                logger.warning(f"Error during app shutdown: {e}")


# Global function to get singleton instance
def get_telegram_client() -> TelegramApprovalClient:
    """Get the singleton Telegram client instance."""
    global _telegram_client_instance
    if _telegram_client_instance is None:
        _telegram_client_instance = TelegramApprovalClient()
    return _telegram_client_instance
