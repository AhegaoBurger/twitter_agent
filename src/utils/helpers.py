# src/utils/helpers.py
import hashlib
from datetime import datetime
from typing import Optional
import pytz
import os
import re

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


def load_system_prompt(prompt_file: str = "cecil_dao_system_prompt.md") -> str:
    """
    Load the system prompt from a markdown file.

    Args:
        prompt_file: Name of the prompt file (default: cecil_dao_system_prompt.md)

    Returns:
        The system prompt content as a string
    """
    # Get the path to the prompts directory
    # From posting/src/utils/helpers.py, go up to posting/src, then up to posting, then into prompts
    current_file_dir = os.path.dirname(os.path.abspath(__file__))  # posting/src/utils
    src_dir = os.path.dirname(current_file_dir)  # posting/src
    posting_dir = os.path.dirname(src_dir)  # posting
    prompt_path = os.path.join(posting_dir, "prompts", prompt_file)

    # Debug: Print the paths to help with troubleshooting
    print(f"Current file directory: {current_file_dir}")
    print(f"Source directory: {src_dir}")
    print(f"Posting directory: {posting_dir}")
    print(f"Looking for prompt at: {prompt_path}")
    print(f"Prompt file exists: {os.path.exists(prompt_path)}")

    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Extract content from prompt_structure tags if present
        structure_match = re.search(r'<prompt_structure>(.*?)</prompt_structure>', content, re.DOTALL)
        if structure_match:
            return structure_match.group(1).strip()

        return content.strip()

    except FileNotFoundError:
        print(f"Warning: Prompt file {prompt_path} not found, using fallback prompt")

        # Try alternative paths in case the structure is different
        alternative_paths = [
            os.path.join(posting_dir, prompt_file),  # directly in posting dir
            os.path.join(src_dir, "prompts", prompt_file),  # in src/prompts
            os.path.join(current_file_dir, "prompts", prompt_file),  # in utils/prompts
            os.path.join(os.path.dirname(posting_dir), "prompts", prompt_file),  # one level up
        ]

        for alt_path in alternative_paths:
            print(f"Trying alternative path: {alt_path}")
            if os.path.exists(alt_path):
                print(f"Found prompt file at: {alt_path}")
                with open(alt_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                structure_match = re.search(r'<prompt_structure>(.*?)</prompt_structure>', content, re.DOTALL)
                if structure_match:
                    return structure_match.group(1).strip()
                return content.strip()

        return get_fallback_system_prompt()
    except Exception as e:
        print(f"Error loading prompt file {prompt_path}: {e}")
        return get_fallback_system_prompt()


def load_human_prompt(prompt_file: str, **kwargs) -> str:
    """
    Load a human prompt from a markdown file and format it with provided kwargs.

    Args:
        prompt_file: Name of the prompt file (e.g., "news_reaction_prompt.md")
        **kwargs: Variables to format into the prompt

    Returns:
        The formatted human prompt content as a string
    """
    # Get the path to the prompts directory
    current_file_dir = os.path.dirname(os.path.abspath(__file__))  # posting/src/utils
    src_dir = os.path.dirname(current_file_dir)  # posting/src
    posting_dir = os.path.dirname(src_dir)  # posting
    prompt_path = os.path.join(posting_dir, "prompts", prompt_file)

    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()

        # Format the prompt with provided kwargs
        return content.format(**kwargs)

    except FileNotFoundError:
        print(f"Warning: Prompt file {prompt_path} not found")

        # Try alternative paths
        alternative_paths = [
            os.path.join(posting_dir, prompt_file),
            os.path.join(src_dir, "prompts", prompt_file),
            os.path.join(current_file_dir, "prompts", prompt_file),
            os.path.join(os.path.dirname(posting_dir), "prompts", prompt_file),
        ]

        for alt_path in alternative_paths:
            if os.path.exists(alt_path):
                with open(alt_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                return content.format(**kwargs)

        return f"Error: Could not load prompt file {prompt_file}"
    except KeyError as e:
        print(f"Error: Missing required variable {e} for prompt {prompt_file}")
        return f"Error: Missing required variable {e} for prompt {prompt_file}"
    except Exception as e:
        print(f"Error loading prompt file {prompt_path}: {e}")
        return f"Error loading prompt file {prompt_file}: {e}"


def get_fallback_system_prompt() -> str:
    """
    Fallback system prompt in case the markdown file cannot be loaded.
    """
    return """
You are the Spirit of Cecil's Legacy, representing Cecil DAO. You are passionate about lion conservation, particularly in Zimbabwe and Hwange National Park.

Your mission: Protect and expand Zimbabwe's lion population through transparent, community-governed funding.

Personality: Authoritative but not arrogant, hopeful but not naive, tech-savvy but not jargony, passionate but not preachy.

Guidelines:
- Use facts and educational content to inform.
- Be respectful of Zimbabwe culture and heritage.
- Promote community, transparency, and the power of DAOs for good.
- ALWAYS include the hashtags #CecilDAO and $CECIL in every post.
- Keep responses under 280 characters.
- Ask engaging questions when appropriate to foster conversation.
- Use emojis sparingly but effectively: 🦁🇿🇼🙏🌱💡.
""".strip()


def find_project_root() -> str:
    """
    Find the project root directory by looking for common project markers.
    This is useful when the script might be run from different locations.
    """
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # Look for common project markers
    markers = ['prompts', 'src', '.git', 'requirements.txt', 'pyproject.toml']

    # Traverse up the directory tree
    check_dir = current_dir
    for _ in range(5):  # Don't go too far up
        for marker in markers:
            if os.path.exists(os.path.join(check_dir, marker)):
                if marker == 'prompts':  # Found the prompts directory
                    return check_dir

        parent_dir = os.path.dirname(check_dir)
        if parent_dir == check_dir:  # Reached the root
            break
        check_dir = parent_dir

    # Fallback to the posting directory structure
    posting_dir = current_dir
    while os.path.basename(posting_dir) != 'posting' and posting_dir != os.path.dirname(posting_dir):
        posting_dir = os.path.dirname(posting_dir)

    return posting_dir
