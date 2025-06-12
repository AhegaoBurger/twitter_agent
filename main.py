from langchain_openai import ChatOpenAI
from browser_use import Agent, Browser, BrowserConfig, BrowserContextConfig
from browser_use.browser import BrowserProfile, BrowserSession
from pydantic import SecretStr
from os import getenv, environ
import asyncio
# import os

# --- Helper function to load the prompt ---
def load_prompt_from_file(filepath: str) -> str:
    """Reads the entire content of a file and returns it as a string."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: Prompt file not found at {filepath}")
        return "" # Return empty string or raise an exception

# Set the OpenAI API key and base URL environment variables
requesty_api_key = getenv("REQUESTY_API_KEY")
requesty_base_url = getenv("REQUESTY_BASE_URL")

if requesty_api_key is not None:
    environ["OPENAI_API_KEY"] = requesty_api_key
    print(f"Using OpenAI API key from environment variable: {requesty_api_key}")


if requesty_base_url is not None:
    environ["OPENAI_BASE_URL"] = requesty_base_url
    print(f"Using OpenAI API base URL from environment variable: {requesty_base_url}")

# config = BrowserContextConfig(
#     cookies_file="/app/path/to/cookies.json",
#     wait_for_network_idle_page_load_time=3.0,
#     window_width=1280,
#     window_height=1100,
#     locale='en-US',
#     user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/85.0.4183.102 Safari/537.36',
#     highlight_elements=True,
#     viewport_expansion=500,
#     allowed_domains=['x.com', 'twitter.com'],
# )

# Configure the browser for Docker environment
# chrome_binary = getenv('CHROME_BINARY_PATH', '/usr/bin/google-chrome-stable')
browser_profile = BrowserProfile(
    # This points to the profile directory INSIDE the container
    user_data_dir="/home/artur/.config/browseruse",

    # Run headfully to see it in VNC
    headless=False,

    # Best-practice browser arguments for Docker
    args=[
        '--no-sandbox',
    ],

    # Other settings
    viewport={"width": 1280, "height": 1100},
    locale='en-US',
    allowed_domains=['x.com', 'twitter.com'],
)

browser_session = BrowserSession(browser_profile=browser_profile)

# browser = Browser(
#     config=BrowserConfig(
#         browser_binary_path="/usr/bin/google-chrome",
#         extra_browser_args=[
#             '--no-sandbox',
#             "user_data_dir=/home/appuser/.config/browseruse",
#         #     '--disable-dev-shm-usage',
#         #     '--disable-gpu',
#         #     '--remote-debugging-port=9222',
#         #     '--disable-features=VizDisplayCompositor',
#         #     '--disable-background-timer-throttling',
#         #     '--disable-backgrounding-occluded-windows',
#         #     '--disable-renderer-backgrounding',
#         #     '--no-first-run',
#         #     '--disable-default-apps',
#         #     '--disable-extensions',
#         #     '--disable-infobars',
#         ],
#         headless=False,
#     )
# )

llm = ChatOpenAI(
    model="google/gemini-2.5-flash-preview-05-20",
    base_url=requesty_base_url,
    api_key=SecretStr(requesty_api_key) if requesty_api_key else None,
)

async def main():
    try:
        # --- LOAD THE PROMPT FROM THE FILE ---
        # agent_task_prompt = load_prompt_from_file('cecil_dao_prompt.md')
        agent_task_prompt = load_prompt_from_file('tiger_test_prompt.md')

        if not agent_task_prompt:
            print("Could not load the agent prompt. Exiting.")
            return

        initial_actions = [
            {'open_tab': {'url': 'https://x.com'}},
        ]
        agent = Agent(
            task=agent_task_prompt,
            llm=llm,
            browser_session=browser_session,
            initial_actions=initial_actions,
            max_actions_per_step=15 # Might need to increase for a multi-step workflow
        )
        result = await agent.run()
        print("Task completed successfully:")
        print(result)
    except Exception as e:
        print(f"Error occurred: {e}")
    # finally:
    #     try:
    #         await browser.close()
    #     except Exception as e:
    #         print(f"Error closing browser: {e}")

if __name__ == "__main__":
    asyncio.run(main())
