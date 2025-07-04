# src/bot.py
from clients.db_client import PostgresClient
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
from services.timeline_monitor import TimelineMonitor
from services.hashtag_monitor import HashtagMonitor
import config
import utils
import time
import traceback
from typing import List


class CecilDAOBot:
    def __init__(self):
        self.db_client = PostgresClient()
        self.twitter_client = TwitterClient()
        self.llm_client = LLMClient()
        self.news_monitor = NewsMonitor(self.db_client)
        self.content_generator = ContentGenerator(self.db_client, self.llm_client)
        self.timeline_monitor = TimelineMonitor(
            self.db_client, self.twitter_client, self.llm_client
        )
        self.hashtag_monitor = HashtagMonitor(
            self.db_client, self.twitter_client, self.llm_client
        )

    def _process_mentions(self):
        """Handle mention replies."""
        print("--- Starting Mention Processing ---")
        try:
            last_id = self.db_client.get_last_processed_mention_id()
            mentions = self.twitter_client.get_mentions(since_id=last_id)

            if not mentions:
                print("No new mentions found.")
                return

            replies_sent = 0
            for mention in reversed(mentions):  # Process oldest first
                try:
                    if self.db_client.is_mention_processed(str(mention.id)):
                        continue

                    if replies_sent >= config.MAX_REPLIES_PER_CYCLE:
                        print("Max replies per cycle reached.")
                        break

                    print(f"Processing mention {mention.id} from @{mention.author_id}")
                    reply_content = self.llm_client.generate_reply(mention.text)
                    response = self.twitter_client.post_reply(
                        reply_content, str(mention.id)
                    )

                    if (
                        response
                        and hasattr(response, "data")
                        and getattr(response, "data", None)
                    ):
                        tweet_data = getattr(response, "data", {})
                        if isinstance(tweet_data, dict) and "id" in tweet_data:
                            reply_id = tweet_data["id"]
                        else:
                            continue
                        self.db_client.log_processed_mention(
                            str(mention.id),
                            str(mention.conversation_id),
                            reply_id,
                            reply_content,
                        )
                        replies_sent += 1

                except Exception as e:
                    print(f"Error processing mention {mention.id}: {e}")
                    continue

        except Exception as e:
            print(f"Error in mention processing: {e}")
            traceback.print_exc()

        print("--- Finished Mention Processing ---")

    def _generate_original_content(self):
        """Check for and create news-triggered, scheduled posts, or polls."""
        print("--- Starting Original Content Generation ---")

        try:
            content_result = self._try_generate_content()
            if content_result:
                if content_result[0] == "poll":
                    self._handle_poll_posting(content_result[1], content_result[2])
                elif content_result[0] == "thread":
                    self._post_thread(content_result[1], content_result[2])
                else:
                    self._handle_regular_content_posting(*content_result)
            else:
                print("No new original content to post at this time.")
        except Exception as e:
            print(f"Error in original content generation: {e}")
            traceback.print_exc()

        print("--- Finished Original Content Generation ---")

    def _try_generate_content(self):
        """Try to generate content in priority order. Returns tuple or None."""
        try:
            # 1. Prioritize news-triggered content
            post_data = self.content_generator.create_post_from_signal()
            if post_data:
                content, post_type, source_url, image_url = post_data
                return ("content", content, post_type, source_url, image_url)

            # 2. Check for weekly thread
            thread_result = self.content_generator.create_thread()
            if thread_result:
                thread_tweets, post_type = thread_result
                return ("thread", thread_tweets, post_type)

            # 3. Check for weekly poll
            poll_result = self.content_generator.create_poll()
            if poll_result:
                poll_data, post_type = poll_result
                return ("poll", poll_data, post_type)

            # 4. Check for scheduled content
            scheduled_data = self.content_generator.create_scheduled_post()
            if scheduled_data:
                content, post_type, image_url = scheduled_data
                return ("content", content, post_type, None, image_url)

            return None
        except Exception as e:
            print(f"Error trying to generate content: {e}")
            return None

    def _handle_poll_posting(self, poll_data, post_type):
        """Handle posting of poll content."""
        question = poll_data.get("question", "")
        options = poll_data.get("options", [])

        if not question or len(options) < 2:
            print("Invalid poll data generated. Skipping post.")
            return

        poll_content_hash = utils.create_hash(question + "|" + "|".join(options))
        if self.db_client.is_content_hash_posted(poll_content_hash):
            print("Generated poll was a duplicate. Skipping post.")
            return

        response = self.twitter_client.post_poll(question, options)
        if response and hasattr(response, "data") and getattr(response, "data", None):
            tweet_data = getattr(response, "data", {})
            if isinstance(tweet_data, dict) and "id" in tweet_data:
                self.db_client.log_posted_tweet(
                    poll_content_hash,
                    post_type,
                    tweet_data["id"],
                    f"POLL: {question} | Options: {', '.join(options)}",
                    None,
                    None,
                )

    def _handle_regular_content_posting(
        self, content_type, content, post_type, source_url, image_url
    ):
        """Handle posting of regular content."""
        content_hash = utils.create_hash(content)
        if self.db_client.is_content_hash_posted(content_hash):
            print("Generated content was a duplicate. Skipping post.")
            return

        if image_url:
            print(f"Posting tweet with generated image: {image_url}")
            response = self.twitter_client.post_tweet_with_image(content, image_url)
        else:
            response = self.twitter_client.post_tweet(content)

        if response and hasattr(response, "data") and getattr(response, "data", None):
            tweet_data = getattr(response, "data", {})
            if isinstance(tweet_data, dict) and "id" in tweet_data:
                self.db_client.log_posted_tweet(
                    content_hash,
                    post_type,
                    tweet_data["id"],
                    content,
                    source_url,
                    image_url,
                )

    def _post_thread(self, tweets: List[str], post_type: str):
        """Post a thread and log it to the database."""
        if not tweets:
            print("No tweets provided for thread")
            return

        # Create a content hash for the entire thread
        thread_content = " | ".join(tweets)
        content_hash = utils.create_hash(thread_content)

        # Check if this thread has already been posted
        if self.db_client.is_content_hash_posted(content_hash):
            print("Generated thread was a duplicate. Skipping post.")
            return

        # Post the thread
        print(f"Posting thread with {len(tweets)} tweets")
        responses = self.twitter_client.post_thread(tweets)

        if responses:
            # Extract tweet IDs from responses
            tweet_ids = []
            for response in responses:
                if (
                    response
                    and hasattr(response, "data")
                    and getattr(response, "data", None)
                ):
                    tweet_data = getattr(response, "data", {})
                    if isinstance(tweet_data, dict) and "id" in tweet_data:
                        tweet_ids.append(tweet_data["id"])

            if tweet_ids:
                # Log the thread to the database
                self.db_client.log_thread_post(
                    content_hash, post_type, tweet_ids, tweets
                )
                print(
                    f"Successfully posted and logged thread with {len(tweet_ids)} tweets"
                )
            else:
                print("Failed to extract tweet IDs from thread responses")
        else:
            print("Failed to post thread")

    def execute_cycle(self):
        """Main cycle execution with timeout protection."""
        start_time = time.time()
        cycle_timeout = config.CYCLE_INTERVAL_MINUTES * 60 * 0.9  # 90% of cycle time

        if not config.BOT_ENABLED:
            print("Bot is disabled via config. Skipping cycle.")
            return

        try:
            # The spec implies news checking should happen more frequently,
            # but for simplicity, we can bundle it in the main cycle.
            # For true 15-min checks, it would need its own scheduler job.
            if time.time() - start_time < cycle_timeout:
                self.news_monitor.check_signals()

            if time.time() - start_time < cycle_timeout:
                self._process_mentions()

            if time.time() - start_time < cycle_timeout:
                self._generate_original_content()

            # --- Add new proactive features at the end of the cycle ---
            # if time.time() - start_time < cycle_timeout:
            #     self.timeline_monitor.check_timelines()
            # if time.time() - start_time < cycle_timeout:
            #     self.hashtag_monitor.check_hashtags()

        except Exception as e:
            print(f"Error in cycle execution: {e}")
            traceback.print_exc()
        finally:
            elapsed_time = time.time() - start_time
            print(f"--- Cycle Finished in {elapsed_time:.2f} seconds ---")
            if elapsed_time > cycle_timeout:
                print(
                    f"WARNING: Cycle took longer than expected ({elapsed_time:.2f}s > {cycle_timeout:.2f}s)"
                )
