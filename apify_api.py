"""Minimal Apify REST client. Starting a potentially billable run is never retried."""
import json
import re
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://api.apify.com/v2"
ACTOR = "epctex~tiktok-comment-scraper"
RUN_TIMEOUT = 120
MAX_CHARGE_USD = "0.25"


class ExportError(Exception):
    """A user-facing error that does not contain credentials or API response bodies."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_request(path: str, token: str, *, params: dict | None = None,
                payload: dict | None = None) -> dict | list:
    url = f"{API}/{path}"
    if params:
        url += "?" + urlencode(params)
    req = Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Authorization": f"Bearer {token}", "Accept": "application/json",
                           "Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=25) as response:
            body = response.read(24 * 1024 * 1024 + 1)
        if len(body) > 24 * 1024 * 1024:
            raise ExportError("The response was too large. Try a lower comment limit.")
        return json.loads(body)
    except HTTPError as exc:
        messages = {
            401: "Apify rejected the token. Copy a fresh one from API & Integrations.",
            402: "Check your Apify plan and available credits.",
            403: "Apify denied access. Check your token permissions and account settings.",
            429: "Apify is rate-limiting requests. Check your runs before trying again.",
        }
        message = messages.get(exc.code, f"Apify returned HTTP {exc.code}.")
        if payload is not None and exc.code >= 500:
            message += " Check Apify Console before trying again; a run may have started."
        raise ExportError(message) from None
    except (OSError, URLError, ValueError):
        message = "Could not read a response from Apify."
        if payload is not None:
            message += " Check Apify Console before trying again; a run may have started."
        raise ExportError(message) from None


def run_data(response: dict | list) -> dict:
    if isinstance(response, dict) and isinstance(response.get("data"), dict):
        return response["data"]
    raise ExportError("Apify returned an unexpected run response.")


def resource_id(value: object) -> str:
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        return value
    raise ExportError("Apify did not return a usable run or dataset ID.")


def fetch_comments(url: str, limit: int, include_replies: bool, token: str) -> list[dict]:
    started = monotonic()
    run = run_data(api_request(f"actors/{ACTOR}/runs", token,
                               params={"timeout": RUN_TIMEOUT, "maxTotalChargeUsd": MAX_CHARGE_USD,
                                       "restartOnError": "false"},
                               payload={"startUrls": [url], "maxItems": limit,
                                        "includeReplies": include_replies}))
    run_id = resource_id(run.get("id"))
    try:
        while run.get("status") in {"READY", "RUNNING"} and monotonic() - started < RUN_TIMEOUT + 15:
            sleep(0.5)
            run = run_data(api_request(f"actor-runs/{run_id}", token, params={"waitForFinish": 15}))
        status = run.get("status")
        if status != "SUCCEEDED":
            description = {"FAILED": "failed", "TIMED-OUT": "timed out", "ABORTED": "was stopped"}
            raise ExportError(f"The run {description.get(status, 'did not finish in time')}.")
        dataset = resource_id(run.get("defaultDatasetId"))
        result = api_request(f"datasets/{dataset}/items", token,
                             params={"format": "json", "limit": limit, "clean": "true"})
        if not isinstance(result, list):
            raise ExportError("Apify returned an unexpected dataset format.")
        rows = [r for r in result if isinstance(r, dict) and (r.get("cid") or "text" in r)
                and not r.get("noResults")]
        if result and not rows and not all(isinstance(r, dict) and r.get("noResults") for r in result):
            raise ExportError("No recognizable comments were returned. Check the run in Apify Console.")
        return rows[:limit]
    except ExportError as exc:
        raise ExportError(f"{exc} Apify run ID: {run_id}. Check it in Apify Console before retrying.") from None
