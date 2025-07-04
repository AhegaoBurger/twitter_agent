# src/clients/db_client.py
import psycopg2
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
import config


class PostgresClient:
    def __init__(self):
        # print("DBNAME", config.DBNAME)
        # print("USER", config.USER)
        # print("PASSWORD", config.PASSWORD)
        # print("HOST", config.HOST)
        # print("PORT", config.PORT)
        self.conn = psycopg2.connect(
            dbname=config.DBNAME,
            user=config.USER,
            password=config.PASSWORD,
            host=config.HOST,
            port=config.PORT
        )

    def _execute_query(self, query: str, params: Optional[Tuple] = None, fetch: Optional[str] = None):
        with self.conn.cursor() as cur:
            cur.execute(query, params)
            if fetch == 'one':
                return cur.fetchone()
            if fetch == 'all':
                return cur.fetchall()
            self.conn.commit()

    def get_last_processed_mention_id(self) -> Optional[str]:
        """Fetches the ID of the most recently processed mention."""
        query = "SELECT mention_tweet_id FROM processed_mentions ORDER BY processed_at DESC LIMIT 1"
        result = self._execute_query(query, fetch='one')
        return str(result[0]) if result and result[0] is not None else None

    def is_mention_processed(self, mention_id: str) -> bool:
        """Checks if a mention has already been processed."""
        query = "SELECT id FROM processed_mentions WHERE mention_tweet_id = %s"
        result = self._execute_query(query, (mention_id,), fetch='one')
        return bool(result)

    def log_processed_mention(self, mention_id: str, conv_id: str, reply_id: str, reply_content: str):
        """Logs a processed mention and its reply to the database."""
        query = """
            INSERT INTO processed_mentions (mention_tweet_id, conversation_tweet_id, reply_tweet_id, processed_at, reply_content)
            VALUES (%s, %s, %s, %s, %s)
        """
        params = (mention_id, conv_id, reply_id, datetime.utcnow().isoformat(), reply_content)
        self._execute_query(query, params)

    def is_content_hash_posted(self, content_hash: str) -> bool:
        """Checks if content with this hash has already been posted."""
        query = "SELECT id FROM posted_content WHERE content_hash = %s"
        result = self._execute_query(query, (content_hash,), fetch='one')
        return bool(result)

    def log_posted_tweet(self, content_hash: str, post_type: str, tweet_id: str, content: str, source_url: Optional[str] = None, image_url: Optional[str] = None):
        """Logs a new original tweet to the database."""
        query = """
            INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, image_url, posted_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (content_hash, post_type, tweet_id, content, source_url, image_url, datetime.utcnow().isoformat())
        self._execute_query(query, params)

    def is_signal_processed(self, content_hash: str) -> bool:
        """Checks if a news signal with this hash has already been logged."""
        query = "SELECT id FROM news_signals WHERE content_hash = %s"
        result = self._execute_query(query, (content_hash,), fetch='one')
        return bool(result)

    def log_news_signal(self, source: str, title: str, url: str, content_hash: str, score: int):
        """Logs a new, relevant news signal."""
        query = """
            INSERT INTO news_signals (source, title, url, content_hash, relevance_score, processed, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        params = (source, title, url, content_hash, score, False, datetime.utcnow().isoformat())
        self._execute_query(query, params)

    def get_unprocessed_signal(self) -> Optional[Dict[str, Any]]:
        """Gets a single, high-priority, unprocessed news signal."""
        query = "SELECT * FROM news_signals WHERE processed = FALSE ORDER BY relevance_score DESC LIMIT 1"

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

    def mark_signal_as_processed(self, signal_id: int):
        """Marks a news signal as processed to prevent reuse."""
        query = "UPDATE news_signals SET processed = TRUE WHERE id = %s"
        self._execute_query(query, (signal_id,))

    def get_last_post_time_for_type(self, post_type: str) -> Optional[datetime]:
        """Gets the timestamp of the last post of a specific type."""
        query = "SELECT posted_at FROM posted_content WHERE post_type = %s ORDER BY posted_at DESC LIMIT 1"
        result = self._execute_query(query, (post_type,), fetch='one')
        if result and result[0] is not None:
            # Handle both datetime objects and ISO strings
            if isinstance(result[0], str):
                return datetime.fromisoformat(result[0].replace('Z', '+00:00'))
            elif isinstance(result[0], datetime):
                return result[0]
        return None

    # --- Proactive Engagement Methods ---

    def has_seen_timeline_tweet(self, tweet_id: int) -> bool:
        """Checks if a tweet from followed timeline has already been seen."""
        query = "SELECT id FROM followed_timeline_log WHERE tweet_id = %s"
        result = self._execute_query(query, (tweet_id,), fetch='one')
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
        query = "UPDATE followed_timeline_log SET was_engaged = TRUE WHERE tweet_id = %s"
        self._execute_query(query, (tweet_id,))

    def is_proactively_engaged(self, tweet_id: int) -> bool:
        """Checks if we've already proactively engaged with a tweet via hashtag search."""
        query = "SELECT id FROM proactive_engagement_log WHERE tweet_id = %s"
        result = self._execute_query(query, (tweet_id,), fetch='one')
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
        query = "SELECT COUNT(id) FROM proactive_engagement_log WHERE processed_at >= %s"
        today = datetime.utcnow().date().isoformat()
        result = self._execute_query(query, (f"{today}T00:00:00",), fetch='one')
        if result and result[0] is not None:
            count = result[0]
            return int(count) if isinstance(count, (int, str)) else 0
        return 0

    def log_thread_post(self, content_hash: str, post_type: str, tweet_ids: list, tweets: list, source_url: Optional[str] = None):
        """Logs a thread post to the database with all tweet IDs and content."""
        # Log the main thread entry
        main_tweet_id = tweet_ids[0] if tweet_ids else None
        main_content = " | ".join(tweets[:2])  # First two tweets as preview

        query = """
            INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, posted_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        params = (content_hash, post_type, main_tweet_id, main_content, source_url, datetime.utcnow().isoformat())
        self._execute_query(query, params)

        # Log each individual tweet in the thread
        for i, (tweet_id, tweet_content) in enumerate(zip(tweet_ids, tweets)):
            thread_query = """
                INSERT INTO posted_content (content_hash, post_type, tweet_id, content, source_url, posted_at)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            thread_params = (
                f"{content_hash}_part_{i+1}",
                f"{post_type}_part",
                tweet_id,
                tweet_content,
                source_url,
                datetime.utcnow().isoformat()
            )
            self._execute_query(thread_query, thread_params)
