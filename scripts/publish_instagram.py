#!/usr/bin/env python3
"""Publish the next unposted Instagram Reel from queue/ to @daily.idea8 via Meta Graph API v21.0."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE_DIR = os.path.join(REPO_ROOT, "queue")
POSTED_FILE = os.path.join(REPO_ROOT, "posted.json")

GRAPH_API_VERSION = os.environ.get("IG_GRAPH_VERSION", "v21.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "sina45001-stack/daily-idea8-reels")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")
IST = timezone(timedelta(hours=5, minutes=30))


def load_posted() -> dict:
    if not os.path.exists(POSTED_FILE):
        return {"posted": []}
    with open(POSTED_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_posted(data: dict):
    with open(POSTED_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def find_next_reel(posted_ids: set[str]):
    if not os.path.isdir(QUEUE_DIR):
        return None
    for name in sorted(os.listdir(QUEUE_DIR)):
        if name == "specs" or name.startswith("."):
            continue
        folder = os.path.join(QUEUE_DIR, name)
        if not os.path.isdir(folder) or name in posted_ids:
            continue
        mp4 = os.path.join(folder, "reel.mp4")
        cap = os.path.join(folder, "caption.txt")
        if os.path.exists(mp4) and os.path.exists(cap):
            cov = os.path.join(folder, "cover.jpg")
            return {
                "id": name,
                "folder": folder,
                "mp4_rel": f"queue/{name}/reel.mp4",
                "cover_rel": f"queue/{name}/cover.jpg" if os.path.exists(cov) else None,
                "caption": open(cap, "r", encoding="utf-8").read().strip(),
            }
    return None


def raw_url(rel_path: str) -> str:
    return f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/{urllib.parse.quote(rel_path)}"


def graph_post(endpoint: str, params: dict) -> dict:
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Graph API POST {endpoint} failed ({e.code}): {body}") from e


def graph_get(endpoint: str, params: dict) -> dict:
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}?{qs}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Graph API GET {endpoint} failed ({e.code}): {body}") from e


def main():
    dry_run = "--dry-run" in sys.argv or os.environ.get("DRY_RUN", "").lower() == "true"
    posted = load_posted()
    posted_ids = {item["id"] for item in posted.get("posted", [])}

    item = find_next_reel(posted_ids)
    if not item:
        print("No unposted Reel ready in queue/. Add a rendered Reel folder or spec to queue/specs/.")
        return 0

    video_url = raw_url(item["mp4_rel"])
    cover_url = raw_url(item["cover_rel"]) if item["cover_rel"] else None
    print(f"Next Reel: {item['id']}")
    print(f"Video URL: {video_url}")
    if cover_url:
        print(f"Cover URL: {cover_url}")

    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    ig_token = os.environ.get("IG_ACCESS_TOKEN", "").strip()

    if dry_run:
        print("DRY RUN complete — skipping Instagram API call.")
        return 0

    if not ig_user_id or not ig_token:
        print(
            "::warning::IG_USER_ID or IG_ACCESS_TOKEN secret is not set yet. "
            "Add both in GitHub Repo -> Settings -> Secrets and variables -> Actions to enable auto-posting."
        )
        return 0

    # Step 1: Create REELS media container
    create_params = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": item["caption"],
        "share_to_feed": "true",
        "access_token": ig_token,
    }
    if cover_url:
        create_params["cover_url"] = cover_url

    print("Creating Instagram Reels container...")
    created = graph_post(f"{ig_user_id}/media", create_params)
    creation_id = created.get("id")
    if not creation_id:
        raise RuntimeError(f"Container creation returned no id: {created}")
    print(f"Container ID: {creation_id}")

    # Step 2: Poll until Meta finishes processing the video
    for attempt in range(1, 37):  # up to ~6 minutes
        status_resp = graph_get(creation_id, {"fields": "status_code,status", "access_token": ig_token})
        code = status_resp.get("status_code", "UNKNOWN")
        print(f"  poll {attempt}: status_code={code} ({status_resp.get('status', '')})")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Meta container processing failed: {status_resp}")
        time.sleep(10)
    else:
        raise TimeoutError("Timed out waiting for Instagram Reels container to finish processing.")

    # Step 3: Publish Reel live!
    print("Publishing Reel to @daily.idea8...")
    pub = graph_post(f"{ig_user_id}/media_publish", {"creation_id": creation_id, "access_token": ig_token})
    media_id = pub.get("id")
    permalink = None
    try:
        info = graph_get(media_id, {"fields": "permalink", "access_token": ig_token})
        permalink = info.get("permalink")
    except Exception as e:
        print(f"  (Could not fetch permalink: {e})")

    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc.astimezone(IST)
    record = {
        "id": item["id"],
        "media_id": media_id,
        "permalink": permalink,
        "video_url": video_url,
        "posted_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "posted_at_ist": now_ist.strftime("%Y-%m-%d %H:%M IST"),
    }
    posted.setdefault("posted", []).append(record)
    save_posted(posted)
    print(f"PUBLISHED! media_id={media_id} permalink={permalink}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
