# src/clients/llm_client.py
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
import config
from pydantic import SecretStr

class LLMClient:
    def __init__(self):
        if config.REQUESTY_API_KEY is not None:
            # environ["OPENAI_API_KEY"] = requesty_api_key
            print(f"Using OpenAI API key from environment variable: {config.REQUESTY_API_KEY}")


        if config.REQUESTY_BASE_URL is not None:
            # environ["OPENAI_BASE_URL"] = requesty_base_url
            print(f"Using OpenAI API base URL from environment variable: {config.REQUESTY_BASE_URL}")


        self.llm = ChatOpenAI(
            model="google/gemini-2.5-flash-preview-05-20",
            base_url=config.REQUESTY_BASE_URL,
            api_key=SecretStr(config.REQUESTY_API_KEY) if config.REQUESTY_API_KEY else None,
        )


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
