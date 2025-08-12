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
        # Create client with rate limit handling DISABLED to handle it manually
        self.client = tweepy.Client(
            bearer_token=config.TWITTER_BEARER_TOKEN,
            consumer_key=config.TWITTER_API_KEY,
            consumer_secret=config.TWITTER_API_KEY_SECRET,
            access_token=config.TWITTER_ACCESS_TOKEN,
            access_token_secret=config.TWITTER_ACCESS_TOKEN_SECRET,
            wait_on_rate_limit=False,  # Changed to False to handle manually
        )
        self.last_request_time = 0
        self.min_request_interval = 3  # Increased from 2 to 3 seconds
        self.validator = TwitterValidator()
        self.rate_limit_reset_time = None
        self.max_retry_attempts = 3

    def _rate_limit_wait(self):
        """Ensure minimum time between requests."""
        current_time = time.time()

        # Check if we're in a rate limit cooldown period
        if self.rate_limit_reset_time and current_time < self.rate_limit_reset_time:
            wait_time = self.rate_limit_reset_time - current_time
            if wait_time > 60:  # If more than 1 minute, skip this request
                print(f"Rate limit reset in {wait_time:.0f} seconds. Skipping request.")
                raise tweepy.TooManyRequests("Rate limit active, skipping request")
            else:
                print(f"Rate limiting: waiting {wait_time:.2f} seconds for reset")
                time.sleep(wait_time)
                self.rate_limit_reset_time = None

        # Regular interval limiting
        elapsed = current_time - self.last_request_time
        if elapsed < self.min_request_interval:
            wait_time = self.min_request_interval - elapsed
            print(f"Rate limiting: waiting {wait_time:.2f} seconds")
            time.sleep(wait_time)
        self.last_request_time = time.time()

    def _handle_rate_limit_error(self, e: tweepy.TooManyRequests):
        """Handle rate limit errors without blocking the entire cycle."""
        try:
            # Try to get reset time from headers
            if hasattr(e, 'response') and e.response:
                reset_time = e.response.headers.get('x-rate-limit-reset')
                if reset_time:
                    self.rate_limit_reset_time = float(reset_time)
                    wait_time = self.rate_limit_reset_time - time.time()
                    print(f"Rate limit hit. Reset in {wait_time:.0f} seconds.")

                    # If wait time is too long, don't block
                    if wait_time > 300:  # More than 5 minutes
                        print("Rate limit wait too long. Will retry in next cycle.")
                        return False
                    elif wait_time > 0:
                        print(f"Waiting {wait_time:.0f} seconds for rate limit reset...")
                        time.sleep(min(wait_time + 1, 60))  # Wait max 60 seconds
                        return True

            # Fallback: wait a shorter time
            print("Rate limit hit. Waiting 60 seconds before retry...")
            time.sleep(60)
            return True

        except Exception as ex:
            print(f"Error handling rate limit: {ex}")
            return False

    def _make_request_with_retry(self, request_func, *args, **kwargs):
        """Make a request with retry logic for rate limits and connection errors."""
        for attempt in range(self.max_retry_attempts):
            try:
                self._rate_limit_wait()
                return request_func(*args, **kwargs)

            except tweepy.TooManyRequests as e:
                print(f"Rate limit error on attempt {attempt + 1}")
                if attempt < self.max_retry_attempts - 1:
                    if self._handle_rate_limit_error(e):
                        continue  # Retry after waiting
                raise  # Re-raise if we can't handle it or it's the last attempt

            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as e:
                print(f"Connection error on attempt {attempt + 1}: {e}")
                if attempt < self.max_retry_attempts - 1:
                    wait_time = (attempt + 1) * 5  # Exponential backoff
                    print(f"Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)
                    continue
                raise  # Re-raise on last attempt

            except Exception as e:
                print(f"Unexpected error on attempt {attempt + 1}: {e}")
                raise  # Don't retry on unexpected errors

        return None

    def _prepare_tweet(self, text: str, context: str = "") -> str:
        """Prepares tweet text for posting by validating and truncating if needed."""
        validation = self.validator.validate_tweet(text)

        if validation['valid']:
            return text

        print(f"⚠️  {context} too long ({validation['weighted_length']} weighted chars), truncating...")
        truncated = self.validator.smart_truncate(text)

        new_validation = self.validator.validate_tweet(truncated)
        print(f"✂️  Truncated to {new_validation['weighted_length']} weighted chars")

        return truncated

    def get_mentions(
        self, since_id: Optional[str] = None
    ) -> Optional[List[tweepy.Tweet]]:
        """Fetches mentions for the bot's user ID with retry logic."""
        try:
            def _get_mentions():
                return self.client.get_users_mentions(
                    id=config.TWITTER_BOT_USER_ID,
                    since_id=since_id,
                    tweet_fields=["conversation_id", "author_id", "created_at"],
                    expansions=["author_id"],
                )

            mentions = self._make_request_with_retry(_get_mentions)
            return getattr(mentions, "data", None) if mentions else None

        except tweepy.TooManyRequests:
            print("Rate limit for mentions. Skipping this cycle.")
            return None
        except Exception as e:
            print(f"Error fetching mentions: {e}")
            return None

    def post_reply(self, text: str, reply_to_id: str) -> Optional[Any]:
        """Posts a tweet as a reply to a specific tweet."""
        try:
            prepared_text = self._prepare_tweet(text, "Reply")
            print(f"Posting reply ({len(prepared_text)} chars): {prepared_text[:50]}{'...' if len(prepared_text) > 50 else ''}")

            def _post_reply():
                return self.client.create_tweet(
                    text=prepared_text,
                    in_reply_to_tweet_id=reply_to_id
                )

            response = self._make_request_with_retry(_post_reply)

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted reply to {reply_to_id}. New tweet ID: {tweet_data['id']}")
            return response

        except tweepy.TooManyRequests:
            print("Rate limit for replies. Skipping.")
            return None
        except Exception as e:
            print(f"Error posting reply: {e}")
            return None

    def post_tweet(self, text: str) -> Optional[Any]:
        """Posts a new, original tweet."""
        try:
            prepared_text = self._prepare_tweet(text, "Tweet")
            validation = self.validator.validate_tweet(prepared_text)
            print(f"Posting tweet ({validation['weighted_length']} weighted chars, {validation['url_count']} URLs): {prepared_text[:50]}{'...' if len(prepared_text) > 50 else ''}")

            def _post_tweet():
                return self.client.create_tweet(text=prepared_text)

            response = self._make_request_with_retry(_post_tweet)

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted new tweet. ID: {tweet_data['id']}")
            return response

        except tweepy.TooManyRequests:
            print("Rate limit for tweets. Skipping.")
            return None
        except Exception as e:
            print(f"Error posting tweet: {e}")
            return None

    def post_tweet_with_image(self, text: str, image_url: str) -> Optional[Any]:
        """Posts a tweet with an attached image."""
        try:
            # Download the image from the URL with timeout
            print(f"Downloading image from: {image_url}")
            image_response = requests.get(image_url, timeout=30)
            image_response.raise_for_status()

            # Create a file-like object from the image data
            image_data = io.BytesIO(image_response.content)

            # Create API v1.1 client for media upload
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

            def _post_with_image():
                return self.client.create_tweet(text=prepared_text, media_ids=[media.media_id])

            response = self._make_request_with_retry(_post_with_image)

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted tweet with image. ID: {tweet_data['id']}")
            return response

        except tweepy.TooManyRequests:
            print("Rate limit for tweets with images. Skipping.")
            return None
        except requests.RequestException as e:
            print(f"Error downloading image: {e}")
            return None
        except Exception as e:
            print(f"Error posting tweet with image: {e}")
            return None

    def post_poll(
        self, question: str, options: List[str], duration_minutes: int = 1440
    ) -> Optional[Any]:
        """Posts a Twitter poll."""
        try:
            valid, validated_options, errors = self.validator.validate_poll_options(options)

            if errors:
                for error in errors:
                    print(f"Poll validation error: {error}")

                if not valid:
                    print("Poll validation failed, cannot post")
                    return None

            prepared_question = self._prepare_tweet(question, "Poll question")
            validation = self.validator.validate_tweet(prepared_question)
            print(f"Posting poll ({validation['weighted_length']} weighted chars): {prepared_question[:50]}{'...' if len(prepared_question) > 50 else ''}")
            print(f"Poll options: {validated_options}")

            def _post_poll():
                return self.client.create_tweet(
                    text=prepared_question,
                    poll_options=validated_options,
                    poll_duration_minutes=duration_minutes,
                )

            response = self._make_request_with_retry(_post_poll)

            if response and hasattr(response, "data") and getattr(response, "data", None):
                tweet_data = getattr(response, "data", {})
                if isinstance(tweet_data, dict) and "id" in tweet_data:
                    print(f"Posted poll. ID: {tweet_data['id']}")
            return response

        except tweepy.TooManyRequests:
            print("Rate limit for polls. Skipping.")
            return None
        except Exception as e:
            print(f"Error posting poll: {e}")
            return None

    def post_thread(self, tweets: List[str]) -> Optional[List[Any]]:
        """Posts a series of tweets as a thread."""
        if not tweets:
            print("Error: No tweets provided for thread")
            return None

        try:
            prepared_tweets = self.validator.prepare_thread(tweets)
            responses = []
            previous_tweet_id = None

            for i, tweet_text in enumerate(prepared_tweets):
                validation = self.validator.validate_tweet(tweet_text)
                print(f"Posting thread tweet {i + 1}/{len(prepared_tweets)} ({validation['weighted_length']} weighted chars): {tweet_text[:50]}{'...' if len(tweet_text) > 50 else ''}")

                if previous_tweet_id is None:
                    def _post_first():
                        return self.client.create_tweet(text=tweet_text)
                    response = self._make_request_with_retry(_post_first)
                else:
                    def _post_reply():
                        return self.client.create_tweet(
                            text=tweet_text,
                            in_reply_to_tweet_id=previous_tweet_id
                        )
                    response = self._make_request_with_retry(_post_reply)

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

        except tweepy.TooManyRequests:
            print("Rate limit for thread. Skipping.")
            return None
        except Exception as e:
            print(f"Error posting thread: {e}")
            return None

    def get_followed_accounts(self) -> Optional[List[tweepy.User]]:
        """Fetches a list of users the bot is following."""
        try:
            def _get_following():
                return self.client.get_users_following(id=config.TWITTER_BOT_USER_ID)

            response = self._make_request_with_retry(_get_following)
            return getattr(response, "data", None) if response else None

        except tweepy.TooManyRequests:
            print("Rate limit for following list. Using manual list from config.")
            return None
        except Exception as e:
            print(f"Error fetching followed accounts: {e}. Using manual list from config.")
            return None

    def get_user_timeline(
        self, user_id: str, max_results: int = 5
    ) -> Optional[List[tweepy.Tweet]]:
        """Fetches recent tweets from a specific user's timeline."""
        try:
            def _get_timeline():
                return self.client.get_users_tweets(
                    id=user_id,
                    max_results=max_results,
                    exclude=["retweets", "replies"],
                    tweet_fields=["author_id", "public_metrics", "created_at"],
                )

            timeline = self._make_request_with_retry(_get_timeline)
            return getattr(timeline, "data", None) if timeline else None

        except tweepy.TooManyRequests:
            print(f"Rate limit for timeline of user {user_id}. Skipping.")
            return None
        except Exception as e:
            print(f"Error fetching timeline for user {user_id}: {e}")
            return None

    def search_recent_tweets(
        self, query: str, max_results: int = 10
    ) -> Optional[List[tweepy.Tweet]]:
        """Search for recent tweets matching a query."""
        try:
            def _search():
                return self.client.search_recent_tweets(
                    query=query,
                    max_results=max_results,
                    tweet_fields=["author_id", "public_metrics", "created_at"],
                )

            tweets = self._make_request_with_retry(_search)
            return getattr(tweets, "data", None) if tweets else None

        except tweepy.TooManyRequests:
            print(f"Rate limit for search query '{query}'. Skipping.")
            return None
        except Exception as e:
            print(f"Error searching tweets with query '{query}': {e}")
            return None
