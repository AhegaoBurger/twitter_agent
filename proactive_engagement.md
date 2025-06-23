Excellent. This is a very clear and strategic direction from the CTO. These features move the bot from a passive "billboard" into an active "community advocate." This is precisely the "Proactive Engagement" I mentioned, and we can now detail it fully.

The core challenge is to do this in a way that is **value-adding and non-spammy**. We'll design the system with controls and filters at every step.

Here’s a detailed breakdown of how you would build these two new features.

---

### Feature 1: Engage with Following Timeline

**Goal:** Monitor the timelines of accounts the bot follows and intelligently reply to their relevant posts.

#### Architectural Changes & New Components

1.  **New Supabase Table:** We need to track which tweets from followed accounts we've already seen to avoid processing them over and over.

    ```sql
    -- To track tweets we've seen from accounts the bot follows
    CREATE TABLE followed_timeline_log (
        id SERIAL PRIMARY KEY,
        tweet_id BIGINT UNIQUE NOT NULL,
        author_id BIGINT NOT NULL,
        checked_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
        was_engaged BOOLEAN DEFAULT FALSE -- Did we reply to this?
    );
    ```

2.  **New Service Module (`src/services/timeline_monitor.py`):** This will be a new file containing the logic for this feature.

3.  **Update Bot Orchestrator (`src/bot.py`):** The main `execute_cycle` will need to call this new service.

#### Step-by-Step Implementation

**Step 1: Get the list of accounts the bot follows (`twitter_client.py`)**

Create a new function in `twitter_client.py`. We'll cache this list to avoid hitting the API for it on every single cycle.

```python
# In src/clients/twitter_client.py
class TwitterClient:
    # ... existing code ...
    _followed_accounts_cache = None # Simple in-memory cache

    def get_followed_accounts(self) -> Optional[List[tweepy.User]]:
        """
        Fetches a list of users the bot is following. Caches the result.
        """
        if self._followed_accounts_cache:
            return self._followed_accounts_cache

        try:
            # Note: The free tier might have limitations here.
            # 'get_followed' might require a higher access level.
            # An alternative is manually maintaining a list of user IDs in config.
            response = self.client.get_followed(id=config.TWITTER_BOT_USER_ID)
            if response.data:
                self._followed_accounts_cache = response.data
                return response.data
            return []
        except Exception as e:
            print(f"Error fetching followed accounts: {e}. Consider manual list.")
            return None
```
**Important Free Tier Note:** The `client.get_followed` endpoint might be restricted on the free tier. If it is, the simplest alternative is to manually list the User IDs of the accounts you want to monitor in your `config.py` file. This is often more reliable anyway.

**Alternative (Manual List):**
```python
# In src/config.py
ACCOUNTS_TO_MONITOR = [
    "123456789", # User ID for Panthera
    "987654321", # User ID for WWF
    # ... etc
]
```

**Step 2: Fetch Timelines and Filter Relevant Tweets (`timeline_monitor.py`)**

This is the core logic.

```python
# src/services/timeline_monitor.py
from clients.twitter_client import TwitterClient
from clients.db_client import SupabaseClient
from clients.llm_client import LLMClient
import config

class TimelineMonitor:
    def __init__(self, db_client: SupabaseClient, twitter_client: TwitterClient, llm_client: LLMClient):
        self.db_client = db_client
        self.twitter_client = twitter_client
        self.llm_client = llm_client
        self.engagements_this_cycle = 0
        self.max_engagements_per_cycle = 2 # Hard limit to be non-aggressive

    def _should_engage(self, tweet_text: str) -> bool:
        """Use LLM to decide if a tweet is worth engaging with."""
        prompt = f"""
        You are a filter for a conservation AI bot. The bot wants to reply to tweets from conservation organizations it follows.
        Does the following tweet present a good opportunity for engagement? It should be about conservation, wildlife, community efforts, or breaking news.
        It should NOT be a simple 'thank you', a generic fundraising appeal, or administrative content.

        Tweet: "{tweet_text}"

        Answer only with YES or NO.
        """
        response = self.llm_client.llm.invoke(prompt)
        return "yes" in response.content.lower()

    def check_timelines(self):
        """Main function to check timelines of followed accounts."""
        print("--- Checking Followed Timelines ---")
        # Use the manual list from config if the API is restricted
        accounts_to_check_ids = config.ACCOUNTS_TO_MONITOR

        for user_id in accounts_to_check_ids:
            if self.engagements_this_cycle >= self.max_engagements_per_cycle:
                print("Max timeline engagements reached for this cycle.")
                break

            try:
                # Fetch recent tweets from this user
                timeline = self.twitter_client.client.get_users_tweets(
                    id=user_id,
                    max_results=5, # Only check the very latest tweets
                    exclude=['retweets', 'replies'] # Focus on original posts
                )

                if not timeline.data:
                    continue

                for tweet in timeline.data:
                    # 1. Deduplication: Have we seen this tweet before?
                    if self.db_client.has_seen_timeline_tweet(tweet.id):
                        continue

                    # 2. Log that we've seen it to prevent re-processing
                    self.db_client.log_timeline_tweet_seen(tweet.id, tweet.author_id)

                    # 3. AI Filter: Is this tweet interesting enough?
                    if self._should_engage(tweet.text):
                        print(f"Found relevant tweet {tweet.id} from user {tweet.author_id}. Generating reply...")

                        # 4. Generate a contextual reply
                        reply_content = self.llm_client.generate_proactive_reply(tweet.text)

                        # 5. Post the reply
                        response = self.twitter_client.post_reply(reply_content, tweet.id)
                        if response:
                            self.db_client.mark_timeline_tweet_engaged(tweet.id)
                            self.engagements_this_cycle += 1
                            # Break inner loop to only reply to one tweet per user per cycle
                            break

            except Exception as e:
                print(f"Error processing timeline for user {user_id}: {e}")
```
*You'll need to add the corresponding `has_seen_timeline_tweet`, `log_timeline_tweet_seen`, and `mark_timeline_tweet_engaged` methods to `db_client.py`, and a `generate_proactive_reply` method to `llm_client.py`.*

---

### Feature 2: Engage with Hashtag Searches

**Goal:** Proactively find conversations using specific hashtags and join them in a controlled manner.

#### Architectural Changes & New Components

1.  **New Supabase Table:** We need to track which tweets found via search we've already engaged with. This is critical to avoid spamming the same post. We can reuse the `followed_timeline_log` table or create a new one like `proactive_engagement_log`. A new one is cleaner.

    ```sql
    CREATE TABLE proactive_engagement_log (
        id SERIAL PRIMARY KEY,
        tweet_id BIGINT UNIQUE NOT NULL,
        search_query TEXT NOT NULL, -- e.g., "#LionConservation"
        processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
    );
    ```

2.  **New Service Module (`src/services/hashtag_monitor.py`):** This new file will hold the logic.

#### Step-by-Step Implementation

**Step 1: Define Hashtags in `config.py`**
```python
# In src/config.py
HASHTAGS_TO_MONITOR = [
    "#LionConservation",
    "#Hwange",
    "#Web3ForGood",
    "#WildlifeConservation",
    # Add more, but start small
]
```

**Step 2: Create the Hashtag Monitoring Service (`hashtag_monitor.py`)**
This logic is very similar to the timeline monitor but uses the search endpoint.

```python
# src/services/hashtag_monitor.py
from clients.twitter_client import TwitterClient
from clients.db_client import SupabaseClient
from clients.llm_client import LLMClient
import config
import random

class HashtagMonitor:
    def __init__(self, db_client: SupabaseClient, twitter_client: TwitterClient, llm_client: LLMClient):
        self.db_client = db_client
        self.twitter_client = twitter_client
        self.llm_client = llm_client
        self.max_engagements_per_cycle = 1 # Be VERY conservative here

    def _should_engage_search(self, tweet_text: str) -> bool:
        """A stricter LLM filter for public search results."""
        prompt = f"""
        You are a strict filter for a conservation AI bot. The bot has found a public tweet using a monitored hashtag.
        The bot should ONLY reply if the tweet asks a question, states a strong opinion, or shares significant news.
        It must NOT reply to simple statements, photos without context, or anything that looks like spam. The goal is to add value, not just noise.

        Tweet: "{tweet_text}"

        Is this a high-value opportunity for engagement? Answer only with YES or NO.
        """
        response = self.llm_client.llm.invoke(prompt)
        return "yes" in response.content.lower()

    def check_hashtags(self):
        """Main function to search for and engage with hashtagged posts."""
        print("--- Checking Monitored Hashtags ---")
        if self.db_client.get_proactive_engagements_today() >= 5: # Daily hard limit
             print("Daily proactive engagement limit reached.")
             return

        # Pick one random hashtag to search per cycle to vary activity
        hashtag = random.choice(config.HASHTAGS_TO_MONITOR)
        query = f"{hashtag} -is:retweet -is:reply lang:en"

        try:
            tweets = self.twitter_client.client.search_recent_tweets(
                query=query,
                max_results=10, # Get a few to check
                tweet_fields=['author_id', 'public_metrics']
            )

            if not tweets.data:
                return

            # Sort by likes/retweets to find more impactful tweets
            sorted_tweets = sorted(tweets.data, key=lambda t: t.public_metrics['like_count'], reverse=True)

            for tweet in sorted_tweets:
                if self.db_client.is_proactively_engaged(tweet.id):
                    continue

                if self._should_engage_search(tweet.text):
                    print(f"Found relevant tweet {tweet.id} via search '{hashtag}'. Generating reply...")
                    reply_content = self.llm_client.generate_proactive_reply(tweet.text)

                    response = self.twitter_client.post_reply(reply_content, tweet.id)
                    if response:
                        self.db_client.log_proactive_engagement(tweet.id, hashtag)
                        # IMPORTANT: Only engage with ONE tweet per cycle to be safe
                        return
        except Exception as e:
            print(f"Error searching for hashtag {hashtag}: {e}")

```
*You'll need to add the new DB methods (`is_proactively_engaged`, `log_proactive_engagement`, `get_proactive_engagements_today`) to `db_client.py`.*

### Final Integration (`bot.py`)

Finally, you need to instantiate and call these new services from your main bot orchestrator.

```python
# In src/bot.py
# Add new imports
from services.timeline_monitor import TimelineMonitor
from services.hashtag_monitor import HashtagMonitor

class CecilDAOBot:
    def __init__(self):
        # ... existing initializations
        self.timeline_monitor = TimelineMonitor(self.db_client, self.twitter_client, self.llm_client)
        self.hashtag_monitor = HashtagMonitor(self.db_client, self.twitter_client, self.llm_client)

    def execute_cycle(self):
        # ... existing code ...

        self._process_mentions()
        self._generate_original_content()

        # --- Add new proactive features at the end of the cycle ---
        self.timeline_monitor.check_timelines()
        self.hashtag_monitor.check_hashtags()

        print("--- Cycle Finished ---")
```

This structured approach gives you the features you need while building in multiple layers of safety: per-cycle limits, daily limits, and AI-powered decision-making to ensure the bot's engagement is meaningful and welcomed by the community.
