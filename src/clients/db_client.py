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

    def log_posted_tweet(self, content_hash: str, post_type: str, tweet_id: str, content: str, source_url: Optional[str] = None):
        """Logs a new original tweet to the database."""
        self.client.table('posted_content').insert({
            'content_hash': content_hash,
            'post_type': post_type,
            'tweet_id': tweet_id,
            'content': content,
            'source_url': source_url,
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
