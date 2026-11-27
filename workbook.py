"""Convert untrusted comment data to a filterable Excel workbook."""
from datetime import datetime, timezone
from io import BytesIO
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# key, label, width, selected by default
FIELDS = (
    ("text", "Comment text", 62, True),
    ("username", "Username", 23, False),
    ("likes", "Likes", 12, True),
    ("posted", "Posted (UTC)", 23, True),
    ("replies", "Reply count", 16, True),
    ("language", "Language", 14, False),
    ("cid", "Comment ID", 25, False),
    ("reply_id", "Reply reference", 25, False),
    ("video", "Video URL", 48, False),
)


def number(value: object) -> int | None:
    try:
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return None
        result = int(value)
        return result if 0 <= result < 10**15 else None
    except ValueError:
        return None


def normalize(row: dict, url: str) -> dict:
    user = row.get("user")
    posted = number(row.get("create_time"))
    try:
        date = (datetime.fromtimestamp(posted, timezone.utc).replace(tzinfo=None)
                if posted is not None else None)
    except (OverflowError, OSError, ValueError):
        date = None
    return {
        "text": row.get("text"), "username": user.get("unique_id") if isinstance(user, dict) else None,
        "likes": number(row.get("digg_count")), "posted": date,
        "replies": number(row.get("reply_comment_total")), "language": row.get("comment_language"),
        "cid": str(row["cid"]) if row.get("cid") is not None else None,
        "reply_id": str(row["reply_id"]) if row.get("reply_id") not in (None, 0, "0") else None,
        "video": url,
    }


def add_row(sheet: Worksheet, values: list) -> None:
    i = sheet.max_row + 1 if sheet["A1"].value is not None else 1
    if all(value is None for value in values):
        sheet.cell(i, 1, "")
    for j, value in enumerate(values, 1):
        if value is None:
            continue
        if isinstance(value, (int, datetime)):
            cell = sheet.cell(i, j, value)
            if isinstance(value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm:ss"
        else:
            text = re.sub(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]", "", str(value))
            cell = sheet.cell(i, j, text[:32767])
            cell.data_type = "s"  # Even strings starting with '=' are text, not formulas.
            cell.alignment = Alignment(wrap_text=True, vertical="top")


def style(sheet: Worksheet, widths: list[int]) -> None:
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="135149")
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"


def make_workbook(raw: list[dict], selected: set[str], *, summary: bool, url: str,
                  demo: bool = False, sort_top: bool = False) -> BytesIO:
    rows = [normalize(row, url) for row in raw]
    if sort_top:
        rows.sort(key=lambda row: row["likes"] if row["likes"] is not None else -1, reverse=True)
    book = Workbook()
    comments = book.active
    comments.title = "Demo comments" if demo else "Comments"
    columns = [field for field in FIELDS if field[0] in selected]
    add_row(comments, [field[1] for field in columns])
    for row in rows:
        add_row(comments, [row[field[0]] for field in columns])
    style(comments, [field[2] for field in columns])
    comments.auto_filter.ref = comments.dimensions
    if summary:
        sheet = book.create_sheet("Summary")
        likes = [row["likes"] for row in rows if row["likes"] is not None]
        data = [["Metric", "Value"], ["Source", "Fictional demo data" if demo else url],
                ["Exported rows (comments and any replies)", len(rows)]]
        if "likes" in selected:
            data += [["Total likes on exported rows", sum(likes) if likes else None],
                     ["Most likes on one row", max(likes) if likes else None]]
        for row in data:
            add_row(sheet, row)
        style(sheet, [46, 66])
    output = BytesIO()
    book.save(output)
    output.seek(0)
    return output
