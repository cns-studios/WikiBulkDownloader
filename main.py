import argparse
import sys
import os
from pageviews import fetch_top_articles
from downloader import download_articles


def parse_size(size_str):
    size_str = size_str.strip().upper()
    multipliers = {
        "K": 1024,
        "M": 1024 ** 2,
        "G": 1024 ** 3,
        "T": 1024 ** 4,
    }
    if size_str[-1] in multipliers:
        try:
            number = float(size_str[:-1])
        except ValueError:
            print(f"Invalid size format: {size_str}")
            sys.exit(1)
        return int(number * multipliers[size_str[-1]])
    try:
        return int(size_str)
    except ValueError:
        print(f"Invalid size format: {size_str}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Download top Wikipedia articles by pageviews."
    )
    parser.add_argument(
        "--size",
        required=True,
        help="Target download size (e.g. 500M, 10G, 1T)",
    )
    parser.add_argument(
        "--output",
        default="wiki_articles",
        help="Output directory for downloaded articles (default: wiki_articles)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Number of past days to aggregate pageviews from (default: 30)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=5,
        help="Number of concurrent download threads (default: 5)",
    )
    parser.add_argument(
        "--rate-limit",
        type=int,
        default=10,
        help="Maximum requests per second across all threads (default: 10)",
    )
    args = parser.parse_args()

    target_bytes = parse_size(args.size)
    output_dir = args.output

    os.makedirs(output_dir, exist_ok=True)

    print(f"Target size: {target_bytes / (1024 ** 3):.2f} GB")
    print(f"Output directory: {output_dir}")
    print(f"Workers: {args.workers}")
    print(f"Rate limit: {args.rate_limit} req/s")
    print(f"Aggregating pageviews over {args.days} days...")
    print()

    articles = fetch_top_articles(days=args.days)
    if not articles:
        print("Failed to fetch article list.")
        sys.exit(1)

    print(f"Found {len(articles)} unique articles ranked by views.")
    print()

    download_articles(
        articles,
        output_dir,
        target_bytes,
        workers=args.workers,
        rate_limit=args.rate_limit,
    )


if __name__ == "__main__":
    main()
