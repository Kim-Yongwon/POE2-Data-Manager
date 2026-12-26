"""Check the publisher's Steam announcements for league and patch review signals."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


APP_ID = 2694490
NEWS_URL = (
    "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
    "?appid=2694490&count=30&maxlength=1&feeds=steam_community_announcements"
)
STATUS_PATH = Path("data/league-news-status.json")
RELEVANT_TITLE = re.compile(
    r"\b(leagues?|season|migration|conquerors of wraeclast|patch notes|hotfix"
    r"|\d+\.\d+\.\d+[a-z]?)\b",
    re.IGNORECASE,
)


def publication_time(timestamp):
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def publisher_post(row):
    if row["feedname"] != "steam_community_announcements":
        return False
    link = urlsplit(row["url"])
    paths = {
        "steamcommunity.com": (f"/games/{APP_ID}/announcements/", f"/ogg/{APP_ID}/announcements/"),
        "store.steampowered.com": (f"/news/app/{APP_ID}/",),
    }
    return link.scheme in ("http", "https") and link.path.startswith(paths.get(link.hostname, ()))


def parse_news(payload):
    news = payload["appnews"]
    if str(news["appid"]) != str(APP_ID) or not isinstance(news["newsitems"], list):
        raise ValueError("Unexpected Steam News response")
    posts = [row for row in news["newsitems"] if publisher_post(row)]
    if not posts:
        raise ValueError("No publisher announcements")
    published = {str(row["gid"]): publication_time(row["date"]) for row in posts}
    relevant = [
        {"id": str(row["gid"]), "published_at": published[str(row["gid"])],
         "title": row["title"], "url": row["url"]}
        for row in posts if RELEVANT_TITLE.search(row["title"])
    ]
    return {
        "oldest_published_at": min(published.values()),
        "announcements": sorted(relevant, key=lambda row: (row["published_at"], row["id"]), reverse=True),
    }


def check_news(previous, now):
    checked_at = now.isoformat()
    report = {**previous, "schema_version": 1, "checked_at": checked_at, "source_url": NEWS_URL}
    report.pop("http_status", None)
    report.pop("error_reason", None)
    try:
        request = Request(NEWS_URL, headers={"User-Agent": "POE2-Data-Manager"})
        with urlopen(request, timeout=18) as response:
            raw = response.read(512001)
        if len(raw) > 512000:
            raise ValueError("Steam News response exceeds the expected limit")
        news = parse_news(json.loads(raw))
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, OverflowError, OSError) as err:
        report.update(status="UNAVAILABLE", error_type=type(err).__name__)
        if type(err) is ValueError:
            report["error_reason"] = str(err)
        if hasattr(err, "code"):
            report["http_status"] = err.code
        return report
    return {
        "schema_version": 1,
        "status": "CHECKED",
        "source_url": NEWS_URL,
        "checked_at": checked_at,
        "last_success_at": checked_at,
        **news,
    }


if __name__ == "__main__":
    previous = json.loads(STATUS_PATH.read_text()) if STATUS_PATH.exists() else {}
    report = check_news(previous, datetime.now(timezone.utc))
    upstream = json.loads(Path("data/upstream-versions.json").read_text())
    report["client_patch_at_check"] = upstream["CDN"]["patch"]
    STATUS_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("LEAGUE_NEWS", json.dumps({
        key: report.get(key) for key in ("status", "checked_at", "last_success_at", "error_type", "error_reason", "http_status")
    } | {"announcements": len(report.get("announcements", []))}))
