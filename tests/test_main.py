import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main as cm  # noqa: E402

BEFORE = {"captured_at": "t0", "items": {
    "A": {"id": "A", "name": "Alpha", "price": 100.0, "currency": "JPY",
          "in_stock": True, "reviews": 10, "rating": 4.0},
    "B": {"id": "B", "name": "Beta", "price": 200.0, "currency": "JPY",
          "in_stock": True, "reviews": 5, "rating": 4.0},
    "C": {"id": "C", "name": "Gamma", "price": 300.0, "currency": "JPY",
          "in_stock": False, "reviews": 1, "rating": 4.0},
}}
AFTER = {"captured_at": "t1", "items": {
    "A": {"id": "A", "name": "Alpha", "price": 80.0, "currency": "JPY",
          "in_stock": False, "reviews": 15, "rating": 4.0},
    "C": {"id": "C", "name": "Gamma", "price": 300.0, "currency": "JPY",
          "in_stock": True, "reviews": 1, "rating": 4.0},
    "D": {"id": "D", "name": "Delta", "price": 400.0, "currency": "JPY",
          "in_stock": True, "reviews": 0, "rating": 0.0},
}}


class TestDiff(unittest.TestCase):
    def setUp(self):
        self.diff = cm.diff_snapshots(BEFORE, AFTER, threshold_pct=10.0)

    def test_price_down_and_pct(self):
        self.assertEqual(len(self.diff["price_down"]), 1)
        self.assertEqual(self.diff["price_down"][0]["pct"], -20.0)

    def test_new_and_removed(self):
        self.assertEqual([i["id"] for i in self.diff["new"]], ["D"])
        self.assertEqual([i["id"] for i in self.diff["removed"]], ["B"])

    def test_stock_out_and_restock(self):
        self.assertEqual([i["id"] for i in self.diff["stock_out"]], ["A"])
        self.assertEqual([i["id"] for i in self.diff["restocked"]], ["C"])

    def test_review_change(self):
        self.assertEqual(self.diff["review_changes"][0]["delta"], 5)

    def test_alerts_threshold_stockout_removed(self):
        text = "\n".join(self.diff["alerts"])
        self.assertIn("-20.0%", text)
        self.assertIn("在庫切れ", text)
        self.assertIn("掲載消滅", text)

    def test_small_change_below_threshold_no_alert(self):
        after = json.loads(json.dumps(AFTER))
        after["items"]["A"]["price"] = 95.0
        after["items"]["A"]["in_stock"] = True
        diff = cm.diff_snapshots(BEFORE, after, threshold_pct=10.0)
        self.assertFalse(any("価格変動" in a for a in diff["alerts"]))


class TestLoadAndRender(unittest.TestCase):
    def test_load_list_and_dict_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "list.json"
            p1.write_text(json.dumps([{"id": "X", "name": "X", "price": 10}]), encoding="utf-8")
            p2 = Path(tmp) / "dict.json"
            p2.write_text(json.dumps({"captured_at": "now", "items": [
                {"name": "NoId", "price": "20", "stock": 0, "reviews": "3"}]}), encoding="utf-8")
            s1, s2 = cm.load_snapshot(p1), cm.load_snapshot(p2)
            self.assertIn("X", s1["items"])
            self.assertEqual(s2["captured_at"], "now")
            self.assertEqual(s2["items"]["NoId"]["price"], 20.0)
            self.assertIs(s2["items"]["NoId"]["in_stock"], False)

    def test_render_contains_sections(self):
        diff = cm.diff_snapshots(BEFORE, AFTER, 10.0)
        report = cm.render_report(BEFORE, AFTER, diff, 10.0)
        for heading in ["サマリー", "アラート", "値下げ", "新規掲載", "掲載消滅", "在庫切れ"]:
            self.assertIn(heading, report)
        self.assertIn("架空", report)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = Path(tmp) / "before.json"
            after = Path(tmp) / "after.json"
            out = Path(tmp) / "report.md"
            before.write_text(json.dumps({"captured_at": "t0", "items": [
                {"id": "A", "name": "Alpha", "price": 100, "in_stock": True, "reviews": 1}]}),
                encoding="utf-8")
            after.write_text(json.dumps({"captured_at": "t1", "items": [
                {"id": "A", "name": "Alpha", "price": 120, "in_stock": True, "reviews": 2}]}),
                encoding="utf-8")
            rc = cm.main(["--before", str(before), "--after", str(after), "--out", str(out)])
            self.assertEqual(rc, 0)
            self.assertIn("+20.0%", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
