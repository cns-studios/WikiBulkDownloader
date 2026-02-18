import requests
from datetime import datetime, timedelta


PAGEVIEWS_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/top"
    "/en.wikipedia/all-access/{year}/{month:02d}/{day:02d}"
)

HEADERS = {
    "User-Agent": "WikiDownloader/1.0 (https://github.com/wikidownloader; contact@example.com)",
    "Accept": "application/json",
}

EXCLUDED_PREFIXES = (
    "Special:",
    "Wikipedia:",
    "User:",
    "Talk:",
    "Template:",
    "Help:",
    "Category:",
    "Portal:",
    "File:",
    "MediaWiki:",
    "Draft:",
    "Module:",
)

EXCLUDED_TITLES = {
    "Main_Page",
    "-",
    "Search",
    "Undefined",
}


def is_valid_article(title):
    if title in EXCLUDED_TITLES:
        return False
    for prefix in EXCLUDED_PREFIXES:
        if title.startswith(prefix):
            return False
    return True


def fetch_top_articles(days=30):
    aggregated = {}
    today = datetime.utcnow()

    for i in range(1, days + 1):
        date = today - timedelta(days=i)
        url = PAGEVIEWS_URL.format(
            year=date.year, month=date.month, day=date.day
        )

        try:
            response = requests.get(url, headers=HEADERS, timeout=30)
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"  Warning: failed to fetch data for {date.strftime('%Y-%m-%d')}: {e}")
            continue

        data = response.json()
        items = data.get("items", [])
        if not items:
            continue

        articles = items[0].get("articles", [])
        for article in articles:
            title = article.get("article", "")
            views = article.get("views", 0)
            if is_valid_article(title):
                aggregated[title] = aggregated.get(title, 0) + views

        fetched_date = date.strftime("%Y-%m-%d")
        print(f"  Fetched pageviews for {fetched_date} ({len(articles)} entries)")

    ranked = sorted(aggregated.items(), key=lambda x: x[1], reverse=True)
    return [(title, views) for title, views in ranked]
