# src/clients/llm_client.py
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
import config
from pydantic import SecretStr
import replicate
from typing import Optional

class LLMClient:
    def __init__(self):
        if config.REQUESTY_API_KEY is not None:
            # environ["OPENAI_API_KEY"] = requesty_api_key
            print(f"Using OpenAI API key from environment variable: {config.REQUESTY_API_KEY}")


        if config.REQUESTY_BASE_URL is not None:
            # environ["OPENAI_BASE_URL"] = requesty_base_url
            print(f"Using OpenAI API base URL from environment variable: {config.REQUESTY_BASE_URL}")


        self.llm = ChatOpenAI(
            model=config.LLM_MODEL,
            temperature=config.LLM_TEMPERATURE,
            base_url=config.REQUESTY_BASE_URL,
            api_key=SecretStr(config.REQUESTY_API_KEY) if config.REQUESTY_API_KEY else None,
        )

        # Initialize Replicate client for image generation
        if config.REPLICATE_API_TOKEN:
            import os
            os.environ["REPLICATE_API_TOKEN"] = config.REPLICATE_API_TOKEN


    def generate_reply(self, mention_text: str) -> str:
        """Generates a contextual reply to a user's mention."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", config.SYSTEM_PROMPT),
            ("human", "A user mentioned me. Here is their tweet: '{mention}'. Please craft a suitable, on-brand reply."),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"mention": mention_text})

        # Handle different response types
        if hasattr(response, 'content'):
            content = response.content
            return content if isinstance(content, str) else str(content)
        return str(response)

    def generate_post_from_news(self, article_title: str, article_url: str) -> str:
        """Generates a tweet reacting to a news article."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", config.SYSTEM_PROMPT),
            ("human", "A new relevant article has been published titled '{title}'. Create an engaging tweet that shares this news and encourages discussion. Link to the article: {url}"),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"title": article_title, "url": article_url})

        # Handle different response types
        if hasattr(response, 'content'):
            content = response.content
            return content if isinstance(content, str) else str(content)
        return str(response)

    def generate_scheduled_post(self, topic: str) -> str:
        """Generates a tweet based on a scheduled topic."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", config.SYSTEM_PROMPT),
            ("human", "It's time for one of our scheduled posts. Please create a tweet on the following topic: '{topic}'. Make it insightful and engaging."),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"topic": topic})

        # Handle different response types
        if hasattr(response, 'content'):
            content = response.content
            return content if isinstance(content, str) else str(content)
        return str(response)

    def generate_poll_content(self, topic: str) -> dict:
        """Generates a poll question and options for a given topic."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", config.SYSTEM_PROMPT),
            ("human", "Create a Twitter poll about lion conservation. Topic: {topic}\n\nRequirements:\n- Generate a poll question (must be under 200 characters to leave room for poll options)\n- Provide exactly 2-4 poll options\n- Each option must be under 25 characters\n- Make it engaging and relevant to lion conservation\n- The question should encourage community participation\n\nFormat your response as:\nQUESTION: [your question here]\nOPTION1: [option 1]\nOPTION2: [option 2]\nOPTION3: [option 3 if needed]\nOPTION4: [option 4 if needed]"),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"topic": topic})

        # Handle different response types
        if hasattr(response, 'content'):
            content = response.content
            content = content if isinstance(content, str) else str(content)
        else:
            content = str(response)

        # Parse the response to extract question and options
        lines = content.strip().split('\n')
        question = ""
        options = []

        for line in lines:
            line = line.strip()
            if line.startswith('QUESTION:'):
                question = line.replace('QUESTION:', '').strip()
            elif line.startswith('OPTION') and ':' in line:
                option_text = line.split(':', 1)[1].strip()
                if option_text and len(options) < 4:
                    options.append(option_text)

        # Fallback: if no valid question/options found, create a simple default
        if not question or len(options) < 2:
            question = f"What's your view on {topic}? #CecilDAO $CECIL"
            options = ["Strongly agree", "Agree", "Disagree", "Need more info"]

        return {
            'question': question,
            'options': options
        }

    def generate_proactive_reply(self, original_tweet: str) -> str:
        """Generates a contextual reply for proactive engagement with a tweet."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", config.SYSTEM_PROMPT),
            ("human", "You found an interesting tweet from a conservation organization or via hashtag search. Create a thoughtful, engaging reply that adds value to the conversation. The reply should be supportive, informative, and encourage further discussion. Here's the tweet: '{tweet}'. Your reply should feel natural and conversational, not promotional."),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"tweet": original_tweet})

        # Handle different response types
        if hasattr(response, 'content'):
            content = response.content
            return content if isinstance(content, str) else str(content)
        return str(response)

    def generate_image_prompt(self, tweet_text: str) -> str:
        """Generates a DALL-E style prompt for image generation based on tweet content."""
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", "You are an expert at creating image generation prompts. Create concise, descriptive prompts that would generate beautiful, relevant images."),
            ("human", """Based on this tweet about lion conservation, create a detailed image generation prompt (under 200 characters) that would create a stunning, relevant image:

Tweet: "{tweet_text}"

Requirements:
- Focus on lions, wildlife, or African landscapes
- Use descriptive visual terms
- Mention photorealistic style if appropriate
- Include relevant settings like Hwange National Park, African savanna, etc.
- Keep it under 200 characters
- Make it visually compelling

Return only the prompt, nothing else."""),
        ])
        chain = prompt_template | self.llm
        response = chain.invoke({"tweet_text": tweet_text})

        # Handle different response types
        if hasattr(response, 'content'):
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
                }
            )

            # The output can be a list or iterator, convert to list to handle both
            if output:
                output_list = list(output) if hasattr(output, '__iter__') else [output]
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
