# src/bot.py
from clients.db_client import SupabaseClient
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
from services.timeline_monitor import TimelineMonitor
from services.hashtag_monitor import HashtagMonitor
import config
import utils

class CecilDAOBot:
    def __init__(self):
        self.db_client = SupabaseClient()
        self.twitter_client = TwitterClient()
        self.llm_client = LLMClient()
        self.news_monitor = NewsMonitor(self.db_client)
        self.content_generator = ContentGenerator(self.db_client, self.llm_client)
        self.timeline_monitor = TimelineMonitor(self.db_client, self.twitter_client, self.llm_client)
        self.hashtag_monitor = HashtagMonitor(self.db_client, self.twitter_client, self.llm_client)

    def _process_mentions(self):
        """Handle mention replies."""
        print("--- Starting Mention Processing ---")
        last_id = self.db_client.get_last_processed_mention_id()
        mentions = self.twitter_client.get_mentions(since_id=last_id)

        if not mentions:
            print("No new mentions found.")
            return

        replies_sent = 0
        for mention in reversed(mentions): # Process oldest first
            if self.db_client.is_mention_processed(str(mention.id)):
                continue

            if replies_sent >= config.MAX_REPLIES_PER_CYCLE:
                print("Max replies per cycle reached.")
                break

            print(f"Processing mention {mention.id} from @{mention.author_id}")
            reply_content = self.llm_client.generate_reply(mention.text)
            response = self.twitter_client.post_reply(reply_content, str(mention.id))

            if response and hasattr(response, 'data') and getattr(response, 'data', None):
                tweet_data = getattr(response, 'data', {})
                if isinstance(tweet_data, dict) and 'id' in tweet_data:
                    reply_id = tweet_data['id']
                else:
                    continue
                self.db_client.log_processed_mention(
                    str(mention.id), str(mention.conversation_id), reply_id, reply_content
                )
                replies_sent += 1

        print("--- Finished Mention Processing ---")

    def _generate_original_content(self):
        """Check for and create news-triggered, scheduled posts, or polls."""
        print("--- Starting Original Content Generation ---")

        content = None
        post_type = None
        source_url = None
        image_url = None
        poll_data = None

        # 1. Prioritize news-triggered content
        post_data = self.content_generator.create_post_from_signal()
        if post_data:
            content, post_type, source_url, image_url = post_data
        else:
            # 2. Check for weekly poll
            poll_result = self.content_generator.create_poll()
            if poll_result:
                poll_data, post_type = poll_result
            else:
                # 3. If no poll, check for scheduled content
                scheduled_data = self.content_generator.create_scheduled_post()
                if scheduled_data:
                    content, post_type, image_url = scheduled_data
                    source_url = None

        # Handle poll posting
        if poll_data is not None and post_type is not None:
            question = poll_data.get('question', '')
            options = poll_data.get('options', [])

            if question and len(options) >= 2:
                poll_content_hash = utils.create_hash(question + '|' + '|'.join(options))
                if not self.db_client.is_content_hash_posted(poll_content_hash):
                    response = self.twitter_client.post_poll(question, options)
                    if response and hasattr(response, 'data') and getattr(response, 'data', None):
                        tweet_data = getattr(response, 'data', {})
                        if isinstance(tweet_data, dict) and 'id' in tweet_data:
                            self.db_client.log_posted_tweet(
                                poll_content_hash, post_type, tweet_data['id'],
                                f"POLL: {question} | Options: {', '.join(options)}", None, None
                            )
                else:
                    print("Generated poll was a duplicate. Skipping post.")
            else:
                print("Invalid poll data generated. Skipping post.")
        # Handle regular content posting
        elif content is not None and post_type is not None:
            content_hash = utils.create_hash(content)
            if not self.db_client.is_content_hash_posted(content_hash):
                # Post with image if available, otherwise post normally
                if image_url:
                    print(f"Posting tweet with generated image: {image_url}")
                    response = self.twitter_client.post_tweet_with_image(content, image_url)
                else:
                    response = self.twitter_client.post_tweet(content)

                if response and hasattr(response, 'data') and getattr(response, 'data', None):
                    tweet_data = getattr(response, 'data', {})
                    if isinstance(tweet_data, dict) and 'id' in tweet_data:
                        self.db_client.log_posted_tweet(
                            content_hash, post_type, tweet_data['id'], content, source_url, image_url
                        )
            else:
                print("Generated content was a duplicate. Skipping post.")
        else:
            print("No new original content to post at this time.")

        print("--- Finished Original Content Generation ---")


    def execute_cycle(self):
        """Main 5-minute cycle execution."""
        if not config.BOT_ENABLED:
            print("Bot is disabled via config. Skipping cycle.")
            return

        # The spec implies news checking should happen more frequently,
        # but for simplicity, we can bundle it in the main cycle.
        # For true 15-min checks, it would need its own scheduler job.
        self.news_monitor.check_signals()

        self._process_mentions()
        self._generate_original_content()

        # --- Add new proactive features at the end of the cycle ---
        # self.timeline_monitor.check_timelines()
        # self.hashtag_monitor.check_hashtags()

        print("--- Cycle Finished ---")
