# src/config.py
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# --- Twitter API ---
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN")
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY")
TWITTER_API_KEY_SECRET = os.getenv("TWITTER_API_KEY_SECRET")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN")
TWITTER_ACCESS_TOKEN_SECRET = os.getenv("TWITTER_ACCESS_TOKEN_SECRET")
TWITTER_BOT_USER_ID = os.getenv("TWITTER_BOT_USER_ID")

# Validate required Twitter credentials
if not all(
    [
        TWITTER_BEARER_TOKEN,
        TWITTER_API_KEY,
        TWITTER_API_KEY_SECRET,
        TWITTER_ACCESS_TOKEN,
        TWITTER_ACCESS_TOKEN_SECRET,
        TWITTER_BOT_USER_ID,
    ]
):
    raise ValueError("Missing required Twitter API credentials")

# --- Requesty API ---
LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_BASE_URL = os.getenv("LLM_BASE_URL")

# Validate required LLM credentials
if not LLM_API_KEY:
    raise ValueError("Missing required LLM_API_KEY")
if not LLM_BASE_URL:
    raise ValueError("Missing required LLM_BASE_URL")

# --- Replicate API ---
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")

# Validate required Replicate credentials
if not REPLICATE_API_TOKEN:
    raise ValueError("Missing required REPLICATE_API_TOKEN")

# --- PostgreSQL DB ---
DB_URL = os.getenv("DB_URL")
USE_DB_URL = os.getenv("USE_DB_URL", "true").lower() == "true"
USER = os.getenv("user")
PASSWORD = os.getenv("password")
HOST = os.getenv("host")
PORT = os.getenv("port")
DBNAME = os.getenv("dbname")

# Validate required DB credentials
if USE_DB_URL and not DB_URL:
    raise ValueError("USE_DB_URL is enabled but DB_URL is missing")
if not USE_DB_URL and not all([USER, PASSWORD, HOST, PORT, DBNAME]):
    raise ValueError(
        "Individual DB parameters are missing (user, password, host, port, dbname)"
    )

# --- Bot Settings ---
BOT_ENABLED = os.getenv("BOT_ENABLED", "true").lower() == "true"
CYCLE_INTERVAL_MINUTES = int(
    os.getenv("CYCLE_INTERVAL_MINUTES", 5)
)  # Increased from 5 to 15 minutes
MAX_REPLIES_PER_CYCLE = int(
    os.getenv("MAX_REPLIES_PER_CYCLE", 5)
)  # Reduced from 10 to 5 to avoid rate limits
TIMEZONE = os.getenv("TIMEZONE", "Africa/Harare")

# --- Content & Persona ---
LLM_MODEL = "google/gemini-2.5-flash"
LLM_TEMPERATURE = 0.7

# --- Image Generation ---
IMAGE_MODEL = "black-forest-labs/flux-dev"
IMAGE_GENERATION_ENABLED = (
    os.getenv("IMAGE_GENERATION_ENABLED", "true").lower() == "true"
)
IMAGE_GENERATION_PROBABILITY = float(
    os.getenv("IMAGE_GENERATION_PROBABILITY", "0.3")
)  # 30% chance for original posts

# System prompt is now loaded from prompts/cecil_dao_system_prompt.md

# As per your spec, for news monitoring
NEWS_RSS_SOURCES = {
    "Panthera": "https://panthera.org/feed/",
    "WWF Lions": "https://www.worldwildlife.org/species/lion/feed",
    "AWF": "https://www.awf.org/feed",
    "Google News": "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US%3Aen&oc=11&q=lion+conservation+zimbabwe",
    # Add Google News RSS link here. You can create one via news.google.com
    # Example: "Google News": "https://news.google.com/rss/search?q=lion+conservation+zimbabwe..."
}

NEWS_KEYWORDS_PRIORITY = {
    "cecil": 3,
    "hwange": 3,
    "zimbabwe": 3,
    "lion": 2,
    "conservation": 2,
    "panthera": 2,
    "human-wildlife conflict": 2,
    "poaching": 2,
    "awf": 1,
    "wwf": 1,
    "wildlife": 1,
}
NEWS_RELEVANCE_THRESHOLD = 7  # Score of 7+ is considered high-scoring

# --- Proactive Engagement Settings ---
# Accounts to monitor for timeline engagement (User IDs)
ACCOUNTS_TO_MONITOR = [
    # Add User IDs of conservation organizations to monitor
    # "13201312", # @WWF
    # "116213384", # @weareakashinga
    # "9855132", # @ifawglobal
    # "87278028", # @AWF_Official
    # "40079154", # @SheldrickTrust
    # "15309072", # @Defenders
]

# Hashtags to monitor for proactive engagement
HASHTAGS_TO_MONITOR = [
    "#LionConservation",
    "#Hwange",
    "#Web3ForGood",
    "#WildlifeConservation",
    "#ConservationTech",
    "#ZimbabweWildlife",
    "#CecilTheLion",
]

# Engagement limits for safety
MAX_TIMELINE_ENGAGEMENTS_PER_CYCLE = 2
MAX_HASHTAG_ENGAGEMENTS_PER_CYCLE = 1
MAX_PROACTIVE_ENGAGEMENTS_PER_DAY = 5


# --- Human-in-the-Loop Approval Settings ---
HUMAN_APPROVAL_ENABLED = os.getenv("HUMAN_APPROVAL_ENABLED", "true").lower() == "true"

# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_APPROVED_USER_IDS = [
    int(id.strip())
    for id in os.getenv("TELEGRAM_APPROVED_USER_IDS", "").split(",")
    if id.strip()
]

# Approval Settings
APPROVAL_TIMEOUT_MINUTES = int(os.getenv("APPROVAL_TIMEOUT_MINUTES", "30"))  # 30 minutes default
APPROVAL_RETRY_ON_FEEDBACK = os.getenv("APPROVAL_RETRY_ON_FEEDBACK", "true").lower() == "true"
MAX_APPROVAL_RETRIES = int(os.getenv("MAX_APPROVAL_RETRIES", "2"))

# Validate Telegram configuration if approval is enabled
if HUMAN_APPROVAL_ENABLED:
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("HUMAN_APPROVAL_ENABLED is true but TELEGRAM_BOT_TOKEN is missing")
    if not TELEGRAM_APPROVED_USER_IDS:
        raise ValueError("HUMAN_APPROVAL_ENABLED is true but TELEGRAM_APPROVED_USER_IDS is missing")
    print(f"Human approval enabled with {len(TELEGRAM_APPROVED_USER_IDS)} approved users")
else:
    print("Human approval is disabled - tweets will post automatically")
