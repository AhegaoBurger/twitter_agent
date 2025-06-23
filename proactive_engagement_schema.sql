-- SQL Schema for Proactive Engagement Features
-- Run this in your Supabase SQL editor to create the required tables

-- Table to track tweets we've seen from accounts the bot follows
CREATE TABLE IF NOT EXISTS followed_timeline_log (
    id SERIAL PRIMARY KEY,
    tweet_id BIGINT UNIQUE NOT NULL,
    author_id BIGINT NOT NULL,
    checked_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    was_engaged BOOLEAN DEFAULT FALSE
);

-- Add index for faster lookups
CREATE INDEX IF NOT EXISTS idx_followed_timeline_tweet_id ON followed_timeline_log(tweet_id);
CREATE INDEX IF NOT EXISTS idx_followed_timeline_author_id ON followed_timeline_log(author_id);
CREATE INDEX IF NOT EXISTS idx_followed_timeline_checked_at ON followed_timeline_log(checked_at);

-- Table to track proactive engagements via hashtag searches
CREATE TABLE IF NOT EXISTS proactive_engagement_log (
    id SERIAL PRIMARY KEY,
    tweet_id BIGINT UNIQUE NOT NULL,
    search_query TEXT NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Add indexes for faster lookups
CREATE INDEX IF NOT EXISTS idx_proactive_engagement_tweet_id ON proactive_engagement_log(tweet_id);
CREATE INDEX IF NOT EXISTS idx_proactive_engagement_processed_at ON proactive_engagement_log(processed_at);
CREATE INDEX IF NOT EXISTS idx_proactive_engagement_search_query ON proactive_engagement_log(search_query);

-- Optional: Add RLS (Row Level Security) policies if needed
-- ALTER TABLE followed_timeline_log ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE proactive_engagement_log ENABLE ROW LEVEL SECURITY;

-- Optional: Create a view for monitoring proactive engagement activity
CREATE OR REPLACE VIEW proactive_engagement_summary AS
SELECT
    DATE(processed_at) as engagement_date,
    search_query,
    COUNT(*) as engagement_count
FROM proactive_engagement_log
GROUP BY DATE(processed_at), search_query
ORDER BY engagement_date DESC, engagement_count DESC;

-- Optional: Create a view for timeline engagement summary
CREATE OR REPLACE VIEW timeline_engagement_summary AS
SELECT
    DATE(checked_at) as check_date,
    author_id,
    COUNT(*) as tweets_checked,
    COUNT(*) FILTER (WHERE was_engaged = true) as tweets_engaged
FROM followed_timeline_log
GROUP BY DATE(checked_at), author_id
ORDER BY check_date DESC, tweets_engaged DESC;
