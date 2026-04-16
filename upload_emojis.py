import os
import json
import time
import sys
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("SL_SLACK_TOKEN")
COOKIE = os.getenv("SL_SLACK_COOKIE")

EMOJIS_DIR = Path("the-great-emoji-sanctuary")
MANIFEST_PATH = EMOJIS_DIR / "manifest.json"

UPLOAD_URL = "https://slack.com/api/emoji.add"


def make_headers(token, cookie):
    cookie_val = cookie if cookie.startswith("d=") else f"d={cookie}"
    return {
        "Authorization": f"Bearer {token}",
        "Cookie": cookie_val,
    }


def upload_emoji(name, filepath, headers):
    ext = filepath.suffix.lstrip(".")
    mime = "image/gif" if ext == "gif" else "image/png"

    with open(filepath, "rb") as f:
        resp = requests.post(
            UPLOAD_URL,
            headers=headers,
            data={"token": headers["Authorization"].split("Bearer ")[1], "name": name, "mode": "data"},
            files={"image": (filepath.name, f, mime)},
            timeout=30,
        )

    resp.raise_for_status()
    data = resp.json()

    if data.get("ok"):
        return "ok", None
    else:
        return "fail", data.get("error", "unknown")


def upload_single(name):
    """Test upload a single emoji by name."""
    if not TOKEN or not COOKIE:
        raise SystemExit("Missing SLACK token/cookie in .env")

    manifest = json.loads(MANIFEST_PATH.read_text())
    emojis = manifest["emojis"]

    if name not in emojis:
        raise SystemExit(f":{name}: not found in manifest")

    entry = emojis[name]
    if not entry["file"]:
        raise SystemExit(f":{name}: has no downloaded file")

    filepath = EMOJIS_DIR / entry["file"]
    if not filepath.exists():
        raise SystemExit(f"File not found: {filepath}")

    headers = make_headers(TOKEN, COOKIE)
    print(f"Uploading :{name}: ({entry['file']})...")
    status, error = upload_emoji(name, filepath, headers)

    if status == "ok":
        print(f"  SUCCESS — :{name}: uploaded!")
    else:
        print(f"  FAILED  — {error}")


def upload_all():
    """Upload all emojis from the manifest to the new workspace."""
    if not TOKEN or not COOKIE:
        raise SystemExit("Missing SLACK token/cookie in .env")

    manifest = json.loads(MANIFEST_PATH.read_text())
    emojis = manifest["emojis"]
    aliases = manifest["aliases"]

    headers = make_headers(TOKEN, COOKIE)
    total = len([v for v in emojis.values() if v["file"]])

    print(f"Uploading {total} emojis to new workspace...\n")

    results = {"ok": 0, "skipped": 0, "failed": []}
    i = 0

    for name, entry in emojis.items():
        if not entry["file"]:
            continue

        i += 1
        filepath = EMOJIS_DIR / entry["file"]

        if not filepath.exists():
            print(f"[{i}/{total}] MISSING  :{name}:")
            results["failed"].append({"name": name, "error": "file missing"})
            continue

        status, error = upload_emoji(name, filepath, headers)

        if status == "ok":
            results["ok"] += 1
            print(f"[{i}/{total}] OK       :{name}:")
        elif error == "error_name_taken":
            results["skipped"] += 1
            print(f"[{i}/{total}] EXISTS   :{name}: (already in new workspace)")
        else:
            results["failed"].append({"name": name, "error": error})
            print(f"[{i}/{total}] FAIL     :{name}: — {error}")

        time.sleep(0.3)  # rate limit buffer

    # Save failed list for retry
    if results["failed"]:
        failed_path = EMOJIS_DIR / "failed_uploads.json"
        failed_path.write_text(json.dumps(results["failed"], indent=2))
        print(f"\nFailed list saved to {failed_path}")

    print(f"\n--- Summary ---")
    print(f"  Uploaded : {results['ok']}")
    print(f"  Skipped  : {results['skipped']} (already existed)")
    print(f"  Failed   : {len(results['failed'])}")
    print(f"  Aliases  : {len(aliases)} (upload aliases after all emojis are done)")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--test":
        upload_single(sys.argv[2])
    else:
        upload_all()
