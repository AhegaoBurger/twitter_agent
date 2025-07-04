# src/services/news_monitor.py
import feedparser
from clients.db_client import PostgresClient
import config
import utils


class NewsMonitor:
    def __init__(self, db_client: PostgresClient):
        self.db_client = db_client

    def _score_relevance(self, text: str) -> int:
        """Scores article relevance based on keywords."""
        score = 0
        text_lower = text.lower()
        for keyword, points in config.NEWS_KEYWORDS_PRIORITY.items():
            if keyword in text_lower:
                score += points
        return score

    def check_signals(self):
        """Checks all configured RSS sources for new, relevant articles."""
        print("Checking for news signals...")
        for source, url in config.NEWS_RSS_SOURCES.items():
            try:
                feed = feedparser.parse(url)
                print(f"Parsing RSS feed {url} for {source}...")
                for entry in feed.entries:
                    title = str(getattr(entry, "title", ""))
                    link = str(getattr(entry, "link", ""))
                    summary = str(getattr(entry, "summary", ""))
                    content_to_check = f"{title} {summary}"

                    # Skip if essential fields are missing
                    if not title or not link:
                        continue

                    # Create a unique hash for the article URL
                    url_hash = utils.create_hash(link)

                    # Deduplication check
                    if self.db_client.is_signal_processed(url_hash):
                        continue

                    score = self._score_relevance(content_to_check)

                    if score >= config.NEWS_RELEVANCE_THRESHOLD:
                        print(
                            f"Found relevant article from {source}: '{title}' (Score: {score})"
                        )
                        self.db_client.log_news_signal(
                            source, title, link, url_hash, score
                        )

            except Exception as e:
                print(f"Error parsing RSS feed {url}: {e}")
