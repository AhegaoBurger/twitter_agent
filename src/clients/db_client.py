# src/clients/db_client.py
import psycopg2
from datetime import datetime
from typing import Optional, Dict, Any, Tuple, List, cast
import config
import time


class PostgresClient:
    def __init__(self):
        self.conn = None
        # Use toggle to decide between DB_URL and individual parameters
        if config.USE_DB_URL:
            self.connect_string = config.DB_URL
            self.connect_params = None
            print("Using DB_URL for database connection")
        else:
            # Ensure port is an integer if provided
            port = config.PORT
            if port and isinstance(port, str):
                port = int(port)

            self.connect_params = {
                "dbname": config.DBNAME,
                "user": config.USER,
                "password": config.PASSWORD,
                "host": config.HOST,
                "port": port,
            }
            # Remove None values
            self.connect_params = {
                k: v for k, v in self.connect_params.items() if v is not None
            }
            self.connect_string = None
            print("Using individual parameters for database connection")
            print(f"Connecting to: {config.HOST}:{config.PORT}/{config.DBNAME}")
        self._connect()

    def _connect(self, max_retries=3):
        """Establish database connection with retry logic."""
        for attempt in range(max_retries):
            try:
                if self.conn:
                    self.conn.close()

                # Use connection string if available, otherwise use parameters
                if self.connect_string:
                    self.conn = psycopg2.connect(self.connect_string)
                else:
                    # Type assertion for psycopg2.connect
                    self.conn = psycopg2.connect(
                        **cast(Dict[str, Any], self.connect_params)
                    )

                self.conn.autocommit = False
                print(f"Database connection established (attempt {attempt + 1})")
                return
            except psycopg2.Error as e:
                print(f"Database connection attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2**attempt)  # Exponential backoff
                else:
                    raise

    def _ensure_connection(self):
        """Ensure database connection is active, reconnect if necessary."""
        if not self.conn or self.conn.closed:
            print("Database connection lost, reconnecting...")
            self._connect()
            return

        # Test connection with a simple query
        try:
            with self.conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        except psycopg2.Error as e:
            print(f"Database connection test failed: {e}")
            self._connect()

    def _execute_query(
        self,
        query: str,
        params: Optional[Tuple[Any, ...]] = None,
        fetch: Optional[str] = None,
        max_retries=2,
    ):
        """Execute query with connection retry logic."""
        for attempt in range(max_retries):
            try:
                self._ensure_connection()
                if self.conn is None:
                    raise psycopg2.Error("Failed to establish database connection")

                with self.conn.cursor() as cur:
                    cur.execute(query, params)
                    if fetch == "one":
                        result = cur.fetchone()
                        self.conn.commit()
                        return result
                    if fetch == "all":
                        result = cur.fetchall()
                        self.conn.commit()
                        return result
                    self.conn.commit()
                return
            except psycopg2.Error as e:
                print(f"Query execution attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)
                    continue
                else:
                    raise

    def get_last_processed_mention_id(self) -> Optional[str]:
        """Fetches the ID of the most recently processed mention."""
        query = "SELECT mention_tweet_id FROM processed_mentions ORDER BY processed_at DESC LIMIT 1"
        result = self._execute_query(query, fetch="one")
        return str(result[0]) if result and result[0] is not None else None

    def is_mention_processed(self, mention_id: str) -> bool:
        """Checks if a mention has already been processed."""
        query = "SELECT id FROM processed_mentions WHERE mention_tweet_id = %s"
        result = self._execute_query(query, (mention_id,), fetch="one")
        return bool(result)

    def log_processed_mention(
        self, mention_id: str, conv_id: str, reply_id: str, reply_content: str
    ):
        """Logs a processed mention and its reply to the database."""
        query = """
            INSERT INTO processed_mentions (mention_tweet_id, conversation_tweet_id, reply_tweet_id, processed_at, reply_content)
            VALUES (%s, %s, %s, %s, %s)
        """
        params = (
            mention_id,
            conv_id,
            reply_id,
            datetime.utcnow().isoformat(),
            reply_content,
        )
        self._execute_query(query, params)

    def is_content_hash_posted(self, content_hash: str) -> bool:
        """Checks if content with this hash has already been posted."""
        query = "SELECT id FROM posted_content WHERE content_hash = %s"
        result = self._execute_query(query, (content_hash,), fetch="one")
        return bool(result)

    def log_posted_tweet(
        self,
        content_hash: str,
        post_type: str,
        tweet_id: str,
        content: str,
        source_url: Optional[str] = None,
        image_url: Optional[str] = None,
    ):
        """Logs a new original tweet to the database."""
        query = """
            INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, image_url, posted_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            content_hash,
            post_type,
            tweet_id,
            content,
            source_url,
            image_url,
            datetime.utcnow().isoformat(),
        )
        self._execute_query(query, params)

    def is_signal_processed(self, content_hash: str) -> bool:
        """Checks if a news signal with this hash has already been logged."""
        query = "SELECT id FROM news_signals WHERE content_hash = %s"
        result = self._execute_query(query, (content_hash,), fetch="one")
        return bool(result)

    def log_news_signal(
        self, source: str, title: str, url: str, content_hash: str, score: int
    ):
        """Logs a new, relevant news signal."""
        query = """
            INSERT INTO news_signals (source, title, url, content_hash, relevance_score, processed, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            source,
            title,
            url,
            content_hash,
            score,
            False,
            datetime.utcnow().isoformat(),
        )
        self._execute_query(query, params)

    def get_unprocessed_signal(self) -> Optional[Dict[str, Any]]:
        """Gets a single, high-priority, unprocessed news signal."""
        query = "SELECT * FROM news_signals WHERE processed = FALSE ORDER BY relevance_score DESC LIMIT 1"

        try:
            self._ensure_connection()
            if self.conn is None:
                raise psycopg2.Error("Failed to establish database connection")
            with self.conn.cursor() as cur:
                cur.execute(query)
                result = cur.fetchone()
                if not result:
                    return None

                # Get column names from cursor description
                if cur.description is None:
                    return None
                colnames = [desc[0] for desc in cur.description]
                return dict(zip(colnames, result))
        except psycopg2.Error as e:
            print(f"Error fetching unprocessed signal: {e}")
            return None

    def mark_signal_as_processed(self, signal_id: int):
        """Marks a news signal as processed to prevent reuse."""
        query = "UPDATE news_signals SET processed = TRUE WHERE id = %s"
        self._execute_query(query, (signal_id,))

    def get_last_post_time_for_type(self, post_type: str) -> Optional[datetime]:
        """Gets the timestamp of the last post of a specific type."""
        query = "SELECT posted_at FROM posted_content WHERE post_type = %s ORDER BY posted_at DESC LIMIT 1"
        result = self._execute_query(query, (post_type,), fetch="one")
        if result and result[0] is not None:
            # Handle both datetime objects and ISO strings
            value = result[0]
            if isinstance(value, datetime):
                return value
            elif isinstance(value, str):
                try:
                    return datetime.fromisoformat(value.replace("Z", "+00:00"))
                except:
                    return None
            else:
                # Try to convert other types to datetime
                try:
                    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                except:
                    return None
        return None

    # --- Proactive Engagement Methods ---

    def has_seen_timeline_tweet(self, tweet_id: int) -> bool:
        """Checks if a tweet from followed timeline has already been seen."""
        query = "SELECT id FROM followed_timeline_log WHERE tweet_id = %s"
        result = self._execute_query(query, (tweet_id,), fetch="one")
        return bool(result)

    def log_timeline_tweet_seen(self, tweet_id: int, author_id: int):
        """Logs that we've seen a tweet from a followed account's timeline."""
        query = """
            INSERT INTO followed_timeline_log (tweet_id, author_id, checked_at, was_engaged)
            VALUES (%s, %s, %s, %s)
        """
        params = (tweet_id, author_id, datetime.utcnow().isoformat(), False)
        self._execute_query(query, params)

    def mark_timeline_tweet_engaged(self, tweet_id: int):
        """Marks a timeline tweet as engaged with."""
        query = (
            "UPDATE followed_timeline_log SET was_engaged = TRUE WHERE tweet_id = %s"
        )
        self._execute_query(query, (tweet_id,))

    def is_proactively_engaged(self, tweet_id: int) -> bool:
        """Checks if we've already proactively engaged with a tweet via hashtag search."""
        query = "SELECT id FROM proactive_engagement_log WHERE tweet_id = %s"
        result = self._execute_query(query, (tweet_id,), fetch="one")
        return bool(result)

    def log_proactive_engagement(self, tweet_id: int, search_query: str):
        """Logs a proactive engagement via hashtag search."""
        query = """
            INSERT INTO proactive_engagement_log (tweet_id, search_query, processed_at)
            VALUES (%s, %s, %s)
        """
        params = (tweet_id, search_query, datetime.utcnow().isoformat())
        self._execute_query(query, params)

    def get_proactive_engagements_today(self) -> int:
        """Gets the count of proactive engagements made today."""
        query = (
            "SELECT COUNT(id) FROM proactive_engagement_log WHERE processed_at >= %s"
        )
        today = datetime.utcnow().date().isoformat()
        result = self._execute_query(query, (f"{today}T00:00:00",), fetch="one")
        if result and result[0] is not None:
            count = result[0]
            return int(count) if isinstance(count, (int, str)) else 0
        return 0

    def log_thread_post(
        self,
        content_hash: str,
        post_type: str,
        tweet_ids: List[str],
        tweets: List[str],
        source_url: Optional[str] = None,
    ):
        """Logs a thread post to the database with all tweet IDs and content."""
        # Log the main thread entry
        main_tweet_id = tweet_ids[0] if tweet_ids else None
        main_content = " | ".join(tweets[:2])  # First two tweets as preview

        query = """
            INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, posted_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        params = (
            content_hash,
            post_type,
            main_tweet_id,
            main_content,
            source_url,
            datetime.utcnow().isoformat(),
        )
        self._execute_query(query, params)

        # Log each individual tweet in the thread
        for i, (tweet_id, tweet_content) in enumerate(zip(tweet_ids, tweets)):
            thread_query = """
                INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, posted_at)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            thread_params = (
                f"{content_hash}_part_{i + 1}",
                f"{post_type}_part",
                tweet_id,
                tweet_content,
                source_url,
                datetime.utcnow().isoformat(),
            )
            self._execute_query(thread_query, thread_params)
