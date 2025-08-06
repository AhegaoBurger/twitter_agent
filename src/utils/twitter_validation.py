# src/utils/twitter_validation.py
"""
Unified Twitter validation utilities for consistent tweet length checking and truncation.
Uses twitter-text-python for accurate Twitter-compliant validation.
"""

from typing import Dict, Any, List, Optional, Tuple
from twitter_text import parse_tweet, extract_urls_with_indices
import re


class TwitterValidator:
    """Handles all Twitter-specific text validation and manipulation."""

    # Twitter constants
    MAX_TWEET_LENGTH = 280
    TWITTER_URL_LENGTH = 23  # Twitter's t.co shortened URL length
    MAX_POLL_OPTION_LENGTH = 25

    # Important tokens to preserve when truncating
    DEFAULT_PRESERVE_TOKENS = ['$CECIL', '#CecilDAO', '@CecilDAO']

    @staticmethod
    def validate_tweet(text: str) -> Dict[str, Any]:
        """
        Validates tweet text using Twitter's official text processing rules.

        Args:
            text: The tweet text to validate

        Returns:
            Dictionary with validation results including:
            - valid: Whether the tweet passes Twitter's validation
            - weighted_length: Twitter's calculated length (URLs count as 23)
            - url_count: Number of URLs in the tweet
            - character_count: Actual character count
            - display_range: Valid display range
            - ready_to_post: Whether tweet can be posted as-is
        """
        try:
            parsed = parse_tweet(text)
            url_count = TwitterValidator.get_url_count(text)

            return {
                'valid': parsed.valid,
                'weighted_length': parsed.weightedLength,
                'display_range_start': parsed.displayRangeStart,
                'display_range_end': parsed.displayRangeEnd,
                'valid_range_start': parsed.validRangeStart,
                'valid_range_end': parsed.validRangeEnd,
                'url_count': url_count,
                'character_count': len(text),
                'ready_to_post': parsed.valid,
                'permillage': parsed.permillage
            }
        except Exception as e:
            print(f"Error parsing tweet: {e}")
            # Fallback validation
            return {
                'valid': False,
                'weighted_length': len(text),
                'display_range_start': 0,
                'display_range_end': len(text),
                'valid_range_start': 0,
                'valid_range_end': len(text),
                'url_count': 0,
                'character_count': len(text),
                'ready_to_post': False,
                'permillage': 0
            }

    @staticmethod
    def get_url_count(text: str) -> int:
        """
        Count URLs in the text.

        Args:
            text: The tweet text to analyze

        Returns:
            Number of URLs found
        """
        try:
            urls = extract_urls_with_indices(text)
            return len(urls)
        except Exception as e:
            print(f"Error extracting URLs: {e}")
            # Fallback regex
            url_pattern = r'https?://[^\s]+'
            urls = re.findall(url_pattern, text)
            return len(urls)

    @staticmethod
    def extract_urls(text: str) -> List[str]:
        """
        Extract all URLs from the text.

        Args:
            text: The tweet text to analyze

        Returns:
            List of URLs found
        """
        try:
            url_data = extract_urls_with_indices(text)
            return [item['url'] for item in url_data]
        except Exception:
            # Fallback regex
            url_pattern = r'https?://[^\s]+'
            return re.findall(url_pattern, text)

    @staticmethod
    def smart_truncate(
        text: str,
        preserve_tokens: Optional[List[str]] = None,
        add_url: Optional[str] = None
    ) -> str:
        """
        Intelligently truncates text to fit Twitter's limits while preserving important elements.

        Args:
            text: The original text to truncate
            preserve_tokens: List of tokens to try to preserve (e.g., hashtags, mentions)
            add_url: URL to add at the end (will be accounted for in length calculation)

        Returns:
            Truncated text that passes Twitter validation
        """
        if preserve_tokens is None:
            preserve_tokens = TwitterValidator.DEFAULT_PRESERVE_TOKENS

        # Check if already valid
        validation = TwitterValidator.validate_tweet(text)
        if validation['valid'] and not add_url:
            return text

        # Calculate available space
        max_length = TwitterValidator.MAX_TWEET_LENGTH
        if add_url:
            max_length -= (TwitterValidator.TWITTER_URL_LENGTH + 1)  # +1 for space

        # Extract existing URLs to handle them properly
        existing_urls = TwitterValidator.extract_urls(text)
        text_without_urls = text
        for url in existing_urls:
            text_without_urls = text_without_urls.replace(url, '')
        text_without_urls = ' '.join(text_without_urls.split())  # Clean up extra spaces

        # Account for existing URLs in length calculation
        url_space_needed = len(existing_urls) * (TwitterValidator.TWITTER_URL_LENGTH + 1)
        available_for_text = max_length - url_space_needed

        # Find tokens to preserve that are actually in the text
        found_tokens = []
        for token in preserve_tokens:
            if token.lower() in text.lower():
                found_tokens.append(token)

        # Calculate space for preserved tokens
        token_space = sum(len(token) + 1 for token in found_tokens) if found_tokens else 0
        available_for_base_text = available_for_text - token_space - 3  # -3 for "..."

        if available_for_base_text <= 0:
            # Can't fit everything, just do basic truncation
            simple_truncate = max_length - 3
            if add_url:
                simple_truncate -= (TwitterValidator.TWITTER_URL_LENGTH + 1)
            return text[:simple_truncate] + "..."

        # Try to find natural breaking points
        truncate_at = min(len(text_without_urls), available_for_base_text)
        base_text = text_without_urls[:truncate_at]

        # Look for good breaking points
        breaking_points = [
            ('. ', 1.0),   # Best: end of sentence
            ('! ', 0.9),
            ('? ', 0.9),
            (': ', 0.7),
            ('; ', 0.7),
            (', ', 0.5),
            (' - ', 0.5),
            (' ', 0.3)     # Last resort: any space
        ]

        best_break = 0
        best_score = 0

        for break_char, quality in breaking_points:
            last_break = base_text.rfind(break_char)
            if last_break > 0:
                # Score based on position and quality
                position_score = last_break / len(base_text)
                if position_score > 0.6:  # Don't truncate too much
                    score = position_score * quality
                    if score > best_score:
                        best_score = score
                        best_break = last_break + len(break_char)

        if best_break > 0:
            truncated = base_text[:best_break].rstrip()
        else:
            truncated = base_text.rstrip()

        # Add ellipsis if we truncated significantly
        if len(text_without_urls) - len(truncated) > 10:
            truncated += "..."

        # Add back preserved tokens if there's space
        for token in found_tokens:
            test_with_token = f"{truncated} {token}"
            # Add back URLs for validation
            for url in existing_urls:
                test_with_token += f" {url}"
            if add_url:
                test_with_token += f" {add_url}"

            if TwitterValidator.validate_tweet(test_with_token)['valid']:
                truncated = f"{truncated} {token}"

        # Rebuild final tweet
        final_tweet = truncated
        for url in existing_urls:
            final_tweet += f" {url}"
        if add_url:
            final_tweet += f" {add_url}"

        # Final validation
        if not TwitterValidator.validate_tweet(final_tweet)['valid']:
            # Emergency truncation
            emergency_length = TwitterValidator.MAX_TWEET_LENGTH - 10
            if add_url:
                emergency_length -= TwitterValidator.TWITTER_URL_LENGTH
            return text[:emergency_length] + "..." + (f" {add_url}" if add_url else "")

        return final_tweet

    @staticmethod
    def validate_poll_options(options: List[str]) -> Tuple[bool, List[str], List[str]]:
        """
        Validates poll options for Twitter polls.

        Args:
            options: List of poll option texts

        Returns:
            Tuple of (all_valid, validated_options, errors)
        """
        errors = []
        validated_options = []

        # Check number of options
        if len(options) < 2:
            errors.append("Poll must have at least 2 options")
        elif len(options) > 4:
            errors.append("Poll can have maximum 4 options")
            options = options[:4]  # Truncate to 4

        # Validate each option length
        for i, option in enumerate(options):
            if len(option) > TwitterValidator.MAX_POLL_OPTION_LENGTH:
                errors.append(f"Option {i+1} too long ({len(option)} chars): {option}")
                # Truncate the option
                validated_options.append(option[:TwitterValidator.MAX_POLL_OPTION_LENGTH-3] + "...")
            else:
                validated_options.append(option)

        all_valid = len(errors) == 0
        return all_valid, validated_options, errors

    @staticmethod
    def prepare_thread(tweets: List[str]) -> List[str]:
        """
        Prepares a thread of tweets, ensuring each one is valid.

        Args:
            tweets: List of tweet texts for the thread

        Returns:
            List of validated/truncated tweets ready for posting
        """
        validated_tweets = []

        for i, tweet in enumerate(tweets):
            validation = TwitterValidator.validate_tweet(tweet)

            if validation['valid']:
                validated_tweets.append(tweet)
            else:
                # Add thread numbering if not present
                if i > 0 and not tweet.startswith(f"{i+1}/"):
                    tweet = f"{i+1}/{len(tweets)} {tweet}"

                # Truncate if needed
                truncated = TwitterValidator.smart_truncate(tweet)
                validated_tweets.append(truncated)

                print(f"Thread tweet {i+1} truncated from {len(tweet)} to {len(truncated)} chars")

        return validated_tweets

    @staticmethod
    def split_long_text(text: str, max_tweets: int = 5) -> List[str]:
        """
        Splits long text into multiple tweets for a thread.

        Args:
            text: Long text to split
            max_tweets: Maximum number of tweets to create

        Returns:
            List of tweet-sized chunks
        """
        # Clean and prepare text
        text = ' '.join(text.split())  # Normalize whitespace

        # If text fits in one tweet, return as-is
        if TwitterValidator.validate_tweet(text)['valid']:
            return [text]

        tweets = []
        remaining = text
        tweet_num = 1

        while remaining and tweet_num <= max_tweets:
            # Reserve space for thread numbering
            thread_prefix = f"{tweet_num}/{max_tweets} " if max_tweets > 1 else ""
            available_length = TwitterValidator.MAX_TWEET_LENGTH - len(thread_prefix) - 3  # -3 for "..."

            # Find a good breaking point
            if len(remaining) <= available_length:
                # Last tweet
                tweets.append(thread_prefix + remaining)
                break

            # Look for sentence end
            chunk = remaining[:available_length]
            best_break = 0

            for punct in ['. ', '! ', '? ', '; ']:
                last_punct = chunk.rfind(punct)
                if last_punct > available_length * 0.6:
                    best_break = last_punct + 1
                    break

            if best_break == 0:
                # No sentence end found, break at word
                last_space = chunk.rfind(' ')
                if last_space > available_length * 0.8:
                    best_break = last_space
                else:
                    best_break = available_length

            tweet_text = remaining[:best_break].rstrip()
            if tweet_num < max_tweets:
                tweet_text += "..."

            tweets.append(thread_prefix + tweet_text)
            remaining = remaining[best_break:].lstrip()
            tweet_num += 1

        return tweets


# Convenience functions for backward compatibility
def validate_tweet(text: str) -> Dict[str, Any]:
    """Convenience function for tweet validation."""
    return TwitterValidator.validate_tweet(text)


def smart_truncate(text: str, preserve_tokens: Optional[List[str]] = None, add_url: Optional[str] = None) -> str:
    """Convenience function for smart truncation."""
    return TwitterValidator.smart_truncate(text, preserve_tokens, add_url)


def validate_poll_options(options: List[str]) -> Tuple[bool, List[str], List[str]]:
    """Convenience function for poll option validation."""
    return TwitterValidator.validate_poll_options(options)
