# src/services/content_generator.py
from typing import Optional, Tuple
from clients.db_client import SupabaseClient
from clients.llm_client import LLMClient
import config
import utils

class ContentGenerator:
    def __init__(self, db_client: SupabaseClient, llm_client: LLMClient):
        self.db_client = db_client
        self.llm_client = llm_client

    def create_post_from_signal(self) -> Optional[Tuple[str, str, str]]:
        """
        If an unprocessed news signal exists, generate a post for it.
        Returns (content, post_type, source_url) or None.
        """
        signal = self.db_client.get_unprocessed_signal()
        if not signal:
            return None

        print(f"Generating post from news signal ID {signal['id']}: {signal['title']}")
        content = self.llm_client.generate_post_from_news(signal['title'], signal['url'])

        # Mark as processed immediately to avoid race conditions
        self.db_client.mark_signal_as_processed(signal['id'])

        return (content, 'news_triggered', signal['url'])

    def create_scheduled_post(self) -> Optional[Tuple[str, str]]:
        """
        Checks if it's time for a scheduled post and generates one.
        Returns (content, post_type) or None.
        """
        # Define schedule: {hour_of_day: (post_type, topic)}
        schedule = {
            9:  ('daily_fact', "A surprising fact about lion ecology or behavior."),
            14: ('hwange_update', "A hopeful update about Hwange National Park or a story about Cecil's legacy."),
            19: ('conservation_tip', "An actionable tip on how people can contribute to lion conservation.")
        }

        for hour, (post_type, topic) in schedule.items():
            last_post_time = self.db_client.get_last_post_time_for_type(post_type)
            if utils.is_time_for_scheduled_post(hour, config.TIMEZONE, last_post_time):
                print(f"Generating scheduled post for type: {post_type}")
                content = self.llm_client.generate_scheduled_post(topic)
                return (content, post_type)

        return None
