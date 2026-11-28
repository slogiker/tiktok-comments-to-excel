import re
import unittest
from io import BytesIO
from unittest.mock import patch

from openpyxl import load_workbook

from tikwm import ExportError, fetch_comments
from app import create_app
from workbook import make_workbook

URL = "https://www.tiktok.com/@sample/video/9000000000000000000"



class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.base = "http://127.0.0.1"
        page = self.client.get("/", base_url=self.base).get_data(as_text=True)
        key = re.search(r'data-key="([^"]+)"', page).group(1)
        self.headers = {"X-Export-Key": key}

    def export(self, **overrides):
        form = {"mode": "demo", "columns": ["text", "likes"], "limit": "10", "sheet": "summary"}
        return self.client.post("/export", base_url=self.base, data=form | overrides, headers=self.headers)

    @patch("app.fetch_comments")
    def test_demo_downloads_a_real_sorted_workbook_without_network(self, fetch):
        response = self.export(order="likes")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Export-Rows"], "3")
        self.assertIn("tiktok-comments-demo.xlsx", response.headers["Content-Disposition"])
        book = load_workbook(BytesIO(response.data))
        self.assertEqual(book.sheetnames, ["Demo comments", "Summary"])
        self.assertEqual([row[0] for row in book.active.iter_rows(min_row=2, min_col=2, values_only=True)], [42, 17, 8])
        self.assertEqual(book.active.auto_filter.ref, "A1:B4")
        self.assertEqual(book.active.freeze_panes, "A2")
        self.assertEqual(book["Summary"]["B3"].value, 3)
        fetch.assert_not_called()

    def test_no_columns_and_out_of_range_limits_are_rejected(self):
        for data in ({"columns": []}, {"columns": ["unknown"]}, {"limit": "0"}, {"limit": "501"}):
            with self.subTest(data=data):
                self.assertEqual(self.export(**data).status_code, 400)

    def test_local_host_and_form_key_required(self):
        response = self.client.post("/export", base_url=self.base)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get("/", base_url="http://example.test").status_code, 400)

    @patch("app.fetch_comments")
    def test_live_requires_a_full_tiktok_link(self, fetch):
        for url in ("https://vm.tiktok.com/abc", "https://example.com/@sample/video/9000000000000000000"):
            with self.subTest(url=url):
                self.assertEqual(self.export(mode="live", video=url).status_code, 400)
        fetch.assert_not_called()

    @patch("app.fetch_comments", return_value=[{"text": "Example", "digg_count": 0, "cid": "9000000000000000005"}])
    def test_valid_live_form_passes_arguments_and_downloads_selected_columns(self, fetch):
        response = self.export(mode="live", video=URL + "?tracking=1",
                               columns=["cid", "likes"], limit="500", sheet="comments")
        fetch.assert_called_once_with(URL, 500)
        self.assertEqual(response.status_code, 200)

        book = load_workbook(BytesIO(response.data))
        self.assertEqual(book.sheetnames, ["Comments"])
        self.assertEqual(list(book.active.values), [("Likes", "Comment ID"), (0, "9000000000000000005")])

    @patch("app.fetch_comments", side_effect=ExportError("TikWM is rate-limiting requests."))
    def test_live_error_can_be_shown_in_browser(self, fetch):
        response = self.export(mode="live", video=URL)
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json["error"], "TikWM is rate-limiting requests.")


class WorkbookTests(unittest.TestCase):
    def test_untrusted_text_remains_text_and_invalid_xml_characters_are_removed(self):
        excel = make_workbook([{"text": "=1+1\x00\ufffe"}], {"text"}, summary=False, url=URL)
        cell = load_workbook(excel).active["A2"]
        self.assertEqual(cell.value, "=1+1")
        self.assertEqual(cell.data_type, "s")

    def test_empty_result_keeps_headers(self):
        excel = make_workbook([], {"text", "likes"}, summary=True, url=URL)
        self.assertEqual(list(load_workbook(excel).active.values), [("Comment text", "Likes")])

    def test_missing_selected_data_does_not_drop_comment_rows(self):
        excel = make_workbook([{"text": "Test"}], {"username"}, summary=False, url=URL)
        self.assertEqual(load_workbook(excel).active.max_row, 2)


class TikwmTests(unittest.TestCase):
    @patch("tikwm.sleep")
    @patch("tikwm.get_page", side_effect=[
        {"comments": [{"id": "1", "text": "Demo", "reply_total": 3}], "hasMore": True, "cursor": 1},
        {"comments": [{"id": "1"}, {"id": "2"}, {"id": "3"}], "hasMore": False},
    ])
    def test_pagination_deduplicates_and_respects_requested_count(self, request_page, wait):
        result = fetch_comments(URL, 2)
        self.assertEqual([r["cid"] for r in result], ["1", "2"])
        self.assertEqual(result[0]["reply_comment_total"], 3)
        self.assertEqual([call.args for call in request_page.call_args_list], [(URL, 2, 0), (URL, 1, 1)])

    @patch("tikwm.get_page", return_value={"comments": [], "hasMore": False})
    def test_no_comments_is_a_valid_result(self, request_page):
        self.assertEqual(fetch_comments(URL, 10), [])

    @patch("tikwm.get_page", return_value={"comments": [], "hasMore": True, "cursor": 0})
    def test_stuck_pagination_reports_error(self, request_page):
        with self.assertRaisesRegex(ExportError, "stopped paging"):
            fetch_comments(URL, 10)


if __name__ == "__main__":
    unittest.main()
