import unittest
from scripts.cloud_monitor import classify_status, format_report


class TestCloudMonitor(unittest.TestCase):
    def test_classify_status(self):
        self.assertEqual(classify_status("200"), "ok")
        self.assertEqual(classify_status("301"), "ok")
        self.assertEqual(classify_status("308"), "ok")
        self.assertEqual(classify_status("404"), "broken")
        self.assertEqual(classify_status("503"), "broken")
        self.assertEqual(classify_status("ERR:URLError"), "broken")

    def test_format_report_highlights_broken_urls(self):
        rows = [
            {
                "name": "AliveLedger",
                "archived": False,
                "homepage": "https://startup-finance-copilot.vercel.app",
                "http_status": "200",
                "description": "Founder runway snapshots",
                "open_issues_count": 3,
            },
            {
                "name": "Poperatio-OS",
                "archived": False,
                "homepage": "https://replit.com/@sss9869/Poperatio-OS",
                "http_status": "404",
                "description": "Ops tool",
                "open_issues_count": 2,
            },
            {
                "name": "OldRepo",
                "archived": True,
                "homepage": "",
                "http_status": "",
                "description": "",
                "open_issues_count": 0,
            },
        ]
        report = format_report(rows, "2026-12-30 23:00 UTC")
        self.assertIn("2** active, **1** archived", report)
        self.assertIn("1** broken/unreachable", report)
        self.assertIn("`Poperatio-OS`", report)
        self.assertIn("`404`", report)
        self.assertIn("Open issues + PRs total (GitHub counter)**: **5**", report)


if __name__ == "__main__":
    unittest.main()
