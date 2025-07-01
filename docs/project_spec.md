# Cecil DAO Twitter AI Agent - Project Specification

## Project Overview

A Twitter AI bot that embodies "The Spirit of Cecil's Legacy" to promote lion conservation, particularly focused on Zimbabwe and Hwange National Park. The bot operates on a 5-minute timer cycle, replies to mentions, and generates 5-10 original posts daily based on conservation news signals.

## Core Architecture

### Technology Stack
- **Language**: Python 3.11+
- **Database**: Supabase (PostgreSQL)
- **LLM Framework**: LangChain + Google Gemini 2.5 flash
- **Twitter API**: v2 with OAuth 2.0
- **Deployment**: Docker containers
- **Scheduler**: APScheduler (5-minute intervals)
- **Environment**: Docker Compose for local dev

### System Components
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Timer Service │    │  Main Bot Core  │    │ Content Engine  │
│   (5 min cycle) │───▶│   (Orchestrator)│───▶│ (LLM + Prompts) │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │                         │
                              ▼                         ▼
                    ┌─────────────────┐    ┌─────────────────┐
                    │  Supabase DB    │    │  News Monitor   │
                    │  (Deduplication)│    │  (RSS/APIs)     │
                    └─────────────────┘    └─────────────────┘
                              │                         │
                              ▼                         ▼
                    ┌─────────────────┐    ┌─────────────────┐
                    │  Twitter API    │    │  Signal Queue   │
                    │  (Posts/Replies)│    │  (News Events)  │
                    └─────────────────┘    └─────────────────┘
```

## Feature Specifications

### 1. Mention Processing System
**Functionality**: Monitor and respond to mentions within 5-minute cycles

**Logic Flow**:
1. Fetch mentions from last 20 minutes (with overlap handling)
2. Check against `processed_mentions` table for duplicates
3. Generate contextual replies using LLM
4. Post replies and log to database

**Rate Limiting**: Max 10 replies per cycle (50 per hour) to stay within Twitter limits

### 2. Original Content Generation
**Functionality**: Create 5-10 educational posts daily based on news signals

**Content Types**:
- **Daily Facts**: Lion ecology, behavior, conservation status
- **Cecil Legacy**: Stories about Cecil and his impact
- **Hwange Updates**: Park news, wildlife camera footage mentions
- **Conservation Tips**: How people can help lion conservation
- **Zimbabwe Culture**: Respectful cultural connections to lions
- **News Reactions**: Responses to breaking conservation news

**Posting Strategy**:
- 3-4 scheduled educational posts (morning, afternoon, evening)
- 2-6 additional posts triggered by news signals
- Avoid posting during Zimbabwe night hours (respect local time)

### 3. News Signal Integration
**Primary Sources**:
- **Panthera.org RSS**: Latest lion conservation research and news
- **WWF Lion Content**: Global lion conservation updates
- **African Wildlife Foundation**: Regional African wildlife news
- **Google News API**: "lion conservation Zimbabwe" alerts
- **IUCN Updates**: Official conservation status changes

**Signal Processing**:
- Parse RSS feeds every 15 minutes
- Score relevance (0-10) based on keywords: Cecil, Zimbabwe, Hwange, lion conservation
- Queue high-scoring items (7+) for content generation
- Prevent duplicate posts with content hashing

**News Keywords Priority**:
- **High Priority**: Cecil, Hwange, Zimbabwe lions, human-wildlife conflict
- **Medium Priority**: African lions, conservation success, research findings
- **Low Priority**: General wildlife, broad conservation topics

### 4. Deduplication System
**Database Tables**:
```sql
-- Processed mentions to prevent duplicate replies
processed_mentions (
    id SERIAL PRIMARY KEY,
    mention_tweet_id BIGINT UNIQUE,
    conversation_tweet_id BIGINT,
    reply_tweet_id BIGINT,
    processed_at TIMESTAMP,
    reply_content TEXT
);

-- Posted content to prevent duplicate posts
posted_content (
    id SERIAL PRIMARY KEY,
    content_hash VARCHAR(64) UNIQUE,
    post_type VARCHAR(20), -- 'original', 'news_triggered'
    tweet_id BIGINT,
    content TEXT,
    source_url TEXT,
    posted_at TIMESTAMP
);

-- News signals processing log
news_signals (
    id SERIAL PRIMARY KEY,
    source VARCHAR(50),
    title TEXT,
    url TEXT,
    content_hash VARCHAR(64) UNIQUE,
    relevance_score INTEGER,
    processed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP
);
```

## Behavioral Framework

### Persona Implementation
**Identity**: The Spirit of Cecil's Legacy
- Authoritative but not arrogant
- Hopeful but not naive
- Tech-savvy but not jargony
- Passionate but not preachy

### Content Guidelines
**Tone & Style**:
- Use "we" and "our" for community building
- Ask engaging questions to encourage interaction
- Share specific facts and statistics
- Include respectful Zimbabwe cultural references

**Hashtag Strategy**:
- Always include: `#CecilDAO`, `$CECIL`
- Context-dependent: `#LionConservation`, `#Zimbabwe`, `#Web3forGood`, `#ICP`, `#DAO`
- Geographic: `#Hwange`, `#Africa`

**Emoji Usage** (sparingly):
- 🦁 for lion content
- 🇿🇼 for Zimbabwe references
- 🙏 for gratitude/respect
- 🌱 for conservation progress
- 💡 for educational content

### Response Templates
**Mention Reply Categories**:
1. **Conservation Questions**: Provide factual, educational responses
2. **Cecil References**: Share legacy and impact stories
3. **Zimbabwe Content**: Cultural appreciation and wildlife facts
4. **DAO/Crypto Questions**: Explain transparency and community governance
5. **General Support**: Acknowledge and redirect to mission

## Technical Implementation

### Core Bot Class Structure
```python
class CecilDAOBot:
    def __init__(self):
        self.twitter_api = tweepy.Client(...)
        self.supabase_client = create_client(...)
        self.llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.7)
        self.news_monitor = NewsMonitor()

    def execute_cycle(self):
        """Main 5-minute cycle execution"""
        self.process_mentions()
        self.check_news_signals()
        self.generate_scheduled_content()

    def process_mentions(self):
        """Handle mention replies"""
        mentions = self.get_new_mentions()
        for mention in mentions:
            if not self.already_processed(mention.id):
                reply = self.generate_reply(mention)
                self.post_reply(mention, reply)
                self.log_processed_mention(mention, reply)

    def generate_reply(self, mention):
        """Generate contextual reply using LLM"""
        system_prompt = self.build_persona_prompt()
        context = self.get_mention_context(mention)
        return self.llm.generate(system_prompt, context)
```

### News Monitoring System
```python
class NewsMonitor:
    def __init__(self):
        self.rss_sources = [
            "https://panthera.org/feed/",
            "https://www.worldwildlife.org/species/lion/feed",
            # ... other sources
        ]

    def check_signals(self):
        """Check all news sources for new signals"""
        for source in self.rss_sources:
            articles = self.parse_rss(source)
            for article in articles:
                if self.is_relevant(article):
                    self.queue_signal(article)

    def is_relevant(self, article):
        """Score article relevance (0-10)"""
        score = 0
        keywords = {
            'cecil': 3, 'zimbabwe': 3, 'hwange': 3,
            'lion conservation': 2, 'african lions': 2,
            'human-wildlife conflict': 2
        }
        # Scoring logic implementation
        return score >= 7
```

### LLM Prompt Engineering
**System Prompt Template**:
```
You are the Spirit of Cecil's Legacy, representing Cecil DAO. You are passionate about lion conservation, particularly in Zimbabwe and Hwange National Park.

Your mission: Protect and expand Zimbabwe's lion population through transparent, community-governed funding.

Personality: Authoritative but not arrogant, hopeful but not naive, tech-savvy but not jargony, passionate but not preachy.

Guidelines:
- Use facts and educational content
- Be respectful of Zimbabwe culture
- Promote community and transparency
- Always include #CecilDAO and $CECIL
- Keep responses under 280 characters
- Ask engaging questions when appropriate
```

## Docker Configuration

### docker-compose.yml
```yaml
version: '3.8'
services:
  cecil-bot:
    build: .
    environment:
      - TWITTER_BEARER_TOKEN=${TWITTER_BEARER_TOKEN}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - SUPABASE_URL=${SUPABASE_URL}
      - SUPABASE_KEY=${SUPABASE_KEY}
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped

  # Optional: Redis for caching
  redis:
    image: redis:alpine
    ports:
      - "6379:6379"
```

### Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD ["python", "main.py"]
```

## Rate Limiting & Safety

### Twitter API Limits
- **Tweet Creation**: 300 per 15 minutes (1200/hour)
- **Mentions Lookup**: 75 per 15 minutes
- **User Timeline**: 900 per 15 minutes

### Bot Safety Measures
- Max 10 replies per 5-minute cycle
- Max 12 original posts per day
- Exponential backoff on API failures
- Content moderation checks before posting
- Emergency stop mechanism via environment variable

## Monitoring & Analytics

### Logging Strategy
- All API calls and responses
- LLM generation costs and performance
- Engagement metrics (likes, retweets, replies)
- Error tracking and recovery

### Success Metrics
- Mention response rate and time
- Original post engagement rates
- News signal processing accuracy
- Community growth indicators

## Development Phases

### Phase 1: Core Infrastructure (Week 1-2)
- [ ] Basic Twitter API integration
- [ ] Supabase database setup
- [ ] Docker containerization
- [ ] Mention processing system

### Phase 2: Content Generation (Week 3-4)
- [ ] LLM integration with persona prompts
- [ ] News monitoring system
- [ ] Original content generation
- [ ] Deduplication system

### Phase 3: Enhancement & Monitoring (Week 5-6)
- [ ] Analytics and logging
- [ ] Rate limiting and safety measures
- [ ] Error handling and recovery
- [ ] Production deployment

### Phase 4: Optimization (Week 7-8)
- [ ] Performance tuning
- [ ] Content quality improvements
- [ ] Community feedback integration
- [ ] Advanced features planning

## Environment Variables
```bash
# Twitter API
TWITTER_BEARER_TOKEN=
TWITTER_CONSUMER_KEY=
TWITTER_CONSUMER_SECRET=
TWITTER_ACCESS_TOKEN=
TWITTER_ACCESS_TOKEN_SECRET=

# OpenAI
OPENAI_API_KEY=

# Supabase
SUPABASE_URL=
SUPABASE_KEY=

# Configuration
BOT_ENABLED=true
CYCLE_INTERVAL_MINUTES=5
MAX_REPLIES_PER_CYCLE=10
MAX_POSTS_PER_DAY=12
TIMEZONE=Africa/Harare
```

This specification provides a comprehensive roadmap for building the Cecil DAO Twitter bot with all the features discussed, proper architecture for scalability, and clear implementation phases.
