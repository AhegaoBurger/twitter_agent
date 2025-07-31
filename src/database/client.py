# src/clients/db_client.py
from datetime import datetime, date
from typing import Optional, Dict, Any, List
# Remove unused Session import
from sqlalchemy import func
# Remove unused contextmanager import

# Import our database setup and models
from .connection import db_manager, db_session, init_db
from .models import (
    ProcessedMention,
    PostedContent,
    NewsSignal,
    FollowedTimelineLog,
    ProactiveEngagementLog
)


class PostgresClient:
    """SQLAlchemy-based database client for posting bot operations."""

    def __init__(self):
        """Initialize database client and ensure tables exist."""
        try:
            # Test connection and create tables if needed
            if not db_manager.test_connection():
                raise Exception("Failed to connect to database")

            # Initialize database tables
            init_db()
            print("Database client initialized successfully")

        except Exception as e:
            print(f"Failed to initialize database client: {e}")
            raise

    def get_last_processed_mention_id(self) -> Optional[str]:
        """Fetches the ID of the most recently processed mention."""
        with db_session() as session:
            result = (
                session.query(ProcessedMention.mention_tweet_id)
                .order_by(ProcessedMention.processed_at.desc())
                .first()
            )
            return str(result[0]) if result and result[0] is not None else None

    def is_mention_processed(self, mention_id: str) -> bool:
        """Checks if a mention has already been processed."""
        with db_session() as session:
            result = (
                session.query(ProcessedMention.id)
                .filter(ProcessedMention.mention_tweet_id == int(mention_id))
                .first()
            )
            return bool(result)

    def log_processed_mention(
        self, mention_id: str, conv_id: str, reply_id: str, reply_content: str
    ):
        """Logs a processed mention and its reply to the database."""
        with db_session() as session:
            mention = ProcessedMention(
                mention_tweet_id=int(mention_id),
                conversation_tweet_id=int(conv_id),
                reply_tweet_id=int(reply_id),
                processed_at=datetime.utcnow(),
                reply_content=reply_content
            )
            session.add(mention)

    def is_content_hash_posted(self, content_hash: str) -> bool:
        """Checks if content with this hash has already been posted."""
        with db_session() as session:
            result = (
                session.query(PostedContent.id)
                .filter(PostedContent.content_hash == content_hash)
                .first()
            )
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
        with db_session() as session:
            posted_content = PostedContent(
                content_hash=content_hash,
                post_type=post_type,
                tweet_id=int(tweet_id),
                content=content,
                source_url=source_url,
                image_url=image_url,
                posted_at=datetime.utcnow()
            )
            session.add(posted_content)

    def is_signal_processed(self, content_hash: str) -> bool:
        """Checks if a news signal with this hash has already been logged."""
        with db_session() as session:
            result = (
                session.query(NewsSignal.id)
                .filter(NewsSignal.content_hash == content_hash)
                .first()
            )
            return bool(result)

    def log_news_signal(
        self, source: str, title: str, url: str, content_hash: str, score: int
    ):
        """Logs a new, relevant news signal."""
        with db_session() as session:
            signal = NewsSignal(
                source=source,
                title=title,
                url=url,
                content_hash=content_hash,
                relevance_score=score,
                processed=False,
                created_at=datetime.utcnow()
            )
            session.add(signal)

    def get_unprocessed_signal(self) -> Optional[Dict[str, Any]]:
        """Gets a single, high-priority, unprocessed news signal."""
        with db_session() as session:
            result = (
                session.query(NewsSignal)
                .filter(NewsSignal.processed == False)
                .order_by(NewsSignal.relevance_score.desc())
                .first()
            )

            if not result:
                return None

            return {
                'id': result.id,
                'source': result.source,
                'title': result.title,
                'url': result.url,
                'content_hash': result.content_hash,
                'relevance_score': result.relevance_score,
                'processed': result.processed,
                'created_at': result.created_at
            }

    def mark_signal_as_processed(self, signal_id: int):
        """Marks a news signal as processed to prevent reuse."""
        with db_session() as session:
            signal = session.query(NewsSignal).filter(NewsSignal.id == signal_id).first()
            if signal:
                # Update the processed field
                session.query(NewsSignal).filter(NewsSignal.id == signal_id).update(
                    {NewsSignal.processed: True}
                )

    def get_last_post_time_for_type(self, post_type: str) -> Optional[datetime]:
        """Gets the timestamp of the last post of a specific type."""
        with db_session() as session:
            result = (
                session.query(PostedContent.posted_at)
                .filter(PostedContent.post_type == post_type)
                .order_by(PostedContent.posted_at.desc())
                .first()
            )

            if result and result[0] is not None:
                value = result[0]
                if isinstance(value, datetime):
                    return value
                elif isinstance(value, str):
                    try:
                        return datetime.fromisoformat(value.replace("Z", "+00:00"))
                    except:
                        return None
                else:
                    try:
                        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                    except:
                        return None
            return None

    # --- Proactive Engagement Methods ---

    def has_seen_timeline_tweet(self, tweet_id: int) -> bool:
        """Checks if a tweet from followed timeline has already been seen."""
        with db_session() as session:
            result = (
                session.query(FollowedTimelineLog.id)
                .filter(FollowedTimelineLog.tweet_id == tweet_id)
                .first()
            )
            return bool(result)

    def log_timeline_tweet_seen(self, tweet_id: int, author_id: int):
        """Logs that we've seen a tweet from a followed account's timeline."""
        with db_session() as session:
            log_entry = FollowedTimelineLog(
                tweet_id=tweet_id,
                author_id=author_id,
                checked_at=datetime.utcnow(),
                was_engaged=False
            )
            session.add(log_entry)

    def mark_timeline_tweet_engaged(self, tweet_id: int):
        """Marks a timeline tweet as engaged with."""
        with db_session() as session:
            # Update the was_engaged field
            session.query(FollowedTimelineLog).filter(
                FollowedTimelineLog.tweet_id == tweet_id
            ).update({FollowedTimelineLog.was_engaged: True})

    def is_proactively_engaged(self, tweet_id: int) -> bool:
        """Checks if we've already proactively engaged with a tweet via hashtag search."""
        with db_session() as session:
            result = (
                session.query(ProactiveEngagementLog.id)
                .filter(ProactiveEngagementLog.tweet_id == tweet_id)
                .first()
            )
            return bool(result)

    def log_proactive_engagement(self, tweet_id: int, search_query: str):
        """Logs a proactive engagement via hashtag search."""
        with db_session() as session:
            engagement = ProactiveEngagementLog(
                tweet_id=tweet_id,
                search_query=search_query,
                processed_at=datetime.utcnow()
            )
            session.add(engagement)

    def get_proactive_engagements_today(self) -> int:
        """Gets the count of proactive engagements made today."""
        with db_session() as session:
            today = date.today()
            today_start = datetime.combine(today, datetime.min.time())

            count = (
                session.query(func.count(ProactiveEngagementLog.id))
                .filter(ProactiveEngagementLog.processed_at >= today_start)
                .scalar()
            )
            return int(count) if count is not None else 0

    def log_thread_post(
        self,
        content_hash: str,
        post_type: str,
        tweet_ids: List[str],
        tweets: List[str],
        source_url: Optional[str] = None,
    ):
        """Logs a thread post to the database with all tweet IDs and content."""
        with db_session() as session:
            # Log the main thread entry
            main_tweet_id = int(tweet_ids[0]) if tweet_ids else None
            main_content = " | ".join(tweets[:2])  # First two tweets as preview

            main_post = PostedContent(
                content_hash=content_hash,
                post_type=post_type,
                tweet_id=main_tweet_id,
                content=main_content,
                source_url=source_url,
                posted_at=datetime.utcnow()
            )
            session.add(main_post)

            # Log each individual tweet in the thread
            for i, (tweet_id, tweet_content) in enumerate(zip(tweet_ids, tweets)):
                thread_post = PostedContent(
                    content_hash=f"{content_hash}_part_{i + 1}",
                    post_type=f"{post_type}_part",
                    tweet_id=int(tweet_id),
                    content=tweet_content,
                    source_url=source_url,
                    posted_at=datetime.utcnow()
                )
                session.add(thread_post)

    def close(self):
        """Close database connections."""
        db_manager.close()
