# Proactive Engagement Features

This document describes the proactive engagement features that transform the Cecil DAO bot from a passive responder into an active community advocate.

## Overview

The proactive engagement system consists of two main features:

1. **Timeline Monitor** - Monitors the timelines of conservation organizations the bot follows and intelligently replies to relevant posts
2. **Hashtag Monitor** - Proactively searches for conversations using specific conservation hashtags and joins them in a controlled manner

Both features are designed with multiple safety layers to ensure non-spammy, value-adding engagement.

## Features

### 1. Timeline Monitor (`timeline_monitor.py`)

**Purpose**: Monitor timelines of followed conservation organizations and engage with their relevant content.

**How it works**:
- Checks recent tweets from accounts listed in `ACCOUNTS_TO_MONITOR`
- Uses AI filtering to determine if tweets are worth engaging with
- Generates contextual replies using the bot's conservation persona
- Limits to 2 engagements per cycle to avoid being aggressive

**Safety measures**:
- Deduplication: Tracks seen tweets to avoid repeat processing
- AI filtering: Only engages with conservation/wildlife content
- Rate limiting: Maximum 2 timeline engagements per 5-minute cycle
- One reply per user per cycle to avoid spamming individual accounts

### 2. Hashtag Monitor (`hashtag_monitor.py`)

**Purpose**: Find and join public conservation conversations via hashtag searches.

**How it works**:
- Searches for tweets using hashtags from `HASHTAGS_TO_MONITOR`
- Uses stricter AI filtering for public engagement
- Prioritizes tweets with higher engagement (likes/retweets)
- Generates thoughtful replies that add value to conversations

**Safety measures**:
- Daily limit: Maximum 5 proactive engagements per day
- Cycle limit: Only 1 hashtag engagement per 5-minute cycle
- Stricter filtering: Only engages with questions, strong opinions, or significant news
- Random hashtag selection to vary activity patterns

## Configuration

### Required Settings in `config.py`

```python
# Accounts to monitor (User IDs of conservation organizations)
ACCOUNTS_TO_MONITOR = [
    "123456789",  # Example: Panthera
    "987654321",  # Example: WWF
]

# Hashtags to monitor for engagement opportunities
HASHTAGS_TO_MONITOR = [
    "#LionConservation",
    "#Hwange",
    "#Web3ForGood",
    "#WildlifeConservation",
    "#ConservationTech",
    "#ZimbabweWildlife",
    "#CecilTheLion",
]

# Safety limits
MAX_TIMELINE_ENGAGEMENTS_PER_CYCLE = 2
MAX_HASHTAG_ENGAGEMENTS_PER_CYCLE = 1
MAX_PROACTIVE_ENGAGEMENTS_PER_DAY = 5
```

### Finding User IDs for Timeline Monitoring

To monitor an organization's timeline, you need their User ID (not username):

1. Use online tools like `tweeterid.com` or `twitterid.com`
2. Or use Twitter API: `client.get_user(username="organizationname").data.id`
3. Add the numeric ID to `ACCOUNTS_TO_MONITOR`

## Database Schema

The features require two new database tables:

### `followed_timeline_log`
Tracks tweets seen from followed accounts to prevent reprocessing.

```sql
CREATE TABLE followed_timeline_log (
    id SERIAL PRIMARY KEY,
    tweet_id BIGINT UNIQUE NOT NULL,
    author_id BIGINT NOT NULL,
    checked_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    was_engaged BOOLEAN DEFAULT FALSE
);
```

### `proactive_engagement_log`
Tracks proactive engagements via hashtag searches.

```sql
CREATE TABLE proactive_engagement_log (
    id SERIAL PRIMARY KEY,
    tweet_id BIGINT UNIQUE NOT NULL,
    search_query TEXT NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

Run the SQL in `proactive_engagement_schema.sql` to create these tables in your Supabase database.

## How It Works

### Integration with Main Bot Cycle

The proactive engagement features are integrated into the main bot cycle (`bot.py`):

```python
def execute_cycle(self):
    # Existing functionality
    self._process_mentions()
    self._generate_original_content()
    
    # New proactive features
    self.timeline_monitor.check_timelines()
    self.hashtag_monitor.check_hashtags()
```

### AI-Powered Decision Making

Both monitors use AI to decide whether to engage:

**Timeline Monitor**: Looks for conservation content, wildlife news, community efforts, avoiding simple thanks or administrative posts.

**Hashtag Monitor**: Uses stricter criteria, only engaging with questions, strong opinions, or significant news to avoid adding noise to public conversations.

### Reply Generation

Proactive replies are generated using the same persona system as mention replies, but with specific prompts for:
- Adding value to existing conversations
- Being supportive and informative
- Encouraging further discussion
- Feeling natural and conversational, not promotional

## Monitoring and Debugging

### Log Output

The system provides detailed logging:
- Which accounts/hashtags are being checked
- AI filtering decisions
- Engagement attempts and results
- Rate limiting activations

### Database Views

Optional monitoring views are created:
- `proactive_engagement_summary`: Daily engagement counts by hashtag
- `timeline_engagement_summary`: Timeline checking and engagement stats

### Safety Monitoring

Monitor these metrics to ensure healthy engagement:
- Daily proactive engagement count (should stay under 5)
- Engagement success rate (posted replies vs attempts)
- Response patterns (avoid clustering or repetitive behavior)

## API Requirements

### Twitter API Endpoints Used

**Timeline Monitoring**:
- `get_users_tweets()` - Fetch user timelines
- Requires Twitter API v2 with appropriate access levels

**Hashtag Monitoring**:
- `search_recent_tweets()` - Search for hashtags
- Free tier may have limited search capabilities

### Rate Limits

The system respects Twitter's rate limits:
- Built-in `wait_on_rate_limit=True` in TwitterClient
- Conservative engagement limits to stay well within API quotas
- Staggered activity patterns to avoid bursts

## Best Practices

### Account Selection for Timeline Monitoring

Choose accounts that:
- Post regularly about conservation
- Have quality, engaging content
- Are aligned with Cecil DAO's mission
- Won't be annoyed by thoughtful engagement

### Hashtag Selection

Choose hashtags that:
- Are actively used in conservation discussions
- Aren't overly broad or spammy
- Align with Cecil DAO's focus areas
- Have engaged communities, not just promotional content

### Content Quality

The AI filtering ensures replies:
- Add genuine value to conversations
- Demonstrate knowledge and care about conservation
- Encourage meaningful discussion
- Represent the Cecil DAO brand positively

## Troubleshooting

### No Engagements Happening

1. Check if accounts are configured in `ACCOUNTS_TO_MONITOR`
2. Verify hashtags are active in `HASHTAGS_TO_MONITOR`
3. Check daily/cycle limits haven't been reached
4. Review AI filtering - it may be correctly rejecting low-value content
5. Verify Twitter API access for timeline/search endpoints

### Too Many/Too Few Engagements

Adjust limits in config:
- `MAX_TIMELINE_ENGAGEMENTS_PER_CYCLE`
- `MAX_HASHTAG_ENGAGEMENTS_PER_CYCLE`
- `MAX_PROACTIVE_ENGAGEMENTS_PER_DAY`

### Poor Engagement Quality

The AI filtering can be tuned by modifying the prompts in:
- `TimelineMonitor._should_engage()`
- `HashtagMonitor._should_engage_search()`

## Future Enhancements

Potential improvements:
- ML-based engagement quality scoring
- Community response rate tracking
- Dynamic hashtag discovery
- Cross-platform engagement (LinkedIn, etc.)
- Engagement time optimization based on audience activity