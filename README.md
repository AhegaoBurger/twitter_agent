# Cecil DAO Twitter Bot

A Twitter AI bot that embodies "The Spirit of Cecil's Legacy" to promote lion
conservation, particularly focused on Zimbabwe and Hwange National Park. The bot
operates on a 5-minute timer cycle, replies to mentions, and generates 5-10
original posts daily based on conservation news signals.

## Features

- **Automated Mention Replies**: Responds to Twitter mentions within 5-minute
  cycles
- **Original Content Generation**: Creates 5-10 educational posts daily based on
  news signals
- **News Signal Integration**: Monitors RSS feeds for lion conservation news
- **Deduplication System**: Prevents duplicate posts and replies
- **Rate Limiting**: Respects Twitter API limits with built-in safety measures

## Setup Instructions

### 1. Environment Setup

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` with your actual values:

- **Twitter API**: Get credentials from
  [Twitter Developer Portal](https://developer.twitter.com/)
- **Requesty API**: Get your API key from [Requesty](https://requesty.ai/)
- **Supabase**: Create a project at [Supabase](https://supabase.com/)

### 2. Database Setup

Create the following tables in your Supabase database:

```sql
-- Processed mentions to prevent duplicate replies
CREATE TABLE processed_mentions (
    id SERIAL PRIMARY KEY,
    mention_tweet_id BIGINT UNIQUE,
    conversation_tweet_id BIGINT,
    reply_tweet_id BIGINT,
    processed_at TIMESTAMP,
    reply_content TEXT
);

-- Posted content to prevent duplicate posts
CREATE TABLE posted_content (
    id SERIAL PRIMARY KEY,
    content_hash VARCHAR(64) UNIQUE,
    post_type VARCHAR(20), -- 'original', 'news_triggered'
    tweet_id BIGINT,
    content TEXT,
    source_url TEXT,
    posted_at TIMESTAMP
);

-- News signals processing log
CREATE TABLE news_signals (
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

### 3. Installation

Install dependencies using uv (recommended) or pip:

```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -e .
```

### 4. Running the Bot

#### Option A: Direct Python Execution

```bash
# Using uv
uv run src/main.py

# Or using python directly
python src/main.py
```

#### Option B: Docker (Production)

Build and run with Docker:

```bash
# Build the image
docker build -t cecil-dao-bot .

# Run the container
docker run --env-file .env cecil-dao-bot
```

#### Option C: Docker Compose

```bash
# Start the bot
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the bot
docker-compose down
```

## Configuration

### Bot Behavior

- **Cycle Interval**: Runs every 5 minutes by default (configurable via
  `CYCLE_INTERVAL_MINUTES`)
- **Reply Limits**: Max 10 replies per cycle to respect Twitter rate limits
- **Post Frequency**: 5-10 original posts per day, avoiding Zimbabwe night hours
- **Timezone**: Respects Africa/Harare timezone for scheduling

### Content Types

The bot generates several types of content:

1. **Daily Facts**: Lion ecology, behavior, conservation status
2. **Cecil Legacy**: Stories about Cecil and his impact
3. **Hwange Updates**: Park news, wildlife information
4. **Conservation Tips**: How people can help lion conservation
5. **Zimbabwe Culture**: Respectful cultural connections to lions
6. **News Reactions**: Responses to breaking conservation news

### News Sources

The bot monitors several RSS feeds:

- Panthera.org (lion conservation research)
- WWF Lion Content (global lion updates)
- African Wildlife Foundation (regional wildlife news)

## Project Structure

```
posting/
├── src/
│   ├── bot.py                 # Main bot orchestrator
│   ├── config.py              # Configuration and environment variables
│   ├── main.py                # Entry point and scheduler
│   ├── utils.py               # Utility functions
│   ├── clients/
│   │   ├── db_client.py       # Supabase database client
│   │   ├── llm_client.py      # LLM integration (Requesty API)
│   │   └── twitter_client.py  # Twitter API client
│   └── services/
│       ├── content_generator.py # Content generation logic
│       └── news_monitor.py     # RSS feed monitoring
├── pyproject.toml             # Project dependencies
├── .env.example               # Environment variables template
└── README.md                  # This file
```

## Monitoring & Troubleshooting

### Logs

The bot logs all activities to the console. Key log messages include:

- Mention processing status
- Content generation results
- API errors and rate limiting
- News signal processing

### Common Issues

1. **Rate Limiting**: The bot automatically handles Twitter rate limits with
   exponential backoff
2. **Missing Environment Variables**: Ensure all required variables are set in
   `.env`
3. **Database Connection**: Verify Supabase credentials and table setup
4. **LLM API Errors**: Check Requesty API key and base URL
5. **Twitter 403 Forbidden Error**:
   - Ensure your Twitter app has **"Read and Write"** permissions (not just
     "Read")
   - Go to
     [Twitter Developer Portal](https://developer.twitter.com/en/portal/dashboard)
   - Navigate to your app's "User authentication settings"
   - Set "App permissions" to "Read and write"
   - **Important**: After changing permissions, regenerate your Access Token and
     Access Token Secret
   - Update the new tokens in your `.env` file

### Emergency Stop

Set `BOT_ENABLED=false` in your environment to disable the bot without stopping
the process.

## Development

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src
```

### Code Style

```bash
# Format code
uv run black src/

# Check types
uv run pyright src/
```

## Safety & Rate Limits

The bot includes several safety measures:

- Maximum 10 replies per 5-minute cycle
- Maximum 12 original posts per day
- Exponential backoff on API failures
- Content moderation checks before posting
- Emergency stop mechanism

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is part of the Cecil DAO initiative for lion conservation.

## Support

For issues and questions:

1. Check the troubleshooting section above
2. Review the logs for error messages
3. Ensure all environment variables are correctly set
4. Verify database table structure matches the schema
