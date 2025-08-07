# src/clients/llm_client.py
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
import config
from pydantic import SecretStr
import replicate
from typing import Optional, Dict, List, Any
from utils import load_system_prompt, load_human_prompt
from utils.twitter_validation import TwitterValidator


class LLMClient:
    def __init__(self):
        if config.LLM_BASE_URL is not None:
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

        # Initialize the shared Twitter validator
        self.validator = TwitterValidator()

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
                brevity_reminder = "\n\nIMPORTANT: Your previous response was too long. Be EXTREMELY concise. Remember URLs count as 23 characters each in Twitter's system."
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

            # Validate using shared validator
            validation = self.validator.validate_tweet(content)

            if validation['valid']:
                if attempt > 0:
                    print(f"✅ Retry {attempt} successful - tweet passes validation")
                print(f"📊 Tweet stats: {validation['weighted_length']} weighted chars, {validation['url_count']} URLs")
                return content
            else:
                print(f"⚠️  Attempt {attempt + 1} invalid - weighted length: {validation['weighted_length']}, URLs: {validation['url_count']}")

        # If all retries failed, use smart truncate from shared validator
        print("❌ All retry attempts failed, returning intelligently truncated version")
        return self.validator.smart_truncate(content)

    def generate_reply(self, mention_text: str) -> str:
        """Generates a contextual reply to a user's mention."""
        human_prompt = load_human_prompt(
            "mention_reply_prompt.md", MENTION_AUTHOR="User", MENTION_TEXT=mention_text
        )

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self.validator.validate_tweet(content)
        print(f"Generated reply (weighted length: {validation['weighted_length']}): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_post_from_news(self, article_title: str, article_url: str) -> str:
        """
        Generates a tweet reacting to a news article with proper URL handling.
        """
        # Calculate available space for text (URLs count as 23 chars)
        available_chars = TwitterValidator.MAX_TWEET_LENGTH - TwitterValidator.TWITTER_URL_LENGTH - 1

        # Create prompt that accounts for URL length
        human_prompt = f"""Create a tweet about this news: "{article_title}"

IMPORTANT CONSTRAINTS:
- The tweet text must be under {available_chars} characters (the URL will be added automatically)
- Do NOT include the URL in your response
- Focus on the key point and connection to Cecil's legacy
- Use 1-2 relevant emojis
- Be concise and impactful

Write ONLY the tweet text, no URL."""

        # Generate the content
        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        # Remove any URLs that might have been included despite instructions
        urls = self.validator.extract_urls(content)
        for url in urls:
            content = content.replace(url, '').strip()

        # Clean up extra spaces
        content = ' '.join(content.split())

        # Validate that content + URL will fit
        test_with_url = f"{content} {article_url}"
        validation = self.validator.validate_tweet(test_with_url)

        if not validation['valid']:
            # Truncate to fit with URL
            content = self.validator.smart_truncate(content, add_url=article_url)
            # Remove the URL from truncated version since we'll add it back
            if article_url in content:
                content = content.replace(article_url, '').strip()

        # Add the URL
        final_tweet = f"{content} {article_url}"

        # Final validation
        final_validation = self.validator.validate_tweet(final_tweet)
        print(f"Generated news post (weighted length: {final_validation['weighted_length']}, URLs: {final_validation['url_count']}): {final_tweet[:50]}{'...' if len(final_tweet) > 50 else ''}")

        return final_tweet

    def generate_scheduled_post(self, topic: str) -> str:
        """Generates a tweet based on a scheduled topic."""
        human_prompt = load_human_prompt("scheduled_post_prompt.md", topic=topic)

        content = self._generate_with_retry(
            human_prompt, {}, max_retries=2
        )

        validation = self.validator.validate_tweet(content)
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

        # Validate question using shared validator
        question_validation = self.validator.validate_tweet(question)
        if not question_validation['valid']:
            question = self.validator.smart_truncate(question)

        # Validate options using shared validator
        _, validated_options, _ = self.validator.validate_poll_options(options)

        question_validation = self.validator.validate_tweet(question)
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

        validation = self.validator.validate_tweet(content)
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
                tweets.append(tweet_text)

        # Fallback: if no valid tweets found, create a simple single tweet
        if not tweets:
            fallback_tweet = f"Let's talk about {topic}! 🧵 This is an important topic for lion conservation. $CECIL"
            tweets = [fallback_tweet]

        # Validate and prepare thread using shared validator
        validated_tweets = self.validator.prepare_thread(tweets)

        print(f"Generated thread with {len(validated_tweets)} tweets:")
        for i, tweet in enumerate(validated_tweets, 1):
            validation = self.validator.validate_tweet(tweet)
            print(f"  Tweet {i} (weighted length: {validation['weighted_length']}): {tweet[:50]}{'...' if len(tweet) > 50 else ''}")

        return validated_tweets

    def validate_before_posting(self, text: str) -> Dict[str, Any]:
        """
        Public method to validate tweet text before posting.
        Uses shared validator for consistency.

        Args:
            text: Tweet text to validate

        Returns:
            Validation results with additional context
        """
        return self.validator.validate_tweet(text)
