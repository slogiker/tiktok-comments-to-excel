import re
import unittest
from io import BytesIO
from unittest.mock import patch

from openpyxl import load_workbook

from apify_api import ExportError, fetch_comments
from app import create_app
from workbook import make_workbook

URL = "https://www.tiktok.com/@sample/video/9000000000000000000"
TOKEN = "apify_api_fake_token_for_tests"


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
        response = self.export(replies="on", order="likes")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Export-Rows"], "4")
        self.assertIn("tiktok-comments-demo.xlsx", response.headers["Content-Disposition"])
        book = load_workbook(BytesIO(response.data))
        self.assertEqual(book.sheetnames, ["Demo comments", "Summary"])
        self.assertEqual([row[0] for row in book.active.iter_rows(min_row=2, min_col=2, values_only=True)], [42, 17, 8, 2])
        self.assertEqual(book.active.auto_filter.ref, "A1:B5")
        self.assertEqual(book.active.freeze_panes, "A2")
        self.assertEqual(book["Summary"]["B3"].value, 4)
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
    def test_live_requires_full_tiktok_link_token_and_confirmation(self, fetch):
        for url, token, confirm in [("https://vm.tiktok.com/abc", TOKEN, "on"),
                                    (URL, "bad", "on"), (URL, TOKEN, "off")]:
            with self.subTest(url=url, confirm=confirm):
                self.assertEqual(self.export(mode="live", video=url, token=token, confirm=confirm).status_code, 400)
        fetch.assert_not_called()

    @patch("app.fetch_comments", return_value=[{"text": "Example", "digg_count": 0, "cid": "9000000000000000005"}])
    def test_valid_live_form_passes_arguments_and_downloads_selected_columns(self, fetch):
        response = self.export(mode="live", video=URL + "?tracking=1", token=TOKEN, confirm="on",
                               replies="on", columns=["cid", "likes"], limit="500", sheet="comments")
        fetch.assert_called_once_with(URL, 500, True, TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(TOKEN.encode(), response.data)
        book = load_workbook(BytesIO(response.data))
        self.assertEqual(book.sheetnames, ["Comments"])
        self.assertEqual(list(book.active.values), [("Likes", "Comment ID"), (0, "9000000000000000005")])

    @patch("app.fetch_comments", side_effect=ExportError("Apify rejected the token."))
    def test_live_error_can_be_shown_in_browser(self, fetch):
        response = self.export(mode="live", video=URL, token=TOKEN, confirm="on")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json["error"], "Apify rejected the token.")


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


class ActorTests(unittest.TestCase):
    @patch("apify_api.sleep")
    @patch("apify_api.api_request", side_effect=[{"data": {"id": "demoRun", "status": "RUNNING"}},
                                                {"data": {"status": "SUCCEEDED", "defaultDatasetId": "demoDataset"}},
                                                [{"cid": "1", "text": "Demo"}, {"cid": "2"}]])
    def test_actor_contract_posts_once_polls_and_limits_result(self, api, wait):
        self.assertEqual(fetch_comments(URL, 1, True, TOKEN), [{"cid": "1", "text": "Demo"}])
        start, poll, items = api.call_args_list
        self.assertEqual(start.args, ("actors/epctex~tiktok-comment-scraper/runs", TOKEN))
        self.assertEqual(start.kwargs["payload"], {"startUrls": [URL], "includeReplies": True, "maxItems": 1})
        self.assertEqual(start.kwargs["params"]["maxTotalChargeUsd"], "0.25")
        self.assertEqual(poll.args[0], "actor-runs/demoRun")
        self.assertEqual(items.args[0], "datasets/demoDataset/items")

    @patch("apify_api.api_request", return_value={"data": {"id": "demoRun", "status": "FAILED"}})
    def test_failed_run_not_retried(self, api):
        with self.assertRaisesRegex(ExportError, "failed.*demoRun"):
            fetch_comments(URL, 10, False, TOKEN)
        api.assert_called_once()


if __name__ == "__main__":
    unittest.main()
