"""Run the TikTok-to-Excel form on the current computer only."""
import re
import secrets
import webbrowser
from threading import Lock, Timer

from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.serving import make_server

from apify_api import ExportError, MAX_CHARGE_USD, fetch_comments
from workbook import FIELDS, make_workbook

MAX_ROWS = 500
VIDEO = re.compile(r"https://(?:www\.|m\.)?tiktok\.com/(?P<path>@[A-Za-z0-9_.-]+/video/[0-9]{8,25})/?(?:[?#][^\s]*)?", re.I)
DEMO = [
    {"cid": "9000000000000000001", "text": "I tried this and it worked!", "digg_count": 42,
     "create_time": 1762502400, "reply_comment_total": 1, "comment_language": "en",
     "user": {"unique_id": "sample_alex"}},
    {"cid": "9000000000000000002", "text": "Could you show the next step?", "digg_count": 8,
     "create_time": 1762506000, "reply_comment_total": 0, "comment_language": "en",
     "user": {"unique_id": "sample_jo"}},
    {"cid": "9000000000000000003", "text": "Thanks for sharing!", "digg_count": 17,
     "create_time": 1762507200, "reply_comment_total": 0, "comment_language": "en",
     "user": {"unique_id": "sample_sam"}},
]
DEMO_REPLY = {"cid": "9000000000000000004", "reply_id": "9000000000000000001",
              "text": "Glad it helped!", "digg_count": 2, "create_time": 1762508400,
              "reply_comment_total": 0, "comment_language": "en", "user": {"unique_id": "sample_creator"}}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.update(TRUSTED_HOSTS=["127.0.0.1"], MAX_CONTENT_LENGTH=16384)
    csrf = secrets.token_urlsafe(32)
    live_lock = Lock()
    known_fields = {field[0] for field in FIELDS}

    @app.after_request
    def protect(response: Response) -> Response:
        response.headers.update({
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        })
        return response

    @app.get("/")
    def index() -> str:
        return render_template("index.html", fields=FIELDS, csrf=csrf, max_rows=MAX_ROWS,
                               max_charge=MAX_CHARGE_USD)

    @app.post("/export")
    def export() -> Response | tuple[Response, int]:
        if not secrets.compare_digest(request.headers.get("X-Export-Key", "").encode(), csrf.encode()):
            return jsonify(error="Refresh this page and try again."), 403
        form = request.form
        selected = set(form.getlist("columns"))
        if not selected or not selected <= known_fields:
            return jsonify(error="Choose at least one valid Excel column."), 400
        count = form.get("limit", "")
        if not re.fullmatch(r"[0-9]{1,3}", count) or not 1 <= int(count) <= MAX_ROWS:
            return jsonify(error=f"Enter a row limit between 1 and {MAX_ROWS}."), 400
        limit = int(count)
        demo = form.get("mode") == "demo"
        replies = form.get("replies") == "on"
        url = ""
        if demo:
            rows = (DEMO + ([DEMO_REPLY] if replies else []))[:limit]
        else:
            match = VIDEO.fullmatch(form.get("video", "").strip())
            if not match:
                return jsonify(error="Open the video on TikTok and copy the full video URL from the address bar (not the short share link)."), 400
            url = "https://www.tiktok.com/" + match.group("path")
            token = form.get("token", "").strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{12,250}", token):
                return jsonify(error="Paste your Apify API token from API & Integrations."), 400
            if form.get("confirm") != "on":
                return jsonify(error="Confirm the run charges before starting a live export."), 400
            if not live_lock.acquire(blocking=False):
                return jsonify(error="A live export is already running. Wait for it to finish."), 409
            try:
                rows = fetch_comments(url, limit, replies, token)
            except ExportError as exc:
                return jsonify(error=str(exc)), 502
            finally:
                live_lock.release()
        data = make_workbook(rows, selected, summary=form.get("sheet") == "summary", url=url,
                             demo=demo, sort_top=form.get("order") == "likes")
        if demo:
            filename = "tiktok-comments-demo.xlsx"
        else:
            filename = f"tiktok-comments-{url.rsplit('/', 1)[-1]}.xlsx"
        response = send_file(data, as_attachment=True, download_name=filename,
                             mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response.headers["X-Export-Rows"] = str(len(rows))
        response.headers["X-Export-Filename"] = filename
        return response

    return app


def main() -> None:
    with make_server("127.0.0.1", 0, create_app(), threaded=True) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Open {url} in your browser. Leave this window open until you finish.", flush=True)
        timer = Timer(0.5, webbrowser.open, args=(url,))
        timer.daemon = True
        timer.start()
        server.serve_forever()


if __name__ == "__main__":
    main()
