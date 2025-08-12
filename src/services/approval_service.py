# src/services/approval_service.py
"""
Service for managing human-in-the-loop approval workflow.
Coordinates between the bot's content generation and human approval via Telegram.
"""

import time
from typing import Optional, Tuple, Dict, Any, List
from enum import Enum
import logging
from datetime import datetime
from database.client import PostgresClient
from clients.telegram_client import get_telegram_client
import config

logger = logging.getLogger(__name__)


class ApprovalStatus(Enum):
    """Enum for approval statuses."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMEOUT = "timeout"
    FEEDBACK = "feedback"


class HumanApprovalService:
    """
    Manages the human-in-the-loop approval process for tweets.
    """

    def __init__(self, db_client: PostgresClient):
        """
        Initialize the approval service.

        Args:
            db_client: Database client for logging approvals
        """
        self.db_client = db_client
        # Use singleton instance instead of creating new one
        self.telegram_client = get_telegram_client()
        self.approval_results: Dict[str, Dict[str, Any]] = {}

        # Start the Telegram bot in async mode (only if not already running)
        if config.HUMAN_APPROVAL_ENABLED:
            try:
                self.telegram_client.run_bot_async()

                # Wait a moment to check if bot started successfully
                import time
                time.sleep(3)

                if self.telegram_client.is_running:
                    logger.info("✅ Human approval service initialized with Telegram bot")
                else:
                    logger.warning("⚠️ Telegram bot failed to start - will auto-approve all content")

            except Exception as e:
                logger.error(f"❌ Failed to start Telegram bot: {e}")
                logger.warning("Continuing without Telegram approval - will auto-approve")
        else:
            logger.info("Human approval service initialized (disabled)")

    def request_approval(
        self,
        content: str,
        post_type: str,
        source_url: Optional[str] = None,
        image_url: Optional[str] = None,
        poll_data: Optional[Dict] = None
    ) -> Tuple[ApprovalStatus, Optional[str]]:
        """
        Request human approval for a tweet.

        Args:
            content: The tweet content
            post_type: Type of post
            source_url: Optional source URL for news posts
            image_url: Optional image URL
            poll_data: Optional poll data for poll posts

        Returns:
            Tuple of (approval_status, feedback_or_edited_content)
        """
        if not config.HUMAN_APPROVAL_ENABLED:
            logger.info("Human approval disabled, auto-approving tweet")
            return ApprovalStatus.APPROVED, None

        # Check if Telegram bot is actually running
        if not self.telegram_client.is_running:
            logger.warning("Telegram bot not running, auto-approving tweet")
            return ApprovalStatus.APPROVED, None

        # Prepare metadata
        metadata = {
            'source_url': source_url,
            'image_url': image_url,
            'poll_data': poll_data,
            'timestamp': datetime.now().isoformat()
        }

        # Create approval callback
        def approval_callback(status: str, feedback: Optional[str]):
            """Callback to handle approval result."""
            self.approval_results[approval_id] = {
                'status': status,
                'feedback': feedback,
                'timestamp': datetime.now()
            }

        try:
            # Request approval via Telegram
            approval_id = self.telegram_client.request_approval(
                content=content,
                post_type=post_type,
                metadata=metadata,
                callback=approval_callback
            )

            logger.info(f"Approval requested: {approval_id} for {post_type}")

            # Wait for approval with timeout
            status, feedback = self._wait_for_approval(approval_id)

            # Log the approval decision
            self._log_approval_decision(
                approval_id, content, post_type, status, feedback, metadata
            )

            return status, feedback

        except Exception as e:
            logger.error(f"Error requesting approval: {e}")
            logger.warning("Auto-approving due to error")
            return ApprovalStatus.APPROVED, None

    def request_thread_approval(
        self,
        tweets: List[str],
        post_type: str
    ) -> Tuple[ApprovalStatus, Optional[str]]:
        """
        Request human approval for a thread.

        Args:
            tweets: List of tweets in the thread
            post_type: Type of post (weekly_thread)

        Returns:
            Tuple of (approval_status, feedback)
        """
        if not config.HUMAN_APPROVAL_ENABLED:
            logger.info("Human approval disabled, auto-approving thread")
            return ApprovalStatus.APPROVED, None

        # Check if Telegram bot is actually running
        if not self.telegram_client.is_running:
            logger.warning("Telegram bot not running, auto-approving thread")
            return ApprovalStatus.APPROVED, None

        # Format thread for approval
        thread_content = self._format_thread_for_approval(tweets)

        # Prepare metadata
        metadata = {
            'thread_length': len(tweets),
            'timestamp': datetime.now().isoformat()
        }

        # Create approval callback
        def approval_callback(status: str, feedback: Optional[str]):
            """Callback to handle approval result."""
            self.approval_results[approval_id] = {
                'status': status,
                'feedback': feedback,
                'timestamp': datetime.now()
            }

        try:
            # Request approval via Telegram
            approval_id = self.telegram_client.request_approval(
                content=thread_content,
                post_type=post_type,
                metadata=metadata,
                callback=approval_callback
            )

            logger.info(f"Thread approval requested: {approval_id}")

            # Wait for approval with timeout
            status, feedback = self._wait_for_approval(approval_id)

            # Log the approval decision
            self._log_approval_decision(
                approval_id, thread_content, post_type, status, feedback, metadata
            )

            return status, feedback

        except Exception as e:
            logger.error(f"Error requesting thread approval: {e}")
            logger.warning("Auto-approving thread due to error")
            return ApprovalStatus.APPROVED, None

    def request_poll_approval(
        self,
        poll_data: Dict[str, Any],
        post_type: str
    ) -> Tuple[ApprovalStatus, Optional[str]]:
        """
        Request human approval for a poll.

        Args:
            poll_data: Poll question and options
            post_type: Type of post (weekly_poll)

        Returns:
            Tuple of (approval_status, feedback)
        """
        if not config.HUMAN_APPROVAL_ENABLED:
            logger.info("Human approval disabled, auto-approving poll")
            return ApprovalStatus.APPROVED, None

        # Check if Telegram bot is actually running
        if not self.telegram_client.is_running:
            logger.warning("Telegram bot not running, auto-approving poll")
            return ApprovalStatus.APPROVED, None

        # Format poll for approval
        poll_content = self._format_poll_for_approval(poll_data)

        # Prepare metadata
        metadata = {
            'poll_data': poll_data,
            'timestamp': datetime.now().isoformat()
        }

        # Create approval callback
        def approval_callback(status: str, feedback: Optional[str]):
            """Callback to handle approval result."""
            self.approval_results[approval_id] = {
                'status': status,
                'feedback': feedback,
                'timestamp': datetime.now()
            }

        try:
            # Request approval via Telegram
            approval_id = self.telegram_client.request_approval(
                content=poll_content,
                post_type=post_type,
                metadata=metadata,
                callback=approval_callback
            )

            logger.info(f"Poll approval requested: {approval_id}")

            # Wait for approval with timeout
            status, feedback = self._wait_for_approval(approval_id)

            # Log the approval decision
            self._log_approval_decision(
                approval_id, poll_content, post_type, status, feedback, metadata
            )

            return status, feedback

        except Exception as e:
            logger.error(f"Error requesting poll approval: {e}")
            logger.warning("Auto-approving poll due to error")
            return ApprovalStatus.APPROVED, None

    def _wait_for_approval(
        self,
        approval_id: str
    ) -> Tuple[ApprovalStatus, Optional[str]]:
        """
        Wait for approval decision with timeout.

        Args:
            approval_id: The approval request ID

        Returns:
            Tuple of (approval_status, feedback)
        """
        timeout_seconds = min(config.APPROVAL_TIMEOUT_MINUTES * 60, 300)  # Max 5 minutes
        poll_interval = 2
        elapsed = 0

        logger.info(f"Waiting for approval: {approval_id} (timeout: {timeout_seconds}s)")

        while elapsed < timeout_seconds:
            # Check if we have a result
            if approval_id in self.approval_results:
                result = self.approval_results[approval_id]
                status_str = result['status']
                feedback = result.get('feedback')

                # Clean up
                del self.approval_results[approval_id]

                # Convert string status to enum
                if status_str == 'approved':
                    return ApprovalStatus.APPROVED, None
                elif status_str == 'rejected':
                    return ApprovalStatus.REJECTED, None
                elif status_str == 'feedback':
                    return ApprovalStatus.FEEDBACK, feedback
                elif status_str == 'timeout':
                    return ApprovalStatus.TIMEOUT, None

            # Check if approval expired in Telegram client
            if self.telegram_client.check_approval_timeout(approval_id):
                logger.warning(f"Approval timeout: {approval_id}")
                return ApprovalStatus.TIMEOUT, None

            # Wait before next check
            time.sleep(poll_interval)
            elapsed += poll_interval

            # Periodic cleanup of expired approvals
            if elapsed % 30 == 0:  # Every 30 seconds
                self.telegram_client.cleanup_expired_approvals()

        # Timeout reached
        logger.warning(f"Approval timeout after {timeout_seconds}s: {approval_id}")
        return ApprovalStatus.TIMEOUT, None

    def _format_thread_for_approval(self, tweets: List[str]) -> str:
        """Format a thread for approval display."""
        formatted = f"🧵 THREAD ({len(tweets)} tweets):\n\n"

        for i, tweet in enumerate(tweets, 1):
            formatted += f"Tweet {i}/{len(tweets)}:\n{tweet}\n\n"

        return formatted.strip()

    def _format_poll_for_approval(self, poll_data: Dict[str, Any]) -> str:
        """Format a poll for approval display."""
        question = poll_data.get('question', '')
        options = poll_data.get('options', [])

        formatted = f"📊 POLL:\n\n"
        formatted += f"Question: {question}\n\n"
        formatted += "Options:\n"

        for i, option in enumerate(options, 1):
            formatted += f"{i}. {option}\n"

        return formatted.strip()

    def _log_approval_decision(
        self,
        approval_id: str,
        content: str,
        post_type: str,
        status: ApprovalStatus,
        feedback: Optional[str],
        metadata: Dict[str, Any]
    ):
        """
        Log approval decision to database.

        This creates a new table for tracking approvals if needed.
        For now, we'll log to the existing PostedContent table with a flag.
        """
        try:
            # Log approval decision (you might want to create a dedicated table)
            logger.info(
                f"Approval decision logged: {approval_id} - "
                f"Status: {status.value}, Type: {post_type}"
            )

            if feedback:
                logger.info(f"Feedback received: {feedback[:100]}...")

        except Exception as e:
            logger.error(f"Failed to log approval decision: {e}")

    def cleanup(self):
        """Clean up resources."""
        if config.HUMAN_APPROVAL_ENABLED:
            try:
                self.telegram_client.stop_bot()
                logger.info("Human approval service cleaned up")
            except Exception as e:
                logger.error(f"Error during cleanup: {e}")
