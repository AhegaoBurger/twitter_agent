# src/clients/db_client.py
from supabase import create_client, Client
from datetime import datetime
from typing import Optional, Dict, Any
import config

class SupabaseClient:
    def __init__(self):
        # Config validation ensures these are not None
        self.client: Client = create_client(
            str(config.SUPABASE_URL),
            str(config.SUPABASE_KEY)
        )

    def get_last_processed_mention_id(self) -> Optional[str]:
        """Fetches the ID of the most recently processed mention."""
        try:
            response = self.client.table('processed_mentions').select('mention_tweet_id').order('processed_at', desc=True).limit(1).execute()
            if response.data:
                return response.data[0]['mention_tweet_id']
        except Exception as e:
            print(f"Error fetching last mention ID: {e}")
        return None

    def is_mention_processed(self, mention_id: str) -> bool:
        """Checks if a mention has already been processed."""
        response = self.client.table('processed_mentions').select('id').eq('mention_tweet_id', mention_id).execute()
        return bool(response.data)

    def log_processed_mention(self, mention_id: str, conv_id: str, reply_id: str, reply_content: str):
        """Logs a processed mention and its reply to the database."""
        self.client.table('processed_mentions').insert({
            'mention_tweet_id': mention_id,
            'conversation_tweet_id': conv_id,
            'reply_tweet_id': reply_id,
            'processed_at': datetime.utcnow().isoformat(),
            'reply_content': reply_content
        }).execute()

    def is_content_hash_posted(self, content_hash: str) -> bool:
        """Checks if content with this hash has already been posted."""
        response = self.client.table('posted_content').select('id').eq('content_hash', content_hash).execute()
        return bool(response.data)

    def log_posted_tweet(self, content_hash: str, post_type: str, tweet_id: str, content: str, source_url: Optional[str] = None, image_url: Optional[str] = None):
        """Logs a new original tweet to the database."""
        self.client.table('posted_content').insert({
            'content_hash': content_hash,
            'post_type': post_type,
            'tweet_id': tweet_id,
            'content': content,
            'source_url': source_url,
            'image_url': image_url,
            'posted_at': datetime.utcnow().isoformat()
        }).execute()

    def is_signal_processed(self, content_hash: str) -> bool:
        """Checks if a news signal with this hash has already been logged."""
        response = self.client.table('news_signals').select('id').eq('content_hash', content_hash).execute()
        return bool(response.data)

    def log_news_signal(self, source: str, title: str, url: str, content_hash: str, score: int):
        """Logs a new, relevant news signal."""
        self.client.table('news_signals').insert({
            'source': source,
            'title': title,
            'url': url,
            'content_hash': content_hash,
            'relevance_score': score,
            'processed': False,
            'created_at': datetime.utcnow().isoformat()
        }).execute()

    def get_unprocessed_signal(self) -> Optional[Dict[str, Any]]:
        """Gets a single, high-priority, unprocessed news signal."""
        response = self.client.table('news_signals').select('*').eq('processed', False).order('relevance_score', desc=True).limit(1).execute()
        return response.data[0] if response.data else None

    def mark_signal_as_processed(self, signal_id: int):
        """Marks a news signal as processed to prevent reuse."""
        self.client.table('news_signals').update({'processed': True}).eq('id', signal_id).execute()

    def get_last_post_time_for_type(self, post_type: str) -> Optional[datetime]:
        """Gets the timestamp of the last post of a specific type."""
        response = self.client.table('posted_content').select('posted_at').eq('post_type', post_type).order('posted_at', desc=True).limit(1).execute()
        if response.data:
            return datetime.fromisoformat(response.data[0]['posted_at'])
        return None

    # --- Proactive Engagement Methods ---

    def has_seen_timeline_tweet(self, tweet_id: int) -> bool:
        """Checks if a tweet from followed timeline has already been seen."""
        response = self.client.table('followed_timeline_log').select('id').eq('tweet_id', tweet_id).execute()
        return bool(response.data)

    def log_timeline_tweet_seen(self, tweet_id: int, author_id: int):
        """Logs that we've seen a tweet from a followed account's timeline."""
        try:
            self.client.table('followed_timeline_log').insert({
                'tweet_id': tweet_id,
                'author_id': author_id,
                'checked_at': datetime.utcnow().isoformat(),
                'was_engaged': False
            }).execute()
        except Exception as e:
            print(f"Error logging timeline tweet: {e}")

    def mark_timeline_tweet_engaged(self, tweet_id: int):
        """Marks a timeline tweet as engaged with."""
        try:
            self.client.table('followed_timeline_log').update({
                'was_engaged': True
            }).eq('tweet_id', tweet_id).execute()
        except Exception as e:
            print(f"Error marking timeline tweet as engaged: {e}")

    def is_proactively_engaged(self, tweet_id: int) -> bool:
        """Checks if we've already proactively engaged with a tweet via hashtag search."""
        response = self.client.table('proactive_engagement_log').select('id').eq('tweet_id', tweet_id).execute()
        return bool(response.data)

    def log_proactive_engagement(self, tweet_id: int, search_query: str):
        """Logs a proactive engagement via hashtag search."""
        try:
            self.client.table('proactive_engagement_log').insert({
                'tweet_id': tweet_id,
                'search_query': search_query,
                'processed_at': datetime.utcnow().isoformat()
            }).execute()
        except Exception as e:
            print(f"Error logging proactive engagement: {e}")

    def get_proactive_engagements_today(self) -> int:
        """Gets the count of proactive engagements made today."""
        try:
            today = datetime.utcnow().date().isoformat()
            response = self.client.table('proactive_engagement_log').select('id').gte('processed_at', f"{today}T00:00:00").execute()
            return len(response.data) if response.data else 0
        except Exception as e:
            print(f"Error getting today's proactive engagement count: {e}")
            return 0
