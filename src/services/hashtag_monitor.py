# src/services/hashtag_monitor.py
from clients.twitter_client import TwitterClient
from database.client import PostgresClient
from clients.llm_client import LLMClient
from services.approval_service import HumanApprovalService, ApprovalStatus
import config
import random


class HashtagMonitor:
    def __init__(
        self,
        db_client: PostgresClient,
        twitter_client: TwitterClient,
        llm_client: LLMClient,
    ):
        self.db_client = db_client
        self.twitter_client = twitter_client
        self.llm_client = llm_client
        self.max_engagements_per_cycle = config.MAX_HASHTAG_ENGAGEMENTS_PER_CYCLE
        # Initialize approval service for human-in-the-loop
        self.approval_service = HumanApprovalService(self.db_client)

    def _should_engage_search(self, tweet_text: str) -> bool:
        """A stricter LLM filter for public search results."""
        prompt = f"""
        You are a strict filter for a conservation AI bot. The bot has found a public tweet using a monitored hashtag.
        The bot should ONLY reply if the tweet asks a question, states a strong opinion, or shares significant news.
        It must NOT reply to simple statements, photos without context, or anything that looks like spam. The goal is to add value, not just noise.

        Tweet: "{tweet_text}"

        Is this a high-value opportunity for engagement? Answer only with YES or NO.
        """
        try:
            response = self.llm_client.llm.invoke(prompt)
            content = (
                response.content if hasattr(response, "content") else str(response)
            )
            content_str = str(content) if content is not None else ""
            return "yes" in content_str.lower()
        except Exception as e:
            print(f"Error in LLM search filter: {e}")
            return False

    def _regenerate_hashtag_reply_with_feedback(self, original_reply: str, original_tweet: str, hashtag: str, feedback: str) -> str:
        """Regenerate a hashtag-based reply based on human feedback."""
        try:
            print(f"Regenerating hashtag reply with feedback...")

            prompt = f"""
            The following reply was created for a tweet found via hashtag search but received this feedback from a human reviewer:

            Hashtag searched: {hashtag}
            Original tweet being replied to: {original_tweet}
            Original reply: {original_reply}

            Feedback: {feedback}

            Please provide ONLY the regenerated reply text, nothing else.
            No explanations, no options, just the single improved reply incorporating the feedback.
            Maintain the character limit and style appropriate for a reply.
            Keep it relevant to the hashtag context.
            """

            response = self.llm_client.llm.invoke(prompt)
            if hasattr(response, "content"):
                new_content = response.content
                if isinstance(new_content, str):
                    new_content_str = new_content.strip()
                else:
                    new_content_str = str(new_content).strip()
            else:
                new_content_str = str(response).strip()

            # Validate the new content
            validation = self.llm_client.validate_before_posting(new_content_str)
            if validation['valid']:
                print(f"✅ Regenerated hashtag reply: {new_content_str[:100]}...")
                return new_content_str
            else:
                # Truncate if needed
                truncated = self.llm_client.validator.smart_truncate(new_content_str)
                print(f"✅ Regenerated and truncated: {truncated[:100]}...")
                return truncated

        except Exception as e:
            print(f"Error regenerating hashtag reply with feedback: {e}")
            return original_reply  # Return original if regeneration fails

    def check_hashtags(self):
        """Main function to search for and engage with hashtagged posts."""
        print("--- Checking Monitored Hashtags ---")

        # Check daily limit first
        if (
            self.db_client.get_proactive_engagements_today()
            >= config.MAX_PROACTIVE_ENGAGEMENTS_PER_DAY
        ):
            print("Daily proactive engagement limit reached.")
            return

        # Check if hashtags are configured
        if not config.HASHTAGS_TO_MONITOR:
            print(
                "No hashtags configured to monitor. Add hashtags to HASHTAGS_TO_MONITOR in config.py"
            )
            return

        # Pick one random hashtag to search per cycle to vary activity
        hashtag = random.choice(config.HASHTAGS_TO_MONITOR)
        query = f"{hashtag} -is:retweet -is:reply lang:en"

        try:
            tweets = self.twitter_client.search_recent_tweets(
                query=query,
                max_results=10,  # Get a few to check
            )

            if not tweets:
                print(f"No tweets found for hashtag: {hashtag}")
                return

            # Sort by likes/retweets to find more impactful tweets
            sorted_tweets = sorted(
                tweets,
                key=lambda t: t.public_metrics.get("like_count", 0),
                reverse=True,
            )

            for tweet in sorted_tweets:
                if self.db_client.is_proactively_engaged(tweet.id):
                    continue

                if self._should_engage_search(tweet.text):
                    print(
                        f"Found relevant tweet {tweet.id} via search '{hashtag}'. Generating reply..."
                    )
                    reply_content = self.llm_client.generate_proactive_reply(tweet.text)

                    # Request human approval for the hashtag engagement
                    if config.HUMAN_APPROVAL_ENABLED:
                        print("Requesting human approval for hashtag engagement...")

                        # Include context in the approval
                        approval_status, feedback = self.approval_service.request_approval(
                            content=reply_content,
                            post_type=f"hashtag_engagement_{hashtag.replace('#', '')}",  # Include hashtag in type
                            source_url=f"https://twitter.com/i/web/status/{tweet.id}"  # Link to original tweet
                        )

                        if approval_status == ApprovalStatus.REJECTED:
                            print("Hashtag engagement rejected by human reviewer. Skipping.")
                            continue
                        elif approval_status == ApprovalStatus.TIMEOUT:
                            print("Approval timeout. Skipping hashtag engagement.")
                            continue
                        elif approval_status == ApprovalStatus.FEEDBACK:
                            # Regenerate with feedback
                            print(f"Received feedback: {feedback}")
                            if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                                reply_content = self._regenerate_hashtag_reply_with_feedback(
                                    reply_content, tweet.text, hashtag, feedback
                                )
                                # Request approval again for the new content
                                approval_status, _ = self.approval_service.request_approval(
                                    content=reply_content,
                                    post_type="hashtag_engagement_revised",
                                    source_url=f"https://twitter.com/i/web/status/{tweet.id}"
                                )
                                if approval_status != ApprovalStatus.APPROVED:
                                    print("Revised hashtag engagement not approved. Skipping.")
                                    continue
                            else:
                                print("Feedback received but retry disabled. Skipping.")
                                continue

                    # Post the approved reply
                    response = self.twitter_client.post_reply(
                        reply_content, str(tweet.id)
                    )
                    if response:
                        self.db_client.log_proactive_engagement(tweet.id, hashtag)
                        print(
                            f"Successfully replied to tweet {tweet.id} found via {hashtag}"
                        )
                        # IMPORTANT: Only engage with ONE tweet per cycle to be safe
                        return
                    else:
                        print(f"Failed to post reply to tweet {tweet.id}")

            print(f"No suitable tweets found for engagement via hashtag: {hashtag}")

        except Exception as e:
            print(f"Error searching for hashtag {hashtag}: {e}")
