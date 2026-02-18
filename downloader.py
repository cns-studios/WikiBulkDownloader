import os
import re
import sys
import time
import threading
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed


ARTICLE_HTML_URL = "https://en.wikipedia.org/api/rest_v1/page/html/{title}"

HEADERS = {
    "User-Agent": "WikiDownloader/1.0 (https://github.com/wikidownloader; contact@example.com)",
    "Accept": "text/html",
}

MAX_RETRIES = 3
BACKOFF_BASE = 2


class RateLimiter:
    def __init__(self, max_per_second):
        self.min_interval = 1.0 / max_per_second
        self.lock = threading.Lock()
        self.last_request = 0.0

    def acquire(self):
        with self.lock:
            now = time.monotonic()
            elapsed = now - self.last_request
            if elapsed < self.min_interval:
                wait = self.min_interval - elapsed
                time.sleep(wait)
            self.last_request = time.monotonic()


class DownloadProgress:
    def __init__(self, target_bytes):
        self.target_bytes = target_bytes
        self.total_downloaded = 0
        self.article_count = 0
        self.failed = 0
        self.lock = threading.Lock()
        self.start_time = time.time()
        self.finished = False

    def add(self, size):
        with self.lock:
            self.total_downloaded += size
            self.article_count += 1

    def add_failure(self):
        with self.lock:
            self.failed += 1

    def is_complete(self):
        with self.lock:
            return self.total_downloaded >= self.target_bytes

    def get_stats(self):
        with self.lock:
            return (
                self.total_downloaded,
                self.target_bytes,
                self.article_count,
                self.failed,
                self.start_time,
            )


def format_bytes(num_bytes):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.2f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f} PB"


def print_progress(progress):
    downloaded, target, count, failed, start_time = progress.get_stats()
    elapsed = time.time() - start_time
    speed = downloaded / elapsed if elapsed > 0 else 0
    fraction = min(downloaded / target, 1.0) if target > 0 else 0
    filled = int(40 * fraction)
    bar = "#" * filled + "-" * (40 - filled)
    pct = fraction * 100

    remaining = target - downloaded
    if speed > 0:
        eta_secs = int(remaining / speed)
        eta_h = eta_secs // 3600
        eta_m = (eta_secs % 3600) // 60
        eta_s = eta_secs % 60
        eta_str = f"{eta_h:02d}:{eta_m:02d}:{eta_s:02d}"
    else:
        eta_str = "--:--:--"

    spd_str = format_bytes(speed) + "/s"

    line = (
        f"\r[{bar}] {pct:5.1f}%  "
        f"{format_bytes(downloaded)} / {format_bytes(target)}  "
        f"{count} articles  "
        f"{spd_str}  "
        f"ETA {eta_str}  "
        f"err:{failed}"
    )
    sys.stdout.write(line)
    sys.stdout.flush()


def progress_printer(progress):
    while not progress.finished:
        print_progress(progress)
        time.sleep(0.5)
    print_progress(progress)


def sanitize_filename(title):
    name = title.replace("/", "_").replace("\\", "_")
    name = re.sub(r'[<>:"|?*]', "_", name)
    if len(name) > 200:
        name = name[:200]
    return name + ".html"


def download_single(title, output_dir, session, rate_limiter, progress):
    if progress.is_complete():
        return

    filename = sanitize_filename(title)
    filepath = os.path.join(output_dir, filename)

    if os.path.exists(filepath):
        size = os.path.getsize(filepath)
        progress.add(size)
        return

    url = ARTICLE_HTML_URL.format(title=requests.utils.quote(title, safe=""))

    for attempt in range(MAX_RETRIES):
        if progress.is_complete():
            return

        rate_limiter.acquire()

        try:
            response = session.get(url, headers=HEADERS, timeout=30)

            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", BACKOFF_BASE ** (attempt + 1)))
                time.sleep(retry_after)
                continue

            response.raise_for_status()

        except requests.RequestException:
            if attempt < MAX_RETRIES - 1:
                time.sleep(BACKOFF_BASE ** (attempt + 1))
                continue
            progress.add_failure()
            return

        content = response.content
        with open(filepath, "wb") as f:
            f.write(content)

        progress.add(len(content))
        return

    progress.add_failure()


def download_articles(articles, output_dir, target_bytes, workers=5, rate_limit=10):
    progress = DownloadProgress(target_bytes)
    rate_limiter = RateLimiter(rate_limit)
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=workers,
        pool_maxsize=workers,
        max_retries=0,
    )
    session.mount("https://", adapter)

    printer_thread = threading.Thread(target=progress_printer, args=(progress,), daemon=True)
    printer_thread.start()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        for title, views in articles:
            if progress.is_complete():
                break
            future = executor.submit(
                download_single, title, output_dir, session, rate_limiter, progress
            )
            futures.append(future)

        for future in as_completed(futures):
            if progress.is_complete():
                executor.shutdown(wait=False, cancel_futures=True)
                break

    progress.finished = True
    time.sleep(0.6)
    print()
    print()

    downloaded, target, count, failed, start_time = progress.get_stats()
    elapsed = time.time() - start_time

    print("Download complete.")
    print(f"  Articles saved: {count}")
    print(f"  Total size: {format_bytes(downloaded)}")
    print(f"  Failed requests: {failed}")
    print(f"  Time elapsed: {int(elapsed // 60)}m {int(elapsed % 60)}s")
    print(f"  Location: {os.path.abspath(output_dir)}")

    if downloaded < target:
        shortfall = format_bytes(target - downloaded)
        print(f"  Warning: fell short of target by {shortfall} (ran out of articles)")

    session.close()
