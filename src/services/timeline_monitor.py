# src/services/timeline_monitor.py
from clients.twitter_client import TwitterClient
from clients.db_client import PostgresClient
from clients.llm_client import LLMClient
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

    def check_timelines(self):
        """Main function to check timelines of followed accounts."""
        print("--- Checking Followed Timelines ---")

        #  # Use the manual list from config if the API is restricted
        # accounts_to_check_ids = config.ACCOUNTS_TO_MONITOR

        # if not accounts_to_check_ids:
        #     print("No accounts configured to monitor. Add User IDs to ACCOUNTS_TO_MONITOR in config.py")
        #     return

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

                        # 5. Post the reply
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
