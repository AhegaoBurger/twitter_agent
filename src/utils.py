# src/utils.py
import hashlib
from datetime import datetime
from typing import Optional
import pytz

def create_hash(text: str) -> str:
    """Creates a SHA-256 hash of a given string to use for deduplication."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def get_current_time(zone: str) -> datetime:
    """Gets the current time in a specific timezone."""
    return datetime.now(pytz.timezone(zone))

def is_time_for_scheduled_post(target_hour: int, timezone_str: str, last_post_time: Optional[datetime]) -> bool:
    """
    Checks if it's the right time to make a scheduled post.
    - Checks if the current hour matches the target hour in the given timezone.
    - Checks if a post of this type has already been made in the last 20 hours.
    """
    # return True # <-- ADD THIS LINE FOR TESTING
    local_time = get_current_time(timezone_str)

    # Avoid posting during night hours (e.g., 10 PM to 6 AM)
    if not (6 <= local_time.hour < 22):
        return False

    if local_time.hour != target_hour:
        return False

    if last_post_time:
        # Check if the last post was less than 20 hours ago
        time_since_last_post = local_time - last_post_time.astimezone(pytz.timezone(timezone_str))
        if time_since_last_post.total_seconds() < 20 * 3600:
            return False

    return True

def is_time_for_weekly_post(target_hour: int, timezone_str: str, last_post_time: Optional[datetime], hours_between_posts: int = 168) -> bool:
    """
    Checks if it's the right time to make a weekly scheduled post.
    - Checks if the current hour matches the target hour in the given timezone.
    - Checks if a post of this type has already been made in the specified number of hours.
    """
    local_time = get_current_time(timezone_str)

    # Avoid posting during night hours (e.g., 10 PM to 6 AM)
    if not (6 <= local_time.hour < 22):
        return False

    if local_time.hour != target_hour:
        return False

    if last_post_time:
        # Check if the last post was less than the specified hours ago
        time_since_last_post = local_time - last_post_time.astimezone(pytz.timezone(timezone_str))
        if time_since_last_post.total_seconds() < hours_between_posts * 3600:
            return False

    return True
