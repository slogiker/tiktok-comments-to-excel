"""Read public, top-level comments without an account or API token."""
import json
import subprocess
from time import monotonic, sleep

ENDPOINT = "https://www.tikwm.com/api/comment/list"
PAGE_SIZE = 20


class ExportError(Exception):
    """An error that can be shown directly in the form."""


def get_page(url: str, count: int, cursor: int) -> dict:
    args = ["curl", "--disable", "--silent", "--proto", "=https", "--max-time", "12",
            "--max-filesize", "2000000", "--get", "--data-urlencode", f"url={url}",
            "--data", f"count={count}&cursor={cursor}", "--write-out", "\n%{http_code}", ENDPOINT]
    try:
        result = subprocess.run(args, capture_output=True, timeout=15, check=False)
    except FileNotFoundError:
        raise ExportError("Live exports need curl. Install it and try again.") from None
    except (OSError, subprocess.TimeoutExpired):
        raise ExportError("Could not reach TikWM. Try again later.") from None
    body, _, status = result.stdout.rpartition(b"\n")
    if result.returncode == 63 or len(body) > 2_000_000:
        raise ExportError("TikWM returned too much data. Try a lower row limit.")
    if result.returncode:
        raise ExportError("Could not reach TikWM. Try again later.")
    if status == b"429":
        raise ExportError("TikWM is rate-limiting requests. Wait a moment and try again.")
    if status != b"200":
        if len(status) == 3 and status.isdigit():
            raise ExportError(f"TikWM returned HTTP {status.decode()}. Try again later.")
        raise ExportError("TikWM returned an unexpected HTTP response.")
    try:
        envelope = json.loads(body)
    except ValueError:
        raise ExportError("Could not read a response from TikWM. Try again later.") from None
    if not isinstance(envelope, dict) or envelope.get("code") != 0:
        raise ExportError("TikWM could not retrieve comments. Check that the video is public or try again later.")
    data = envelope.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("comments"), list):
        raise ExportError("TikWM returned an unexpected comment format.")
    return data


def fetch_comments(url: str, limit: int) -> list[dict]:
    rows: list[dict] = []
    seen: set[str] = set()
    cursor = 0
    deadline = monotonic() + 75
    for _ in range(35):
        if monotonic() > deadline:
            break
        data = get_page(url, min(PAGE_SIZE, limit - len(rows)), cursor)
        for item in data["comments"]:
            if not isinstance(item, dict) or not item.get("id"):
                raise ExportError("TikWM returned a comment without an ID.")
            comment_id = str(item["id"])
            if comment_id in seen:
                continue
            seen.add(comment_id)
            rows.append({"cid": comment_id, "text": item.get("text"),
                         "user": item.get("user"), "digg_count": item.get("digg_count"),
                         "create_time": item.get("create_time"),
                         "reply_comment_total": item.get("reply_total")})
            if len(rows) == limit:
                return rows
        if data.get("hasMore") in (False, 0):
            return rows
        next_cursor = data.get("cursor")
        if type(next_cursor) is not int or next_cursor <= cursor:
            raise ExportError("TikWM stopped paging before the export finished. Try a lower row limit.")
        cursor = next_cursor
        sleep(1.1)
    raise ExportError("The export took too long. Try a lower row limit.")
