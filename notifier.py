"""Reddit unanswered technical Q&A notifier (read-only).

Design note (2027-01-01): configuration is read lazily via load_config() instead of at
import time. Reading os.environ at module level made this file impossible to import
without live Reddit credentials, so it could not be unit tested and crashed with a raw
KeyError instead of saying which variable was missing.
"""
import os
import sys
import time

import requests

SUBREDDITS = (
    "SaaS+startups+googlecloud+devops+mcp+AI_Agents+LocalLLaMA+mlops+CustomsBroker"
    "+supplychain+logistics+commercialrealestate+RealEstateTechnology+sustainability"
)
POLL_INTERVAL_SECONDS = 900  # 15 minutes (< 10 requests/hour)
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"

REQUIRED_ENV = ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_PASSWORD")


class ConfigError(RuntimeError):
    """Raised when required Reddit credentials are missing."""


def load_config() -> dict:
    """Read Reddit credentials, failing with a clear message naming what is missing."""
    missing = [k for k in REQUIRED_ENV if not os.getenv(k)]
    if missing:
        raise ConfigError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". Set them before running (see README)."
        )
    username = os.getenv("REDDIT_USERNAME", "i0j0")
    return {
        "client_id": os.environ["REDDIT_CLIENT_ID"],
        "client_secret": os.environ["REDDIT_CLIENT_SECRET"],
        "username": username,
        "password": os.environ["REDDIT_PASSWORD"],
        "user_agent": f"linux:reddit-unanswered-notifier:v1.0 (by /u/{username})",
    }


def get_oauth_token(cfg: dict) -> str:
    auth = requests.auth.HTTPBasicAuth(cfg["client_id"], cfg["client_secret"])
    data = {"grant_type": "password", "username": cfg["username"], "password": cfg["password"]}
    resp = requests.post(TOKEN_URL, auth=auth, data=data,
                         headers={"User-Agent": cfg["user_agent"]}, timeout=10)
    resp.raise_for_status()
    return resp.json()["access_token"]


def find_unanswered(children, seen_ids):
    """Return newly-seen, unlocked, zero-comment posts. Pure function: no I/O."""
    out = []
    for item in children or []:
        post = (item or {}).get("data") or {}
        post_id = post.get("id")
        if not post_id or post_id in seen_ids:
            continue
        seen_ids.add(post_id)
        if post.get("num_comments", 0) == 0 and not post.get("locked"):
            out.append(post)
    return out


def check_unanswered_threads(token: str, cfg: dict, seen_ids=None) -> list:
    seen_ids = seen_ids if seen_ids is not None else set()
    headers = {"Authorization": f"bearer {token}", "User-Agent": cfg["user_agent"]}
    url = f"https://oauth.reddit.com/r/{SUBREDDITS}/new?limit=25"
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    posts = find_unanswered(resp.json().get("data", {}).get("children", []), seen_ids)
    for post in posts:
        print(f"[UNANSWERED] r/{post['subreddit']}: {post['title']} -> "
              f"https://www.reddit.com{post['permalink']}")
    return posts


def main() -> int:
    try:
        cfg = load_config()
        bearer_token = get_oauth_token(cfg)
    except ConfigError as e:
        print(f"[CONFIG ERROR] {e}", file=sys.stderr)
        return 2
    seen_ids = set()
    while True:
        try:
            check_unanswered_threads(bearer_token, cfg, seen_ids)
        except requests.RequestException as e:
            print(f"[POLL ERROR] {e}", file=sys.stderr)
        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
