# src/clients/llm_client.py
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
import config
from pydantic import SecretStr
import replicate
from typing import Optional, Dict, List, Any
from utils import load_system_prompt, load_human_prompt
from twitter_text import parse_tweet, extract_urls_with_indices


class LLMClient:
    def __init__(self):
        # if config.LLM_API_KEY is not None:
        #     # environ["OPENAI_API_KEY"] = requesty_api_key
        #     print(
        #         f"Using OpenAI API key from environment variable: {config.LLM_API_KEY}"
        #     )

        if config.LLM_BASE_URL is not None:
            # environ["OPENAI_BASE_URL"] = requesty_base_url
            print(
                f"Using OpenAI API base URL from environment variable: {config.LLM_BASE_URL}"
            )

        self.llm = ChatOpenAI(
            model=config.LLM_MODEL,
            temperature=config.LLM_TEMPERATURE,
            base_url=config.LLM_BASE_URL,
            api_key=SecretStr(config.LLM_API_KEY)
            if config.LLM_API_KEY
            else None,
        )

        # Initialize Replicate client for image generation
        if config.REPLICATE_API_TOKEN:
            import os

            os.environ["REPLICATE_API_TOKEN"] = config.REPLICATE_API_TOKEN

        # Load system prompt from markdown file
        self.system_prompt = load_system_prompt()

    def _validate_tweet(self, text: str) -> Dict[str, Any]:
        """
        Validates tweet text using Twitter's official text processing rules.

        Args:
            text: The tweet text to validate

        Returns:
            Dictionary with validation results:
            {
                'valid': bool,
                'weighted_length': int,
                'display_range_start': int,
                'display_range_end': int,
                'valid_range_start': int,
                'valid_range_end': int,
                'is_valid': bool,
                'permillage': int
            }
        """
        try:
            parsed = parse_tweet(text)
            return {
                'valid': parsed.valid,
                'weighted_length': parsed.weightedLength,
                'display_range_start': parsed.displayRangeStart,
                'display_range_end': parsed.displayRangeEnd,
                'valid_range_start': parsed.validRangeStart,
                'valid_range_end': parsed.validRangeEnd,
                'is_valid': parsed.valid,
                'permillage': parsed.permillage
            }
        except Exception as e:
            print(f"Error parsing tweet: {e}")
            # Fallback validation - assume invalid if parsing fails
            return {
                'valid': False,
                'weighted_length': len(text),
                'display_range_start': 0,
                'display_range_end': len(text),
                'valid_range_start': 0,
                'valid_range_end': len(text),
                'is_valid': False,
                'permillage': 0
            }

    def _get_url_count(self, text: str) -> int:
        """
        Get the count of URLs in the text (useful for debugging).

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
            return 0

    def _generate_with_retry(self, human_prompt: str, context: Dict, max_retries: int = 2) -> str:
        """
        Generates content with retry mechanism for length validation using proper Twitter rules.

        Args:
            human_prompt: The human prompt text
            context: Context variables for the prompt
            max_retries: Maximum number of retry attempts

        Returns:
            Generated text that passes Twitter's validation
        """
        content = ""  # Initialize content to avoid unbound variable error

        for attempt in range(max_retries + 1):
            # Modify prompt for retries to emphasize brevity
            if attempt > 0:
                brevity_reminder = "\n\nIMPORTANT: Your previous response was too long for Twitter. This attempt must pass Twitter's character limit rules. Be extremely concise while maintaining impact. Remember that URLs count as 23 characters each."
                modified_prompt = human_prompt + brevity_reminder
            else:
                modified_prompt = human_prompt

            # Create the prompt with context
            full_prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_prompt),
                ("human", modified_prompt),
            ])

            chain = full_prompt | self.llm
            response = chain.invoke(context)

            # Handle different response types
            if hasattr(response, "content"):
                content = response.content
                content = content if isinstance(content, str) else str(content)
            else:
                content = str(response)

            # Clean up content
            content = content.strip()

            # Validate using Twitter's official rules
            validation = self._validate_tweet(content)

            if validation['valid']:
                if attempt > 0:
                    print(f"✅ Retry {attempt} successful - tweet passes Twitter validation")
                print(f"📊 Tweet stats: {validation['weighted_length']} weighted chars, valid range: {validation['valid_range_start']}-{validation['valid_range_end']}")
                return content
            else:
                url_count = self._get_url_count(content)
                print(f"⚠️  Attempt {attempt + 1} invalid - weighted length: {validation['weighted_length']}, URLs: {url_count}")

        # If all retries failed, return truncated version
        print("❌ All retry attempts failed, returning intelligently truncated version")
        return self._smart_truncate(content)

    def _smart_truncate(self, text: str) -> str:
        """
        Intelligently truncates text to pass Twitter validation while preserving important elements.

        Args:
            text: The original text

        Returns:
            Truncated text that passes Twitter validation
        """
        # Get current validation state
        validation = self._validate_tweet(text)

        if validation['valid']:
            return text

        # Important tokens to try to preserve
        important_tokens = ['$CECIL', '@CecilDAO']
        preserved_tokens = []

        for token in important_tokens:
            if token.lower() in text.lower():
                preserved_tokens.append(token)

        # Start with the valid range if available
        if validation['valid_range_end'] > 0:
            base_text = text[:validation['valid_range_end']]
        else:
            # Fallback: try different truncation lengths
            base_text = text[:200]  # Start with a reasonable length

        # Iteratively truncate until we find a valid length
        for length in range(len(base_text), 50, -10):  # Reduce by 10 chars each time
            test_text = text[:length]

            # Try to find a good breaking point
            breaking_points = ['. ', '! ', '? ', ': ', '; ', ', ', ' ']
            best_break = 0

            for break_char in breaking_points:
                last_break = test_text.rfind(break_char)
                if last_break > best_break and last_break > length * 0.6:
                    best_break = last_break + len(break_char)
                    break

            if best_break > 0:
                truncated_text = test_text[:best_break].rstrip()
            else:
                truncated_text = test_text.rstrip()

            # Add ellipsis if we had to cut
            if len(truncated_text) < len(text) - 10:
                truncated_text += "..."

            # Add back important tokens if there's space
            temp_text = truncated_text
            for token in preserved_tokens:
                test_with_token = temp_text + " " + token
                if self._validate_tweet(test_with_token)['valid']:
                    temp_text = test_with_token

            # Final validation
            if self._validate_tweet(temp_text)['valid']:
                print(f"📝 Successfully truncated to {self._validate_tweet(temp_text)['weighted_length']} weighted chars")
                return temp_text

        # Last resort: very basic truncation
        basic_truncated = text[:100] + "... $CECIL"
        if self._validate_tweet(basic_truncated)['valid']:
            return basic_truncated
        else:
            return text[:100] + "..."

    def generate_reply(self, mention_text: str) -> str:
        """Generates a contextual reply to a user's mention."""
        human_prompt = load_human_prompt(
            "mention_reply_prompt.md", MENTION_AUTHOR="User", MENTION_TEXT=mention_text
        )

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self._validate_tweet(content)
        print(f"Generated reply (weighted length: {validation['weighted_length']}): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_post_from_news(self, article_title: str, article_url: str) -> str:
        """Generates a tweet reacting to a news article."""
        human_prompt = load_human_prompt(
            "news_reaction_prompt.md", title=article_title, url=article_url
        )

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self._validate_tweet(content)
        url_count = self._get_url_count(content)
        print(f"Generated news post (weighted length: {validation['weighted_length']}, URLs: {url_count}): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_scheduled_post(self, topic: str) -> str:
        """Generates a tweet based on a scheduled topic."""
        human_prompt = load_human_prompt("scheduled_post_prompt.md", topic=topic)

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self._validate_tweet(content)
        print(f"Generated scheduled post (weighted length: {validation['weighted_length']}): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_poll_content(self, topic: str) -> Dict[str, Any]:
        """Generates a poll question and options for a given topic."""
        human_prompt = load_human_prompt("poll_content_prompt.md", topic=topic)

        prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", self.system_prompt),
                ("human", human_prompt),
            ]
        )
        chain = prompt_template | self.llm
        response = chain.invoke({})

        # Handle different response types
        if hasattr(response, "content"):
            content = response.content
            content = content if isinstance(content, str) else str(content)
        else:
            content = str(response)

        # Parse the response to extract question and options
        lines = content.strip().split("\n")
        question = ""
        options = []

        for line in lines:
            line = line.strip()
            if line.startswith("QUESTION:"):
                question = line.replace("QUESTION:", "").strip()
            elif line.startswith("OPTION") and ":" in line:
                option_text = line.split(":", 1)[1].strip()
                if option_text and len(options) < 4:
                    options.append(option_text)

        # Fallback: if no valid question/options found, create a simple default
        if not question or len(options) < 2:
            question = f"What's your view on {topic}? #CecilDAO $CECIL"
            options = ["Strongly agree", "Agree", "Disagree", "Need more info"]

        # Validate question length
        question_validation = self._validate_tweet(question)
        if not question_validation['valid']:
            question = self._smart_truncate(question)

        # Validate each option (polls have shorter limits for options)
        validated_options = []
        for option in options:
            if len(option) <= 25:  # Twitter poll option limit
                validated_options.append(option)
            else:
                validated_options.append(option[:22] + "...")

        question_validation = self._validate_tweet(question)
        print(f"Generated poll question (weighted length: {question_validation['weighted_length']}): {question[:50]}{'...' if len(question) > 50 else ''}")
        print(f"Generated poll options: {validated_options}")
        return {"question": question, "options": validated_options}

    def generate_proactive_reply(self, original_tweet: str) -> str:
        """Generates a contextual reply for proactive engagement with a tweet."""
        human_prompt = load_human_prompt(
            "proactive_reply_prompt.md", tweet=original_tweet
        )

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self._validate_tweet(content)
        print(f"Generated proactive reply (weighted length: {validation['weighted_length']}): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_image_prompt(self, tweet_text: str) -> str:
        """Generates a DALL-E style prompt for image generation based on tweet content."""
        human_prompt = load_human_prompt(
            "image_prompt_generation.md", tweet_text=tweet_text
        )

        prompt_template = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are an expert at creating image generation prompts. Create concise, descriptive prompts that would generate beautiful, relevant images.",
                ),
                ("human", human_prompt),
            ]
        )
        chain = prompt_template | self.llm
        response = chain.invoke({})

        # Handle different response types
        if hasattr(response, "content"):
            content = response.content
            prompt = content if isinstance(content, str) else str(content)
        else:
            prompt = str(response)

        # Clean up the prompt - remove quotes and extra whitespace
        prompt = prompt.strip().strip('"').strip("'")

        # Fallback prompt if generation fails
        if not prompt or len(prompt) < 10:
            prompt = "A majestic lion in African savanna at golden hour, photorealistic"

        return prompt

    def generate_image(self, prompt: str) -> Optional[str]:
        """Generates an image using Replicate's Flux-dev model and returns the image URL."""
        if not config.IMAGE_GENERATION_ENABLED:
            print("Image generation is disabled in config")
            return None

        try:
            print(f"Generating image with prompt: {prompt}")

            # Run the Flux-dev model on Replicate
            output = replicate.run(
                config.IMAGE_MODEL,
                input={
                    "prompt": prompt,
                    "aspect_ratio": "1:1",  # Square images work well for Twitter
                    "output_format": "jpg",
                    "output_quality": 80,
                    "num_inference_steps": 25,  # Good balance of quality and speed
                },
            )

            # The output can be a list or iterator, convert to list to handle both
            if output:
                output_list = list(output) if hasattr(output, "__iter__") else [output]
                if len(output_list) > 0:
                    image_url = str(output_list[0])
                    print(f"Generated image URL: {image_url}")
                    return image_url
                else:
                    print("Empty output from Replicate")
                    return None
            else:
                print("No image URL returned from Replicate")
                return None

        except Exception as e:
            print(f"Error generating image: {e}")
            return None

    def generate_thread(self, topic: str) -> List[str]:
        """Generates a threaded series of tweets about a complex topic."""
        human_prompt = load_human_prompt("thread_post_prompt.md", INPUT_SIGNAL=topic)

        prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", self.system_prompt),
                ("human", human_prompt),
            ]
        )
        chain = prompt_template | self.llm
        response = chain.invoke({})

        # Handle different response types
        if hasattr(response, "content"):
            content = response.content
            content = content if isinstance(content, str) else str(content)
        else:
            content = str(response)

        # Parse the response to extract individual tweets
        lines = content.strip().split("\n")
        tweets = []

        for line in lines:
            line = line.strip()
            # Look for numbered lines (1., 2., etc.)
            if line and len(line) > 3 and line[0].isdigit() and line[1] == ".":
                # Extract the tweet text after the number
                tweet_text = line[3:].strip()  # Remove "1. " or "2. " etc.

                # Validate each tweet in the thread
                validation = self._validate_tweet(tweet_text)
                if validation['valid']:
                    tweets.append(tweet_text)
                else:
                    # Truncate invalid tweets
                    truncated_tweet = self._smart_truncate(tweet_text)
                    tweets.append(truncated_tweet)

        # Fallback: if no valid tweets found, create a simple single tweet
        if not tweets:
            fallback_tweet = f"Let's talk about {topic}! 🧵 This is an important topic for lion conservation. $CECIL"
            validation = self._validate_tweet(fallback_tweet)
            if validation['valid']:
                tweets = [fallback_tweet]
            else:
                tweets = [self._smart_truncate(fallback_tweet)]

        print(f"Generated thread with {len(tweets)} tweets:")
        for i, tweet in enumerate(tweets, 1):
            validation = self._validate_tweet(tweet)
            print(f"  Tweet {i} (weighted length: {validation['weighted_length']}): {tweet[:50]}{'...' if len(tweet) > 50 else ''}")

        return tweets

    def validate_before_posting(self, text: str) -> Dict[str, Any]:
        """
        Public method to validate tweet text before posting.

        Args:
            text: Tweet text to validate

        Returns:
            Validation results with additional context
        """
        validation = self._validate_tweet(text)

        return {
            **validation,
            'url_count': self._get_url_count(text),
            'character_count': len(text),
            'ready_to_post': validation['valid']
        }
