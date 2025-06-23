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
