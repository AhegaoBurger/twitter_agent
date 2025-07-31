# src/models.py
from sqlalchemy import Column, Integer, BigInteger, String, Text, Boolean, DateTime, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.schema import UniqueConstraint
from datetime import datetime
from typing import Optional

Base = declarative_base()


class FollowedTimelineLog(Base):
    """Tracks tweets seen from followed accounts' timelines."""
    __tablename__ = 'followed_timeline_log'

    id = Column(Integer, primary_key=True, autoincrement=True)
    tweet_id = Column(BigInteger, nullable=False, unique=True)
    author_id = Column(BigInteger, nullable=False)
    checked_at = Column(DateTime(timezone=True), default=func.now())
    was_engaged = Column(Boolean, default=False)

    def __repr__(self):
        return f"<FollowedTimelineLog(tweet_id={self.tweet_id}, author_id={self.author_id}, was_engaged={self.was_engaged})>"


class NewsSignal(Base):
    """Stores news signals for processing and posting."""
    __tablename__ = 'news_signals'

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String)
    title = Column(Text)
    url = Column(Text)
    content_hash = Column(String, unique=True)
    relevance_score = Column(Integer)
    processed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.current_timestamp())

    def __repr__(self):
        return f"<NewsSignal(id={self.id}, title='{self.title[:50]}...', processed={self.processed})>"


class PostedContent(Base):
    """Tracks all content that has been posted to avoid duplicates."""
    __tablename__ = 'posted_content'

    id = Column(Integer, primary_key=True, autoincrement=True)
    content_hash = Column(String, unique=True)
    post_type = Column(String)
    tweet_id = Column(BigInteger)
    content = Column(Text)
    source_url = Column(Text)
    posted_at = Column(DateTime, default=func.current_timestamp())
    image_url = Column(Text)

    def __repr__(self):
        return f"<PostedContent(id={self.id}, post_type='{self.post_type}', tweet_id={self.tweet_id})>"


class ProactiveEngagementLog(Base):
    """Logs proactive engagements via hashtag searches."""
    __tablename__ = 'proactive_engagement_log'

    id = Column(Integer, primary_key=True, autoincrement=True)
    tweet_id = Column(BigInteger, nullable=False, unique=True)
    search_query = Column(Text, nullable=False)
    processed_at = Column(DateTime(timezone=True), default=func.now())

    def __repr__(self):
        return f"<ProactiveEngagementLog(tweet_id={self.tweet_id}, search_query='{self.search_query}')>"


class ProcessedMention(Base):
    """Tracks processed mentions and their replies."""
    __tablename__ = 'processed_mentions'

    id = Column(Integer, primary_key=True, autoincrement=True)
    mention_tweet_id = Column(BigInteger, unique=True)
    conversation_tweet_id = Column(BigInteger)
    reply_tweet_id = Column(BigInteger)
    processed_at = Column(DateTime, default=func.current_timestamp())
    reply_content = Column(Text)

    def __repr__(self):
        return f"<ProcessedMention(mention_tweet_id={self.mention_tweet_id}, reply_tweet_id={self.reply_tweet_id})>"
