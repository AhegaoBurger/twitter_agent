# src/services/content_generator.py
from typing import Optional, Tuple, List, Dict, Any
from clients.db_client import PostgresClient
from clients.llm_client import LLMClient
import config
import utils
import random
import traceback
import sys


class ContentGenerator:
    def __init__(self, db_client: PostgresClient, llm_client: LLMClient):
        self.db_client = db_client
        self.llm_client = llm_client

    def create_post_from_signal(self) -> Optional[Tuple[str, str, str, Optional[str]]]:
        """
        If an unprocessed news signal exists, generate a post for it.
        Returns (content, post_type, source_url, image_url) or None.
        """
        try:
            print("🔍 Checking for unprocessed news signals...")
            signal = self.db_client.get_unprocessed_signal()
            if not signal:
                print("ℹ️  No unprocessed signals found")
                return None

            print(f"📰 Found unprocessed signal:")
            print(f"   - ID: {signal['id']}")
            print(f"   - Title: {signal['title']}")
            print(f"   - URL: {signal['url']}")
            print(f"   - Created: {signal.get('created_at', 'Unknown')}")

            print("🤖 Generating post content from LLM...")
            try:
                content = self.llm_client.generate_post_from_news(
                    signal["title"], signal["url"]
                )
                print(f"✅ Successfully generated content ({len(content)} chars)")
                print(f"   Preview: {content[:100]}{'...' if len(content) > 100 else ''}")
            except Exception as llm_error:
                print(f"❌ LLM content generation failed: {type(llm_error).__name__}: {llm_error}")
                print("📋 Full LLM error traceback:")
                traceback.print_exc()

                # Don't mark as processed if LLM fails
                print("🚫 Not marking signal as processed due to LLM failure")
                return None

            # Mark as processed immediately to avoid race conditions
            try:
                print(f"✅ Marking signal ID {signal['id']} as processed...")
                self.db_client.mark_signal_as_processed(signal["id"])
                print("✅ Signal marked as processed successfully")
            except Exception as db_error:
                print(f"❌ Failed to mark signal as processed: {type(db_error).__name__}: {db_error}")
                print("📋 Database error traceback:")
                traceback.print_exc()
                # Continue anyway since we have the content

            # Generate image if enabled and randomly selected
            image_url = None
            if config.IMAGE_GENERATION_ENABLED:
                print(f"🎨 Image generation enabled (probability: {config.IMAGE_GENERATION_PROBABILITY})")
                if random.random() < config.IMAGE_GENERATION_PROBABILITY:
                    print("🎯 Random selection chose to generate image")
                    try:
                        print("🖼️  Generating image prompt...")
                        image_prompt = self.llm_client.generate_image_prompt(content)
                        print(f"📝 Generated image prompt: {image_prompt}")

                        print("🎨 Generating image...")
                        image_url = self.llm_client.generate_image(image_prompt)
                        if image_url:
                            print(f"✅ Successfully generated image: {image_url}")
                        else:
                            print("⚠️  Image generation returned None")
                    except Exception as img_error:
                        print(f"❌ Image generation failed: {type(img_error).__name__}: {img_error}")
                        print("📋 Image generation error traceback:")
                        traceback.print_exc()
                        image_url = None
                else:
                    print("🎲 Random selection chose not to generate image this time")
            else:
                print("🚫 Image generation disabled in config")

            result = (content, "news_triggered", signal["url"], image_url)
            print(f"🎉 Successfully created post from signal: {len(content)} chars, image: {'Yes' if image_url else 'No'}")
            return result

        except Exception as e:
            print(f"💥 CRITICAL ERROR in create_post_from_signal: {type(e).__name__}: {e}")
            print("📋 Full error traceback:")
            traceback.print_exc()
            print("🔍 Error details:")
            print(f"   - Exception type: {type(e)}")
            print(f"   - Exception args: {e.args}")
            print(f"   - Python version: {sys.version}")
            return None

    def create_scheduled_post(self) -> Optional[Tuple[str, str, Optional[str]]]:
        """
        Checks if it's time for a scheduled post and generates one.
        Returns (content, post_type, image_url) or None.
        """
        try:
            print("⏰ Checking for scheduled posts...")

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

            print(f"📅 Checking {len(schedule)} scheduled time slots...")

            for hour, (post_type, topic) in schedule.items():
                print(f"⏰ Checking {hour}:00 slot for {post_type}...")

                try:
                    last_post_time = self.db_client.get_last_post_time_for_type(post_type)
                    print(f"   Last post time for {post_type}: {last_post_time}")
                except Exception as db_error:
                    print(f"❌ Failed to get last post time for {post_type}: {type(db_error).__name__}: {db_error}")
                    continue

                try:
                    is_time = utils.is_time_for_scheduled_post(hour, config.TIMEZONE, last_post_time)
                    print(f"   Is time for {post_type}? {is_time}")
                except Exception as time_error:
                    print(f"❌ Failed to check time for {post_type}: {type(time_error).__name__}: {time_error}")
                    continue

                if is_time:
                    print(f"🎯 Time to generate scheduled post: {post_type}")
                    print(f"📝 Topic: {topic}")

                    try:
                        print("🤖 Generating scheduled content from LLM...")
                        content = self.llm_client.generate_scheduled_post(topic)
                        print(f"✅ Successfully generated scheduled content ({len(content)} chars)")
                        print(f"   Preview: {content[:100]}{'...' if len(content) > 100 else ''}")
                    except Exception as llm_error:
                        print(f"❌ LLM scheduled content generation failed: {type(llm_error).__name__}: {llm_error}")
                        print("📋 LLM error traceback:")
                        traceback.print_exc()
                        continue

                    # Generate image if enabled and randomly selected
                    image_url = None
                    if config.IMAGE_GENERATION_ENABLED:
                        print(f"🎨 Image generation enabled (probability: {config.IMAGE_GENERATION_PROBABILITY})")
                        if random.random() < config.IMAGE_GENERATION_PROBABILITY:
                            print("🎯 Random selection chose to generate image for scheduled post")
                            try:
                                print("🖼️  Generating image prompt for scheduled post...")
                                image_prompt = self.llm_client.generate_image_prompt(content)
                                print(f"📝 Generated image prompt: {image_prompt}")

                                print("🎨 Generating image for scheduled post...")
                                image_url = self.llm_client.generate_image(image_prompt)
                                if image_url:
                                    print(f"✅ Successfully generated image for scheduled post: {image_url}")
                                else:
                                    print("⚠️  Image generation returned None for scheduled post")
                            except Exception as img_error:
                                print(f"❌ Image generation failed for scheduled post: {type(img_error).__name__}: {img_error}")
                                print("📋 Image generation error traceback:")
                                traceback.print_exc()
                                image_url = None
                        else:
                            print("🎲 Random selection chose not to generate image for scheduled post")
                    else:
                        print("🚫 Image generation disabled in config")

                    result = (content, post_type, image_url)
                    print(f"🎉 Successfully created scheduled post: {post_type}, {len(content)} chars, image: {'Yes' if image_url else 'No'}")
                    return result

            print("ℹ️  No scheduled posts due at this time")
            return None

        except Exception as e:
            print(f"💥 CRITICAL ERROR in create_scheduled_post: {type(e).__name__}: {e}")
            print("📋 Full error traceback:")
            traceback.print_exc()
            return None

    def create_thread(self) -> Optional[Tuple[List[str], str]]:
        """
        Checks if it's time for a weekly thread and generates one.
        Returns (list_of_tweets, post_type) or None.
        """
        try:
            print("🧵 Checking for weekly thread...")

            # Check if it's time for a weekly thread (e.g., every Friday at 3 PM)
            thread_hour = 15
            post_type = "weekly_thread"

            print(f"⏰ Checking thread schedule: {thread_hour}:00 for {post_type}")

            try:
                last_thread_time = self.db_client.get_last_post_time_for_type(post_type)
                print(f"📅 Last thread time: {last_thread_time}")
            except Exception as db_error:
                print(f"❌ Failed to get last thread time: {type(db_error).__name__}: {db_error}")
                return None

            # Check if it's time for a weekly thread (7 days = 168 hours)
            try:
                is_time = utils.is_time_for_weekly_post(
                    thread_hour, config.TIMEZONE, last_thread_time, 168
                )
                print(f"🕐 Is time for weekly thread? {is_time}")
            except Exception as time_error:
                print(f"❌ Failed to check time for weekly thread: {type(time_error).__name__}: {time_error}")
                return None

            if is_time:
                print("🎯 Time to generate weekly thread!")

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
                try:
                    import datetime
                    week_number = datetime.datetime.now().isocalendar()[1]
                    topic = thread_topics[week_number % len(thread_topics)]
                    print(f"📝 Selected topic (week {week_number}): {topic}")
                except Exception as topic_error:
                    print(f"⚠️  Failed to select topic by week, using default: {type(topic_error).__name__}: {topic_error}")
                    topic = thread_topics[0]  # Fallback to first topic

                try:
                    print("🤖 Generating thread from LLM...")
                    tweets = self.llm_client.generate_thread(topic)
                    print(f"✅ Successfully generated thread with {len(tweets)} tweets")
                    for i, tweet in enumerate(tweets, 1):
                        print(f"   Tweet {i} ({len(tweet)} chars): {tweet[:50]}{'...' if len(tweet) > 50 else ''}")
                except Exception as llm_error:
                    print(f"❌ LLM thread generation failed: {type(llm_error).__name__}: {llm_error}")
                    print("📋 LLM error traceback:")
                    traceback.print_exc()
                    return None

                result = (tweets, post_type)
                print(f"🎉 Successfully created thread: {len(tweets)} tweets")
                return result
            else:
                print("ℹ️  Not time for weekly thread yet")
                return None

        except Exception as e:
            print(f"💥 CRITICAL ERROR in create_thread: {type(e).__name__}: {e}")
            print("📋 Full error traceback:")
            traceback.print_exc()
            return None

    def create_poll(self) -> Optional[Tuple[Dict[str, Any], str]]:
        """
        Checks if it's time for a weekly poll and generates one.
        Returns (poll_data, post_type) or None.
        poll_data contains: {'question': str, 'options': List[str]}
        """
        try:
            print("📊 Checking for weekly poll...")

            # Check if it's time for a weekly poll (e.g., every Wednesday at 12 PM)
            poll_hour = 12
            post_type = "weekly_poll"

            print(f"⏰ Checking poll schedule: {poll_hour}:00 for {post_type}")

            try:
                last_poll_time = self.db_client.get_last_post_time_for_type(post_type)
                print(f"📅 Last poll time: {last_poll_time}")
            except Exception as db_error:
                print(f"❌ Failed to get last poll time: {type(db_error).__name__}: {db_error}")
                return None

            # Check if it's time for a weekly poll (7 days = 168 hours)
            try:
                is_time = utils.is_time_for_weekly_post(
                    poll_hour, config.TIMEZONE, last_poll_time, 168
                )
                print(f"🕐 Is time for weekly poll? {is_time}")
            except Exception as time_error:
                print(f"❌ Failed to check time for weekly poll: {type(time_error).__name__}: {time_error}")
                return None

            if is_time:
                print("🎯 Time to generate weekly poll!")

                # Topics for polls - rotate through them
                poll_topics = [
                    "the biggest threat to lion populations",
                    "the most effective conservation strategy",
                    "community involvement in wildlife protection",
                    "the role of technology in conservation",
                    "wildlife tourism and conservation balance",
                ]

                # Simple rotation based on week number to vary topics
                try:
                    import datetime
                    week_number = datetime.datetime.now().isocalendar()[1]
                    topic = poll_topics[week_number % len(poll_topics)]
                    print(f"📝 Selected poll topic (week {week_number}): {topic}")
                except Exception as topic_error:
                    print(f"⚠️  Failed to select poll topic by week, using default: {type(topic_error).__name__}: {topic_error}")
                    topic = poll_topics[0]  # Fallback to first topic

                try:
                    print("🤖 Generating poll content from LLM...")
                    poll_data = self.llm_client.generate_poll_content(topic)
                    print(f"✅ Successfully generated poll:")
                    print(f"   Question ({len(poll_data.get('question', ''))} chars): {poll_data.get('question', 'N/A')}")
                    print(f"   Options ({len(poll_data.get('options', []))}): {poll_data.get('options', [])}")
                except Exception as llm_error:
                    print(f"❌ LLM poll generation failed: {type(llm_error).__name__}: {llm_error}")
                    print("📋 LLM error traceback:")
                    traceback.print_exc()
                    return None

                result = (poll_data, post_type)
                print(f"🎉 Successfully created poll")
                return result
            else:
                print("ℹ️  Not time for weekly poll yet")
                return None

        except Exception as e:
            print(f"💥 CRITICAL ERROR in create_poll: {type(e).__name__}: {e}")
            print("📋 Full error traceback:")
            traceback.print_exc()
            return None
