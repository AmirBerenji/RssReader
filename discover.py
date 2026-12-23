import feedparser
from urllib.parse import quote_plus

QUERIES = [
    'launches new publication',
    'launches news site',
    'launches new magazine',
    'launches newsletter',
    'new local news outlet launches',
    'nonprofit newsroom launches',
    'debuts new digital magazine',
    'launches independent publication',
]

# A headline must contain at least one of these to be worth sending to the LLM
KEYWORDS = [
    "magazine", "newsletter", "news site", "news website", "newsroom",
    "news outlet", "outlet", "publication", "newspaper", "news platform",
]


def clean_title(title):
    """Google News adds ' - Source Name' at the end. Remove it."""
    return title.rsplit(" - ", 1)[0]


def looks_relevant(title):
    """Cheap keyword pre-filter before the expensive LLM step."""
    text = clean_title(title).lower()
    return any(k in text for k in KEYWORDS)


def google_news_url(query, days=30):
    """Build a Google News RSS search URL for the last N days."""
    q = quote_plus(f"{query} when:{days}d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


def discover(days=30):
    """Collect articles from all queries, without duplicates.
    The same story often comes from several sources, so we compare titles
    without the ' - Source' ending and without upper/lower case differences."""
    articles = {}
    for query in QUERIES:
        feed = feedparser.parse(google_news_url(query, days))
        print(f"{query}: {len(feed.entries)} articles")
        for entry in feed.entries:
            title = entry.title
            key = clean_title(title).lower()
            if key not in articles:
                articles[key] = {
                    "title": title,
                    "source": entry.get("source", {}).get("title", ""),
                    "date": entry.get("published", ""),
                    "link": entry.link,
                }
    return list(articles.values())


if __name__ == "__main__":
    results = discover()
    relevant = [a for a in results if looks_relevant(a["title"])]

    print(f"\nTotal unique articles: {len(results)}")
    print(f"After keyword filter:  {len(relevant)}\n")
    for a in relevant[:30]:
        print("-", clean_title(a["title"]))