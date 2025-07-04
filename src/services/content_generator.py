# src/services/content_generator.py
from typing import Optional, Tuple, List, Dict, Any
from clients.db_client import PostgresClient
from clients.llm_client import LLMClient
import config
import utils
import random


class ContentGenerator:
    def __init__(self, db_client: PostgresClient, llm_client: LLMClient):
        self.db_client = db_client
        self.llm_client = llm_client

    def create_post_from_signal(self) -> Optional[Tuple[str, str, str, Optional[str]]]:
        """
        If an unprocessed news signal exists, generate a post for it.
        Returns (content, post_type, source_url, image_url) or None.
        """
        signal = self.db_client.get_unprocessed_signal()
        if not signal:
            return None

        print(f"Generating post from news signal ID {signal['id']}: {signal['title']}")
        content = self.llm_client.generate_post_from_news(
            signal["title"], signal["url"]
        )

        # Mark as processed immediately to avoid race conditions
        self.db_client.mark_signal_as_processed(signal["id"])

        # Generate image if enabled and randomly selected
        image_url = None
        if (
            config.IMAGE_GENERATION_ENABLED
            and random.random() < config.IMAGE_GENERATION_PROBABILITY
        ):
            image_prompt = self.llm_client.generate_image_prompt(content)
            image_url = self.llm_client.generate_image(image_prompt)

        return (content, "news_triggered", signal["url"], image_url)

    def create_scheduled_post(self) -> Optional[Tuple[str, str, Optional[str]]]:
        """
        Checks if it's time for a scheduled post and generates one.
        Returns (content, post_type, image_url) or None.
        """
        # Define schedule: {hour_of_day: (post_type, topic)}
        schedule = {
            9: ("daily_fact", "A surprising fact about lion ecology or behavior."),
            14: (
                "hwange_update",
                "A hopeful update about Hwange National Park or a story about Cecil's legacy.",
            ),
            19: (
                "conservation_tip",
                "An actionable tip on how people can contribute to lion conservation.",
            ),
        }

        for hour, (post_type, topic) in schedule.items():
            last_post_time = self.db_client.get_last_post_time_for_type(post_type)
            if utils.is_time_for_scheduled_post(hour, config.TIMEZONE, last_post_time):
                print(f"Generating scheduled post for type: {post_type}")
                content = self.llm_client.generate_scheduled_post(topic)

                # Generate image if enabled and randomly selected
                image_url = None
                if (
                    config.IMAGE_GENERATION_ENABLED
                    and random.random() < config.IMAGE_GENERATION_PROBABILITY
                ):
                    print("Generating image for scheduled post")
                    image_prompt = self.llm_client.generate_image_prompt(content)
                    image_url = self.llm_client.generate_image(image_prompt)
                    print(f"Generated image URL: {image_url}")

                return (content, post_type, image_url)

        return None

    def create_thread(self) -> Optional[Tuple[List[str], str]]:
        """
        Checks if it's time for a weekly thread and generates one.
        Returns (list_of_tweets, post_type) or None.
        """
        # Check if it's time for a weekly thread (e.g., every Friday at 3 PM)
        thread_hour = 15
        post_type = "weekly_thread"

        last_thread_time = self.db_client.get_last_post_time_for_type(post_type)

        # Check if it's time for a weekly thread (7 days = 168 hours)
        if utils.is_time_for_weekly_post(
            thread_hour, config.TIMEZONE, last_thread_time, 168
        ):
            print("Generating weekly thread")
            # if True:
            #     print("Generating weekly thread (MANUALLY TRIGGERED FOR TESTING)")

            # Complex topics for threads - rotate through them
            thread_topics = [
                "the complete story of Cecil the lion and how his death changed conservation forever",
                "how wildlife corridors work and why they're crucial for lion survival in Zimbabwe",
                "the role of local communities in wildlife conservation and why their involvement is essential",
                "how blockchain technology and DAOs are revolutionizing conservation funding transparency",
                "the complex relationship between tourism, conservation, and local communities in Africa",
                "understanding human-wildlife conflict and innovative solutions being implemented in Zimbabwe",
                "the science behind lion pride behavior and what it means for conservation strategies",
            ]

            # Simple rotation based on week number to vary topics
            import datetime

            week_number = datetime.datetime.now().isocalendar()[1]
            topic = thread_topics[week_number % len(thread_topics)]

            tweets = self.llm_client.generate_thread(topic)
            return (tweets, post_type)

        return None

    def create_poll(self) -> Optional[Tuple[Dict[str, Any], str]]:
        """
        Checks if it's time for a weekly poll and generates one.
        Returns (poll_data, post_type) or None.
        poll_data contains: {'question': str, 'options': List[str]}
        """
        # Check if it's time for a weekly poll (e.g., every Wednesday at 12 PM)
        poll_hour = 12
        post_type = "weekly_poll"

        last_poll_time = self.db_client.get_last_post_time_for_type(post_type)

        # Check if it's time for a weekly poll (7 days = 168 hours)
        if utils.is_time_for_weekly_post(
            poll_hour, config.TIMEZONE, last_poll_time, 168
        ):
            print("Generating weekly poll")
            # if True:
            #     print("Generating weekly poll (MANUALLY TRIGGERED FOR TESTING)")

            # Topics for polls - rotate through them
            poll_topics = [
                "the biggest threat to lion populations",
                "the most effective conservation strategy",
                "community involvement in wildlife protection",
                "the role of technology in conservation",
                "wildlife tourism and conservation balance",
            ]

            # Simple rotation based on week number to vary topics
            import datetime

            week_number = datetime.datetime.now().isocalendar()[1]
            topic = poll_topics[week_number % len(poll_topics)]

            poll_data = self.llm_client.generate_poll_content(topic)
            return (poll_data, post_type)

        return None
