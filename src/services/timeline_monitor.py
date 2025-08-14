# src/services/timeline_monitor.py
from clients.twitter_client import TwitterClient
from database.client import PostgresClient
from clients.llm_client import LLMClient
from services.approval_service import HumanApprovalService, ApprovalStatus
import config


class TimelineMonitor:
    def __init__(
        self,
        db_client: PostgresClient,
        twitter_client: TwitterClient,
        llm_client: LLMClient,
    ):
        self.db_client = db_client
        self.twitter_client = twitter_client
        self.llm_client = llm_client
        self.engagements_this_cycle = 0
        self.max_engagements_per_cycle = config.MAX_TIMELINE_ENGAGEMENTS_PER_CYCLE
        # Initialize approval service for human-in-the-loop
        self.approval_service = HumanApprovalService(self.db_client)

    def _should_engage(self, tweet_text: str) -> bool:
        """Use LLM to decide if a tweet is worth engaging with."""
        prompt = f"""
        You are a filter for a conservation AI bot. The bot wants to reply to tweets from conservation organizations it follows.
        Does the following tweet present a good opportunity for engagement? It should be about conservation, wildlife, community efforts, or breaking news.
        It should NOT be a simple 'thank you', a generic fundraising appeal, or administrative content.

        Tweet: "{tweet_text}"

        Answer only with YES or NO.
        """
        try:
            response = self.llm_client.llm.invoke(prompt)
            content = (
                response.content if hasattr(response, "content") else str(response)
            )
            content_str = str(content) if content is not None else ""
            return "yes" in content_str.lower()
        except Exception as e:
            print(f"Error in LLM engagement filter: {e}")
            return False

    def _regenerate_reply_with_feedback(self, original_reply: str, original_tweet: str, feedback: str) -> str:
        """Regenerate a proactive reply based on human feedback."""
        try:
            print(f"Regenerating proactive reply with feedback...")

            prompt = f"""
            The following reply was created for a tweet but received this feedback from a human reviewer:

            Original tweet being replied to: {original_tweet}
            Original reply: {original_reply}

            Feedback: {feedback}

            Please provide ONLY the regenerated reply text, nothing else.
            No explanations, no options, just the single improved reply incorporating the feedback.
            Maintain the character limit and style appropriate for a reply.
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
                print(f"✅ Regenerated proactive reply: {new_content_str[:100]}...")
                return new_content_str
            else:
                # Truncate if needed
                truncated = self.llm_client.validator.smart_truncate(new_content_str)
                print(f"✅ Regenerated and truncated: {truncated[:100]}...")
                return truncated

        except Exception as e:
            print(f"Error regenerating proactive reply with feedback: {e}")
            return original_reply  # Return original if regeneration fails

    def check_timelines(self):
        """Main function to check timelines of followed accounts."""
        print("--- Checking Followed Timelines ---")

        # First try to get accounts the bot is following dynamically
        accounts_to_check_ids = []

        # Attempt to fetch followed accounts via API
        followed_accounts = self.twitter_client.get_followed_accounts()
        if followed_accounts:
            accounts_to_check_ids = [str(user.id) for user in followed_accounts]
            print(f"Found {len(accounts_to_check_ids)} followed accounts via API")
        else:
            # Fall back to manual list from config if API fails
            accounts_to_check_ids = config.ACCOUNTS_TO_MONITOR
            if accounts_to_check_ids:
                print(
                    f"Using manual config list with {len(accounts_to_check_ids)} accounts"
                )
            else:
                print(
                    "No followed accounts found via API and no manual accounts configured."
                )
                print(
                    "Either follow some accounts or add User IDs to ACCOUNTS_TO_MONITOR in config.py"
                )
                return

        for user_id in accounts_to_check_ids:
            if self.engagements_this_cycle >= self.max_engagements_per_cycle:
                print("Max timeline engagements reached for this cycle.")
                break

            try:
                # Fetch recent tweets from this user
                timeline = self.twitter_client.get_user_timeline(
                    user_id=user_id,
                    max_results=5,  # Only check the very latest tweets
                )

                if not timeline:
                    print(f"No tweets found for user {user_id}")
                    continue

                for tweet in timeline:
                    # 1. Deduplication: Have we seen this tweet before?
                    if self.db_client.has_seen_timeline_tweet(tweet.id):
                        continue

                    # 2. Log that we've seen it to prevent re-processing
                    self.db_client.log_timeline_tweet_seen(tweet.id, tweet.author_id)

                    # 3. AI Filter: Is this tweet interesting enough?
                    if self._should_engage(tweet.text):
                        print(
                            f"Found relevant tweet {tweet.id} from user {tweet.author_id}. Generating reply..."
                        )

                        # 4. Generate a contextual reply
                        reply_content = self.llm_client.generate_proactive_reply(
                            tweet.text
                        )
                        print("Generated proactive reply: ", reply_content)

                        # 5. Request human approval for the proactive reply
                        if config.HUMAN_APPROVAL_ENABLED:
                            print("Requesting human approval for timeline engagement...")

                            # Format content to include context
                            approval_content = f"{reply_content}\n\n[Replying to: {tweet.text[:100]}...]"

                            approval_status, feedback = self.approval_service.request_approval(
                                content=reply_content,  # Send just the reply, not the context
                                post_type="timeline_engagement",
                                source_url=f"https://twitter.com/i/web/status/{tweet.id}"  # Link to original tweet
                            )

                            if approval_status == ApprovalStatus.REJECTED:
                                print("Timeline engagement rejected by human reviewer. Skipping.")
                                continue
                            elif approval_status == ApprovalStatus.TIMEOUT:
                                print("Approval timeout. Skipping timeline engagement.")
                                continue
                            elif approval_status == ApprovalStatus.FEEDBACK:
                                # Regenerate with feedback
                                print(f"Received feedback: {feedback}")
                                if config.APPROVAL_RETRY_ON_FEEDBACK and feedback:
                                    reply_content = self._regenerate_reply_with_feedback(
                                        reply_content, tweet.text, feedback
                                    )
                                    # Request approval again for the new content
                                    approval_status, _ = self.approval_service.request_approval(
                                        content=reply_content,
                                        post_type="timeline_engagement_revised",
                                        source_url=f"https://twitter.com/i/web/status/{tweet.id}"
                                    )
                                    if approval_status != ApprovalStatus.APPROVED:
                                        print("Revised timeline engagement not approved. Skipping.")
                                        continue
                                else:
                                    print("Feedback received but retry disabled. Skipping.")
                                    continue

                        # 6. Post the approved reply
                        response = self.twitter_client.post_reply(
                            reply_content, str(tweet.id)
                        )
                        print("Posted reply: ", response)
                        if response:
                            self.db_client.mark_timeline_tweet_engaged(tweet.id)
                            self.engagements_this_cycle += 1
                            print(f"Successfully replied to tweet {tweet.id}")
                            # Break inner loop to only reply to one tweet per user per cycle
                            break
                        else:
                            print(f"Failed to post reply to tweet {tweet.id}")

            except Exception as e:
                print(f"Error processing timeline for user {user_id}: {e}")

        if self.engagements_this_cycle == 0:
            print("No timeline engagements made this cycle.")
        else:
            print(
                f"Made {self.engagements_this_cycle} timeline engagement(s) this cycle."
            )
