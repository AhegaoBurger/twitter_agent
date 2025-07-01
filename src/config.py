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
if not all([TWITTER_BEARER_TOKEN, TWITTER_API_KEY, TWITTER_API_KEY_SECRET,
            TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET, TWITTER_BOT_USER_ID]):
    raise ValueError("Missing required Twitter API credentials")

# --- Requesty API ---
REQUESTY_API_KEY = os.getenv("REQUESTY_API_KEY")
REQUESTY_BASE_URL = os.getenv("REQUESTY_BASE_URL")

# Validate required LLM credentials
if not REQUESTY_API_KEY:
    raise ValueError("Missing required REQUESTY_API_KEY")
if not REQUESTY_BASE_URL:
    raise ValueError("Missing required REQUESTY_BASE_URL")

# --- Replicate API ---
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")

# Validate required Replicate credentials
if not REPLICATE_API_TOKEN:
    raise ValueError("Missing required REPLICATE_API_TOKEN")

# --- PostgreSQL DB ---
DB_URL = os.getenv("DB_URL")
USER = os.getenv("user")
PASSWORD = os.getenv("password")
HOST = os.getenv("host")
PORT = os.getenv("port")
DBNAME = os.getenv("dbname")

# Validate required DB credentials
if not DB_URL:
    raise ValueError("Missing required DB_URL")

# --- Bot Settings ---
BOT_ENABLED = os.getenv("BOT_ENABLED", "true").lower() == "true"
CYCLE_INTERVAL_MINUTES = int(os.getenv("CYCLE_INTERVAL_MINUTES", 5))
MAX_REPLIES_PER_CYCLE = int(os.getenv("MAX_REPLIES_PER_CYCLE", 10))
TIMEZONE = os.getenv("TIMEZONE", "Africa/Harare")

# --- Content & Persona ---
LLM_MODEL = "google/gemini-2.5-flash"
LLM_TEMPERATURE = 0.7

# --- Image Generation ---
IMAGE_MODEL = "black-forest-labs/flux-dev"
IMAGE_GENERATION_ENABLED = os.getenv("IMAGE_GENERATION_ENABLED", "true").lower() == "true"
IMAGE_GENERATION_PROBABILITY = float(os.getenv("IMAGE_GENERATION_PROBABILITY", "0.99"))  # 30% chance for original posts

# As per your spec, for the persona
SYSTEM_PROMPT = """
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
"""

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
    'cecil': 3, 'hwange': 3, 'zimbabwe': 3,
    'lion': 2, 'conservation': 2, 'panthera': 2,
    'human-wildlife conflict': 2, 'poaching': 2,
    'awf': 1, 'wwf': 1, 'wildlife': 1,
}
NEWS_RELEVANCE_THRESHOLD = 7 # Score of 7+ is considered high-scoring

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
