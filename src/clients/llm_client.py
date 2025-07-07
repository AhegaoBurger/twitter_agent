# src/clients/llm_client.py
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
import config
from pydantic import SecretStr
import replicate
from typing import Optional, Dict, List, Any
from utils import load_system_prompt, load_human_prompt


class LLMClient:
    def __init__(self):
        if config.REQUESTY_API_KEY is not None:
            # environ["OPENAI_API_KEY"] = requesty_api_key
            print(
                f"Using OpenAI API key from environment variable: {config.REQUESTY_API_KEY}"
            )

        if config.REQUESTY_BASE_URL is not None:
            # environ["OPENAI_BASE_URL"] = requesty_base_url
            print(
                f"Using OpenAI API base URL from environment variable: {config.REQUESTY_BASE_URL}"
            )

        self.llm = ChatOpenAI(
            model=config.LLM_MODEL,
            temperature=config.LLM_TEMPERATURE,
            base_url=config.REQUESTY_BASE_URL,
            api_key=SecretStr(config.REQUESTY_API_KEY)
            if config.REQUESTY_API_KEY
            else None,
        )

        # Initialize Replicate client for image generation
        if config.REPLICATE_API_TOKEN:
            import os

            os.environ["REPLICATE_API_TOKEN"] = config.REPLICATE_API_TOKEN

        # Load system prompt from markdown file
        self.system_prompt = load_system_prompt()

    def generate_reply(self, mention_text: str) -> str:
        """Generates a contextual reply to a user's mention."""
        human_prompt = load_human_prompt(
            "mention_reply_prompt.md", MENTION_AUTHOR="User", MENTION_TEXT=mention_text
        )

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

        print(f"Generated reply ({len(content)} chars): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_post_from_news(self, article_title: str, article_url: str) -> str:
        """Generates a tweet reacting to a news article."""
        human_prompt = load_human_prompt(
            "news_reaction_prompt.md", title=article_title, url=article_url
        )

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

        print(f"Generated news post ({len(content)} chars): {content[:50]}{'...' if len(content) > 50 else ''}")
        return content

    def generate_scheduled_post(self, topic: str) -> str:
        """Generates a tweet based on a scheduled topic."""
        human_prompt = load_human_prompt("scheduled_post_prompt.md", topic=topic)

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

        print(f"Generated scheduled post ({len(content)} chars): {content[:50]}{'...' if len(content) > 50 else ''}")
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

        print(f"Generated poll question ({len(question)} chars): {question[:50]}{'...' if len(question) > 50 else ''}")
        print(f"Generated poll options: {options}")
        return {"question": question, "options": options}

    def generate_proactive_reply(self, original_tweet: str) -> str:
        """Generates a contextual reply for proactive engagement with a tweet."""
        human_prompt = load_human_prompt(
            "proactive_reply_prompt.md", tweet=original_tweet
        )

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

        print(f"Generated proactive reply ({len(content)} chars): {content[:50]}{'...' if len(content) > 50 else ''}")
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
                if tweet_text and len(tweet_text) <= 280:
                    tweets.append(tweet_text)

        # Fallback: if no valid tweets found, create a simple single tweet
        if not tweets:
            tweets = [
                f"Let's talk about {topic}! 🧵 This is an important topic for lion conservation. $CECIL"
            ]

        print(f"Generated thread with {len(tweets)} tweets:")
        for i, tweet in enumerate(tweets, 1):
            print(f"  Tweet {i} ({len(tweet)} chars): {tweet[:50]}{'...' if len(tweet) > 50 else ''}")
        return tweets
