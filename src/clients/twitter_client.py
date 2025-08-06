# src/clients/twitter_client.py
import tweepy
from typing import List, Optional, Any
import config
import requests
import io
import time
import traceback
from utils.twitter_validation import TwitterValidator


class TwitterClient:
    def __init__(self):
        self.client = tweepy.Client(
            bearer_token=config.TWITTER_BEARER_TOKEN,
            consumer_key=config.TWITTER_API_KEY,
            consumer_secret=config.TWITTER_API_KEY_SECRET,
            access_token=config.TWITTER_ACCESS_TOKEN,
            access_token_secret=config.TWITTER_ACCESS_TOKEN_SECRET,
            wait_on_rate_limit=True,  # Automatically wait if rate limited
        )
        self.last_request_time = 0
        self.min_request_interval = 2  # Minimum seconds between requests
        self.validator = TwitterValidator()  # Use shared validator

    def _rate_limit_wait(self):
        """Ensure minimum time between requests."""
        current_time = time.time()
        elapsed = current_time - self.last_request_time
        if elapsed < self.min_request_interval:
            wait_time = self.min_request_interval - elapsed
            print(f"Rate limiting: waiting {wait_time:.2f} seconds")
            time.sleep(wait_time)
        self.last_request_time = time.time()

    def _prepare_tweet(self, text: str, context: str = "") -> str:
        """
        Prepares tweet text for posting by validating and truncating if needed.

        Args:
            text: The tweet text to prepare
            context: Context for logging (e.g., "reply", "tweet", "poll")

        Returns:
            Validated and potentially truncated tweet text
        """
        validation = self.validator.validate_tweet(text)

        if validation['valid']:
            return text

        print(f"⚠️  {context} too long ({validation['weighted_length']} weighted chars), truncating...")
        truncated = self.validator.smart_truncate(text)

        # Log the truncation
        new_validation = self.validator.validate_tweet(truncated)
        print(f"✂️  Truncated to {new_validation['weighted_length']} weighted chars")

        return truncated

    def get_mentions(
        self, since_id: Optional[str] = None
    ) -> Optional[List[tweepy.Tweet]]:
        """
        Fetches mentions for the bot's user ID.
        Uses `since_id` to only get tweets newer than the last processed one.
        """
        try:
            self._rate_limit_wait()
            mentions = self.client.get_users_mentions(
                id=config.TWITTER_BOT_USER_ID,
                since_id=since_id,
                tweet_fields=["conversation_id", "author_id", "created_at"],
                expansions=["author_id"],
            )
            return getattr(mentions, "data", None) if mentions else None
        except Exception as e:
            print(f"Error fetching mentions: {e}")
            traceback.print_exc()
            return None

    def post_reply(self, text: str, reply_to_id: str) -> Optional[Any]:
        """Posts a tweet as a reply to a specific tweet."""
        try:
            # Prepare and validate the reply
            prepared_text = self._prepare_tweet(text, "Reply")

            print(f"Posting reply ({len(prepared_text)} chars): {prepared_text[:50]}{'...' if len(prepared_text) > 50 else ''}")
            self._rate_limit_wait()
            response = self.client.create_tweet(
                text=prepared_text, in_reply_to_tweet_id=reply_to_id
            )

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted reply to {reply_to_id}. New tweet ID: {tweet_data['id']}")
            return response
        except tweepy.TweepyException as e:
            print(f"Error posting reply: {e}")
            traceback.print_exc()
            return None

    def post_tweet(self, text: str) -> Optional[Any]:
        """Posts a new, original tweet."""
        try:
            # Prepare and validate the tweet
            prepared_text = self._prepare_tweet(text, "Tweet")

            validation = self.validator.validate_tweet(prepared_text)
            print(f"Posting tweet ({validation['weighted_length']} weighted chars, {validation['url_count']} URLs): {prepared_text[:50]}{'...' if len(prepared_text) > 50 else ''}")

            self._rate_limit_wait()
            response = self.client.create_tweet(text=prepared_text)

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted new tweet. ID: {tweet_data['id']}")
            return response
        except tweepy.TweepyException as e:
            print(f"Error posting tweet: {e}")
            traceback.print_exc()
            return None

    def post_tweet_with_image(self, text: str, image_url: str) -> Optional[Any]:
        """Posts a tweet with an attached image."""
        try:
            # Download the image from the URL
            print(f"Downloading image from: {image_url}")
            image_response = requests.get(image_url, timeout=30)
            image_response.raise_for_status()

            # Create a file-like object from the image data
            image_data = io.BytesIO(image_response.content)

            # Create API v1.1 client for media upload (v2 doesn't support media upload yet)
            auth = tweepy.OAuthHandler(
                config.TWITTER_API_KEY, config.TWITTER_API_KEY_SECRET
            )
            auth.set_access_token(
                config.TWITTER_ACCESS_TOKEN, config.TWITTER_ACCESS_TOKEN_SECRET
            )
            api_v1 = tweepy.API(auth)

            # Upload the image
            media = api_v1.media_upload(filename="generated_image.jpg", file=image_data)
            print(f"Uploaded image with media ID: {media.media_id}")

            # Prepare and validate the tweet text
            prepared_text = self._prepare_tweet(text, "Tweet with image")

            validation = self.validator.validate_tweet(prepared_text)
            print(f"Posting tweet with image ({validation['weighted_length']} weighted chars): {prepared_text[:50]}{'...' if len(prepared_text) > 50 else ''}")

            self._rate_limit_wait()
            response = self.client.create_tweet(text=prepared_text, media_ids=[media.media_id])

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted tweet with image. ID: {tweet_data['id']}")
            return response

        except requests.RequestException as e:
            print(f"Error downloading image: {e}")
            traceback.print_exc()
            return None
        except tweepy.TweepyException as e:
            print(f"Error posting tweet with image: {e}")
            traceback.print_exc()
            return None
        except Exception as e:
            print(f"Unexpected error posting tweet with image: {e}")
            traceback.print_exc()
            return None

    def post_poll(
        self, question: str, options: List[str], duration_minutes: int = 1440
    ) -> Optional[Any]:
        """
        Posts a Twitter poll.

        Args:
            question: The poll question text
            options: List of 2-4 poll options (each max 25 characters)
            duration_minutes: Poll duration in minutes (default 24 hours)
        """
        try:
            # Validate poll options
            valid, validated_options, errors = self.validator.validate_poll_options(options)

            if errors:
                for error in errors:
                    print(f"Poll validation error: {error}")

                if not valid:
                    print("Poll validation failed, cannot post")
                    return None

            # Prepare and validate the poll question
            prepared_question = self._prepare_tweet(question, "Poll question")

            validation = self.validator.validate_tweet(prepared_question)
            print(f"Posting poll ({validation['weighted_length']} weighted chars): {prepared_question[:50]}{'...' if len(prepared_question) > 50 else ''}")
            print(f"Poll options: {validated_options}")

            self._rate_limit_wait()
            response = self.client.create_tweet(
                text=prepared_question,
                poll_options=validated_options,
                poll_duration_minutes=duration_minutes,
            )

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted poll. ID: {tweet_data['id']}")
            return response
        except tweepy.TweepyException as e:
            print(f"Error posting poll: {e}")
            traceback.print_exc()
            return None

    def post_thread(self, tweets: List[str]) -> Optional[List[Any]]:
        """
        Posts a series of tweets as a thread.

        Args:
            tweets: List of tweet texts to post as a thread

        Returns:
            List of tweet responses or None if error
        """
        if not tweets:
            print("Error: No tweets provided for thread")
            return None

        try:
            # Validate and prepare all tweets in the thread
            prepared_tweets = self.validator.prepare_thread(tweets)

            responses = []
            previous_tweet_id = None

            for i, tweet_text in enumerate(prepared_tweets):
                validation = self.validator.validate_tweet(tweet_text)
                print(f"Posting thread tweet {i + 1}/{len(prepared_tweets)} ({validation['weighted_length']} weighted chars): {tweet_text[:50]}{'...' if len(tweet_text) > 50 else ''}")

                if previous_tweet_id is None:
                    # First tweet in the thread
                    self._rate_limit_wait()
                    response = self.client.create_tweet(text=tweet_text)
                else:
                    # Reply to the previous tweet
                    self._rate_limit_wait()
                    response = self.client.create_tweet(
                        text=tweet_text, in_reply_to_tweet_id=previous_tweet_id
                    )

                if response and hasattr(response, "data") and getattr(response, "data", None):
                    tweet_data = getattr(response, "data", {})
                    if isinstance(tweet_data, dict) and "id" in tweet_data:
                        previous_tweet_id = tweet_data["id"]
                        responses.append(response)
                        print(f"Posted thread tweet {i + 1}/{len(prepared_tweets)}. ID: {tweet_data['id']}")
                    else:
                        print(f"Error: Invalid response format for tweet {i + 1}")
                        break
                else:
                    print(f"Error: Failed to post tweet {i + 1}")
                    break

            if responses:
                print(f"Successfully posted thread with {len(responses)} tweets")
                return responses
            else:
                print("Failed to post any tweets in thread")
                return None

        except tweepy.TweepyException as e:
            print(f"Error posting thread: {e}")
            return None

    def get_followed_accounts(self) -> Optional[List[tweepy.User]]:
        """
        Fetches a list of users the bot is following.
        Note: This might be restricted on free tier, use manual list in config instead.
        """
        try:
            response = self.client.get_users_following(id=config.TWITTER_BOT_USER_ID)
            print(response)
            return getattr(response, "data", None) if response else None
        except Exception as e:
            print(f"Error fetching followed accounts: {e}. Consider using manual list in config.")
            return None

    def get_user_timeline(
        self, user_id: str, max_results: int = 5
    ) -> Optional[List[tweepy.Tweet]]:
        """
        Fetches recent tweets from a specific user's timeline.

        Args:
            user_id: The user ID to fetch tweets from
            max_results: Maximum number of tweets to fetch (default 5)
        """
        try:
            timeline = self.client.get_users_tweets(
                id=user_id,
                max_results=max_results,
                exclude=["retweets", "replies"],  # Focus on original posts
                tweet_fields=["author_id", "public_metrics", "created_at"],
            )
            return getattr(timeline, "data", None) if timeline else None
        except Exception as e:
            print(f"Error fetching timeline for user {user_id}: {e}")
            return None

    def search_recent_tweets(
        self, query: str, max_results: int = 10
    ) -> Optional[List[tweepy.Tweet]]:
        """
        Search for recent tweets matching a query.

        Args:
            query: Search query (e.g., "#LionConservation -is:retweet -is:reply lang:en")
            max_results: Maximum number of tweets to return (default 10)
        """
        try:
            tweets = self.client.search_recent_tweets(
                query=query,
                max_results=max_results,
                tweet_fields=["author_id", "public_metrics", "created_at"],
            )
            return getattr(tweets, "data", None) if tweets else None
        except Exception as e:
            print(f"Error searching tweets with query '{query}': {e}")
            return None
