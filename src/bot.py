# src/bot.py
# Modified version with human approval integration
from database.client import PostgresClient
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
from services.timeline_monitor import TimelineMonitor
from services.hashtag_monitor import HashtagMonitor
from services.approval_service import HumanApprovalService, ApprovalStatus
import config
import utils
import time
import traceback
from typing import List, Optional, Tuple, Dict, Any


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
        # Initialize human approval service
        self.approval_service = HumanApprovalService(self.db_client)

    def _process_mentions(self):
        """Handle mention replies with optional human approval."""
        print("--- Starting Mention Processing ---")
        try:
            last_id = self.db_client.get_last_processed_mention_id()

            # Use the improved get_mentions that handles rate limits gracefully
            mentions = self.twitter_client.get_mentions(since_id=last_id)

            if mentions is None:
                # This could be due to rate limit or error
                print("Could not fetch mentions (likely rate limited). Continuing with other tasks.")
                return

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

                    # Request human approval for the reply if enabled
                    if config.HUMAN_APPROVAL_ENABLED:
                        print("Requesting human approval for mention reply...")
                        approval_status, feedback = self.approval_service.request_approval(
                            content=reply_content,
                            post_type="mention_reply"
                        )

                        if approval_status == ApprovalStatus.REJECTED:
                            print("Reply rejected by human reviewer. Skipping.")
                            continue
                        elif approval_status == ApprovalStatus.TIMEOUT:
                            print("Approval timeout. Skipping reply.")
                            continue
                        elif approval_status == ApprovalStatus.FEEDBACK:
                            # Regenerate with feedback
                            print(f"Received feedback: {feedback}")
                            if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                                reply_content = self._regenerate_with_feedback(
                                    reply_content, feedback, "reply"
                                )
                                # Request approval again for the new content
                                approval_status, _ = self.approval_service.request_approval(
                                    content=reply_content,
                                    post_type="mention_reply_revised"
                                )
                                if approval_status != ApprovalStatus.APPROVED:
                                    print("Revised reply not approved. Skipping.")
                                    continue
                            else:
                                print("Feedback received but retry disabled. Skipping.")
                                continue

                    # Post the approved reply
                    response = self.twitter_client.post_reply(
                        reply_content, str(mention.id)
                    )

                    if response:
                        # Simplified response handling
                        if hasattr(response, "data") and response.data:
                            tweet_data = response.data
                            if isinstance(tweet_data, dict) and "id" in tweet_data:
                                reply_id = tweet_data["id"]
                                self.db_client.log_processed_mention(
                                    str(mention.id),
                                    str(mention.conversation_id),
                                    reply_id,
                                    reply_content,
                                )
                                replies_sent += 1
                                print(f"Successfully replied to mention {mention.id}")
                    else:
                        print(f"Failed to post reply to mention {mention.id}")

                except Exception as e:
                    print(f"Error processing mention {mention.id}: {e}")
                    continue

        except Exception as e:
            print(f"Error in mention processing: {e}")
            # Don't print full traceback for expected errors
            if "rate limit" not in str(e).lower():
                traceback.print_exc()

        print("--- Finished Mention Processing ---")

    def _generate_original_content(self):
        """Check for and create news-triggered, scheduled posts, or polls with human approval."""
        print("--- Starting Original Content Generation ---")

        try:
            content_result = self._try_generate_content()
            if content_result:
                if content_result[0] == "poll":
                    self._handle_poll_posting_with_approval(content_result[1], content_result[2])
                elif content_result[0] == "thread":
                    self._post_thread_with_approval(content_result[1], content_result[2])
                else:
                    self._handle_regular_content_posting_with_approval(*content_result)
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

    def _handle_poll_posting_with_approval(self, poll_data, post_type):
        """Handle posting of poll content with human approval."""
        question = poll_data.get("question", "")
        options = poll_data.get("options", [])

        if not question or len(options) < 2:
            print("Invalid poll data generated. Skipping post.")
            return

        poll_content_hash = utils.create_hash(question + "|" + "|".join(options))
        if self.db_client.is_content_hash_posted(poll_content_hash):
            print("Generated poll was a duplicate. Skipping post.")
            return

        # Request human approval for the poll
        if config.HUMAN_APPROVAL_ENABLED:
            print("Requesting human approval for poll...")
            approval_status, feedback = self.approval_service.request_poll_approval(
                poll_data=poll_data,
                post_type=post_type
            )

            if approval_status == ApprovalStatus.REJECTED:
                print("Poll rejected by human reviewer. Skipping.")
                return
            elif approval_status == ApprovalStatus.TIMEOUT:
                print("Approval timeout. Skipping poll.")
                return
            elif approval_status == ApprovalStatus.FEEDBACK:
                print(f"Received feedback for poll: {feedback}")
                if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                    # Regenerate poll with feedback
                    poll_data = self._regenerate_poll_with_feedback(poll_data, feedback)
                    question = poll_data.get("question", "")
                    options = poll_data.get("options", [])

                    # Request approval again
                    approval_status, _ = self.approval_service.request_poll_approval(
                        poll_data=poll_data,
                        post_type=f"{post_type}_revised"
                    )
                    if approval_status != ApprovalStatus.APPROVED:
                        print("Revised poll not approved. Skipping.")
                        return
                else:
                    print("Feedback received but retry disabled. Skipping.")
                    return

        # Post the approved poll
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

    def _handle_regular_content_posting_with_approval(
        self, content_type, content, post_type, source_url, image_url
    ):
        """Handle posting of regular content with human approval."""
        content_hash = utils.create_hash(content)
        if self.db_client.is_content_hash_posted(content_hash):
            print("Generated content was a duplicate. Skipping post.")
            return

        # Request human approval for the content
        if config.HUMAN_APPROVAL_ENABLED:
            print(f"Requesting human approval for {post_type}...")
            approval_status, feedback = self.approval_service.request_approval(
                content=content,
                post_type=post_type,
                source_url=source_url,
                image_url=image_url
            )

            if approval_status == ApprovalStatus.REJECTED:
                print("Content rejected by human reviewer. Skipping.")
                return
            elif approval_status == ApprovalStatus.TIMEOUT:
                print("Approval timeout. Skipping post.")
                return
            elif approval_status == ApprovalStatus.FEEDBACK:
                print(f"Received feedback: {feedback}")
                if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                    # Regenerate content with feedback
                    content = self._regenerate_with_feedback(content, feedback, post_type)

                    # Request approval again
                    approval_status, _ = self.approval_service.request_approval(
                        content=content,
                        post_type=f"{post_type}_revised",
                        source_url=source_url,
                        image_url=image_url
                    )
                    if approval_status != ApprovalStatus.APPROVED:
                        print("Revised content not approved. Skipping.")
                        return
                else:
                    print("Feedback received but retry disabled. Skipping.")
                    return

        # Post the approved content
        if image_url:
            print(f"Posting approved tweet with generated image: {image_url}")
            response = self.twitter_client.post_tweet_with_image(content, image_url)
        else:
            print("Posting approved tweet...")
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

    def _post_thread_with_approval(self, tweets: List[str], post_type: str):
        """Post a thread with human approval."""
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

        # Request human approval for the thread
        if config.HUMAN_APPROVAL_ENABLED:
            print("Requesting human approval for thread...")
            approval_status, feedback = self.approval_service.request_thread_approval(
                tweets=tweets,
                post_type=post_type
            )

            if approval_status == ApprovalStatus.REJECTED:
                print("Thread rejected by human reviewer. Skipping.")
                return
            elif approval_status == ApprovalStatus.TIMEOUT:
                print("Approval timeout. Skipping thread.")
                return
            elif approval_status == ApprovalStatus.FEEDBACK:
                print(f"Received feedback for thread: {feedback}")
                if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                    # Regenerate thread with feedback
                    tweets = self._regenerate_thread_with_feedback(tweets, feedback)

                    # Request approval again
                    approval_status, _ = self.approval_service.request_thread_approval(
                        tweets=tweets,
                        post_type=f"{post_type}_revised"
                    )
                    if approval_status != ApprovalStatus.APPROVED:
                        print("Revised thread not approved. Skipping.")
                        return
                else:
                    print("Feedback received but retry disabled. Skipping.")
                    return

        # Post the approved thread
        print(f"Posting approved thread with {len(tweets)} tweets")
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
                    f"Successfully posted and logged approved thread with {len(tweet_ids)} tweets"
                )
            else:
                print("Failed to extract tweet IDs from thread responses")
        else:
            print("Failed to post thread")

    def _regenerate_with_feedback(self, original_content: str, feedback: str, content_type: str) -> str:
        """Regenerate content based on human feedback."""
        try:
            print(f"Regenerating {content_type} with feedback...")

            # Create a prompt that includes the feedback
            prompt = f"""
            The following tweet was created but received this feedback from a human reviewer:

            Original tweet: {original_content}

            Feedback: {feedback}

            Please provide ONLY the regenerated tweet text, nothing else.
            No explanations, no options, just the single improved tweet incorporating the feedback.
            Maintain the character limit and style.
            """

            # Use the LLM to regenerate
            response = self.llm_client.llm.invoke(prompt)
            if hasattr(response, "content"):
                new_content = response.content
                if isinstance(new_content, str):
                    new_content_str = new_content.strip()
                else:
                    new_content_str = str(new_content).strip()
            else:
                new_content_str = str(response).strip()

            # Clean up any extra formatting or explanations
            # If the response contains multiple lines, take only the first tweet-like line
            lines = new_content_str.split('\n')
            for line in lines:
                line = line.strip()
                # Skip lines that look like explanations or options
                if line and not line.startswith('Option') and not line.startswith('Here') and len(line) > 50:
                    new_content_str = line
                    break

            # Validate the new content
            validation = self.llm_client.validate_before_posting(new_content_str)
            if validation['valid']:
                print(f"✅ Regenerated content: {new_content_str[:100]}...")
                return new_content_str
            else:
                # Truncate if needed
                truncated = self.llm_client.validator.smart_truncate(new_content_str)
                print(f"✅ Regenerated and truncated: {truncated[:100]}...")
                return truncated

        except Exception as e:
            print(f"Error regenerating content with feedback: {e}")
            return original_content  # Return original if regeneration fails

    def _regenerate_poll_with_feedback(self, poll_data: Dict[str, Any], feedback: str) -> Dict[str, Any]:
        """Regenerate poll based on human feedback."""
        try:
            print("Regenerating poll with feedback...")

            current_question = poll_data.get("question", "")
            current_options = poll_data.get("options", [])

            prompt = f"""
            The following poll was created but received this feedback from a human reviewer:

            Question: {current_question}
            Options: {', '.join(current_options)}

            Feedback: {feedback}

            Please regenerate the poll incorporating this feedback.
            Format your response as:
            QUESTION: [new question]
            OPTION 1: [option]
            OPTION 2: [option]
            OPTION 3: [option]
            OPTION 4: [option]
            """

            response = self.llm_client.llm.invoke(prompt)
            if hasattr(response, "content"):
                content = response.content
                if isinstance(content, str):
                    content_str = content
                else:
                    content_str = str(content)
            else:
                content_str = str(response)

            # Parse the response
            lines = content_str.strip().split("\n")
            new_question = ""
            new_options = []

            for line in lines:
                line = line.strip()
                if line.startswith("QUESTION:"):
                    new_question = line.replace("QUESTION:", "").strip()
                elif line.startswith("OPTION") and ":" in line:
                    option_text = line.split(":", 1)[1].strip()
                    if option_text and len(new_options) < 4:
                        new_options.append(option_text)

            if new_question and len(new_options) >= 2:
                return {"question": new_question, "options": new_options}
            else:
                return poll_data  # Return original if regeneration fails

        except Exception as e:
            print(f"Error regenerating poll with feedback: {e}")
            return poll_data

    def _regenerate_thread_with_feedback(self, tweets: List[str], feedback: str) -> List[str]:
        """Regenerate thread based on human feedback."""
        try:
            print("Regenerating thread with feedback...")

            current_thread = "\n".join([f"{i+1}. {tweet}" for i, tweet in enumerate(tweets)])

            prompt = f"""
            The following thread was created but received this feedback from a human reviewer:

            Current thread:
            {current_thread}

            Feedback: {feedback}

            Please regenerate the thread incorporating this feedback.
            Format each tweet on a new line starting with the number (1., 2., etc.)
            Keep each tweet under 280 characters.
            """

            response = self.llm_client.llm.invoke(prompt)
            if hasattr(response, "content"):
                content = response.content
                if isinstance(content, str):
                    content_str = content
                else:
                    content_str = str(content)
            else:
                content_str = str(response)

            # Parse the response
            lines = content_str.strip().split("\n")
            new_tweets = []

            for line in lines:
                line = line.strip()
                if line and len(line) > 3 and line[0].isdigit() and line[1] == ".":
                    tweet_text = line[3:].strip()
                    new_tweets.append(tweet_text)

            if new_tweets:
                # Validate and prepare the thread
                return self.llm_client.validator.prepare_thread(new_tweets)
            else:
                return tweets  # Return original if regeneration fails

        except Exception as e:
            print(f"Error regenerating thread with feedback: {e}")
            return tweets

    def execute_cycle(self):
        """Main cycle execution with human approval awareness."""
        start_time = time.time()
        cycle_timeout = config.CYCLE_INTERVAL_MINUTES * 60 * 0.9  # 90% of cycle time

        # Different timeout logic based on human approval
        if config.HUMAN_APPROVAL_ENABLED:
            # If human approval is enabled, don't enforce strict cycle timeouts
            # Human decisions take priority over timing
            cycle_soft_limit = config.CYCLE_INTERVAL_MINUTES * 60
            cycle_hard_limit = cycle_soft_limit * 3  # Allow up to 3x cycle time for approvals
            print(f"Human approval enabled - flexible timing (soft limit: {cycle_soft_limit}s, hard limit: {cycle_hard_limit}s)")
        else:
            # Without human approval, enforce stricter timing
            cycle_soft_limit = config.CYCLE_INTERVAL_MINUTES * 60 * 0.9
            cycle_hard_limit = cycle_soft_limit
            print(f"Automatic mode - strict timing (limit: {cycle_soft_limit}s)")

        if not config.BOT_ENABLED:
            print("Bot is disabled via config. Skipping cycle.")
            return

        print("\n" + "="*50)
        print("CYCLE STARTING - PRIORITY ORDER:")
        print("1. News Signals Check")
        print("2. Original Content Generation")
        print("3. Mentions (if time permits)")
        print("4. Timeline Monitoring (if enabled and time permits)")
        print("5. Hashtag Monitoring (if enabled and time permits)")
        print("="*50 + "\n")

        cycle_stats = {
            'news_checked': False,
            'content_generated': False,
            'mentions_processed': False,
            'approval_wait_time': 0
        }

        try:
            # PRIORITY 1: Check news signals (always fast)
            if time.time() - start_time < cycle_hard_limit:
                print("\n📰 [PRIORITY 1] Checking news signals...")
                try:
                    self.news_monitor.check_signals()
                    cycle_stats['news_checked'] = True
                    print("✅ News signals check complete")
                except Exception as e:
                    print(f"⚠️ Error checking news signals: {e}")

            # PRIORITY 2: Generate original content (MOST IMPORTANT)
            if time.time() - start_time < cycle_hard_limit:
                print("\n✍️ [PRIORITY 2] Generating original content...")
                print("--- Starting Original Content Generation ---")

                try:
                    # Track approval wait time
                    pre_content_time = time.time()
                    self._generate_original_content()
                    post_content_time = time.time()

                    # Calculate how much time was spent waiting for approval
                    content_time = post_content_time - pre_content_time
                    if content_time > 30:  # If it took more than 30s, likely had approval
                        cycle_stats['approval_wait_time'] = content_time

                    cycle_stats['content_generated'] = True
                    print("✅ Original content generation complete")

                except Exception as e:
                    print(f"⚠️ Error generating original content: {e}")
                    traceback.print_exc()
                finally:
                    print("--- Finished Original Content Generation ---")

            # PRIORITY 3: Process mentions (only if not in hard limit)
            # remaining_time = cycle_hard_limit - (time.time() - start_time)

            # # Skip mentions if we're close to hard limit or if approval took too long
            # if remaining_time > 30 and cycle_stats['approval_wait_time'] < 60:
                print(f"\n💬 [PRIORITY 3] Processing mentions (time remaining: {remaining_time:.0f}s)...")

                # Check rate limit status
                if hasattr(self, '_mentions_rate_limited_until'):
                    if time.time() < self._mentions_rate_limited_until:
                        wait_time = self._mentions_rate_limited_until - time.time()
                        print(f"⚠️ Mentions rate limited for {wait_time:.0f}s more. Skipping.")
                    else:
                        try:
                            self._process_mentions
                            cycle_stats['mentions_processed'] = True
                        except Exception as e:
                            print(f"⚠️ Error processing mentions: {e}")
                            if "rate limit" in str(e).lower():
                                self._mentions_rate_limited_until = time.time() + 900
                else:
                    try:
                        self._process_mentions()
                        cycle_stats['mentions_processed'] = True
                    except Exception as e:
                        print(f"⚠️ Error processing mentions: {e}")
                        if "rate limit" in str(e).lower():
                            self._mentions_rate_limited_until = time.time() + 900

            # PRIORITY 4: Optional: Timeline monitoring (if enabled and time permits)
            if time.time() - start_time < cycle_timeout and config.MAX_TIMELINE_ENGAGEMENTS_PER_CYCLE > 0:
                print("\n👀 Monitoring timelines...")
                try:
                    self.timeline_monitor.check_timelines()
                except Exception as e:
                    print(f"Error checking timelines: {e}")

            # PRIORITY 5: Optional: Hashtag monitoring (if enabled and time permits)
            if time.time() - start_time < cycle_timeout and config.MAX_HASHTAG_ENGAGEMENTS_PER_CYCLE > 0:
                print("\n#️⃣ Monitoring hashtags...")
                try:
                    self.hashtag_monitor.check_hashtags()
                except Exception as e:
                    print(f"Error checking hashtags: {e}")
            else:
                if cycle_stats['approval_wait_time'] > 60:
                    print(f"\n⏭️ Skipping mentions - approval took {cycle_stats['approval_wait_time']:.0f}s")
                else:
                    print(f"\n⏭️ Skipping mentions - only {remaining_time:.0f}s remaining")

        except Exception as e:
            print(f"💥 Critical error in cycle execution: {e}")
            traceback.print_exc()
        finally:
            elapsed_time = time.time() - start_time

            print(f"\n{'='*50}")
            print("📊 CYCLE SUMMARY")
            print(f"  ✓ News checked: {cycle_stats['news_checked']}")
            print(f"  ✓ Content generated: {cycle_stats['content_generated']}")
            print(f"  ✓ Mentions processed: {cycle_stats['mentions_processed']}")

            if cycle_stats['approval_wait_time'] > 0:
                print(f"  ⏱️ Approval wait: {cycle_stats['approval_wait_time']:.1f}s")

            print(f"  ⏱️ Total time: {elapsed_time:.2f}s")

            # Only warn about timing if no human approval was involved
            if config.HUMAN_APPROVAL_ENABLED and cycle_stats['approval_wait_time'] > 0:
                print("  ℹ️ Extended cycle due to human approval (normal)")
            elif elapsed_time > cycle_soft_limit:
                print(f"  ⚠️ WARNING: Exceeded target time ({elapsed_time:.2f}s > {cycle_soft_limit:.2f}s)")

            print(f"{'='*50}\n")

    def cleanup(self):
        """Clean up resources on shutdown."""
        try:
            self.approval_service.cleanup()
            print("Bot cleanup completed")
        except Exception as e:
            print(f"Error during cleanup: {e}")
