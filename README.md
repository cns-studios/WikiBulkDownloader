# Wikipedia Bulk Downloader

A command-line tool that downloads Wikipedia articles as individual HTML files,
starting with the most viewed articles and working its way down. You specify
a target download size and the tool fetches articles until that size is reached.

Article popularity is determined by aggregating pageview data from the
Wikimedia Pageviews API over a configurable number of days.

## Requirements

- Python 3.7 or later
- `requests` library

## Installation

Clone or download this repository, then install the dependency:

```
pip install requests
```

No other setup is needed.

## Usage

Basic usage with a target size:

```
python main.py --size 10G
```

This will download approximately 10 GB of Wikipedia article HTML files into
a folder called `wiki_articles` in the current directory.

### Options

| Flag         | Default         | Description                                      |
|--------------|-----------------|--------------------------------------------------|
| --size       | (required)      | Target download size. Accepts B, K, M, G, T.     |
| --output     | wiki_articles   | Output directory for saved HTML files.            |
| --days       | 30              | Number of past days to aggregate pageview data.   |
| --workers    | 5               | Number of concurrent download threads.            |
| --rate-limit | 10              | Maximum requests per second across all threads.   |

### Examples

Download 500 MB of articles into the default directory:

```
python main.py --size 500M
```

Download 2 GB with 8 threads and a higher rate limit:

```
python main.py --size 2G --workers 8 --rate-limit 15
```

Download into a custom directory using 60 days of pageview data:

```
python main.py --size 5G --output my_articles --days 60
```

Quick test download:

```
python main.py --size 100M --days 7
```

## How It Works

The download process has three stages.

### 1. Fetching Pageview Rankings

The tool queries the Wikimedia Pageviews API to retrieve the top 1000 most
viewed articles for each day over the configured time window. Results are
aggregated across all days, deduplicated, and sorted by total view count.

Special pages, meta pages, and non-article namespaces are filtered out.
This includes pages like Main_Page, Special:Search, User: pages, and similar.

With 30 days of data, you typically get several thousand unique articles
ranked by popularity. Increasing the --days value yields a larger pool.

### 2. Concurrent Downloading

Articles are downloaded using a thread pool. Multiple articles are fetched
at the same time, controlled by the --workers flag. All threads share a
global rate limiter that enforces the --rate-limit ceiling, preventing
any burst of requests from exceeding the configured rate.

Each thread uses a shared connection pool via `requests.Session`, which
reuses TCP connections and avoids the overhead of establishing a new
connection for every request.

If a request receives a 429 (Too Many Requests) response, the thread
respects the Retry-After header and backs off before retrying. Other
failures are retried up to 3 times with exponential backoff.

If a file already exists in the output directory, the tool counts its size
toward the total but skips re-downloading it.

### 3. Progress Reporting

A live progress bar updates twice per second showing:

- Percentage of target size completed
- Current downloaded size vs target size
- Number of articles saved so far
- Download speed
- Estimated time remaining
- Error count

## Rate Limiting

The tool is designed to stay within Wikimedia's API usage guidelines.
The default settings (5 workers, 10 requests/second) are conservative.

The rate limiter works globally across all threads. Regardless of how many
workers you configure, the total request rate will not exceed the
--rate-limit value. This is enforced by a token-based lock that spaces
out requests evenly.

If Wikipedia responds with a 429 status, the affected thread pauses for
the duration specified in the Retry-After header before retrying.

You can increase throughput by raising --rate-limit, but going above 20
requests per second is not recommended and may result in temporary blocks.

## Output Structure

Articles are saved as individual HTML files with sanitized filenames
derived from the article title:

```
wiki_articles/
    Albert_Einstein.html
    United_States.html
    Taylor_Swift.html
    World_War_II.html
    ...
```

Filenames are cleaned to remove characters that are not safe for
most filesystems. Titles longer than 200 characters are truncated.

## Size Accuracy

The --size value refers to the total raw size of downloaded HTML content
written to disk. The actual disk usage may differ slightly depending on
your filesystem's block size. No compression is applied.

## Limitations

- The Pageviews API returns at most 1000 articles per day. With the default
  30-day window, the practical ceiling is a few thousand unique articles.
  For very large downloads (50+ GB), increase --days to 90 or higher.

- Only English Wikipedia is supported.

- The tool downloads the current version of each article. There is no
  support for downloading historical revisions.

- If the ranked article pool is exhausted before the target size is
  reached, the tool stops and prints a warning showing the shortfall.

## API Attribution

This tool uses the following Wikimedia APIs:

- Wikimedia Pageviews API for article ranking data
- Wikimedia REST API for article HTML content

Please review the Wikimedia API usage guidelines and terms of service
before running large-scale downloads:
https://www.mediawiki.org/wiki/API:Etiquette

## License

MIT
