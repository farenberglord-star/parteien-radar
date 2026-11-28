import sys, unittest, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import generate_cards as g, fetch_polls as f

P = lambda inst, d, **v: {"institute": inst, "date": d, "url": "u", "values": {k: v.get(k) for k in g.PARTIES}}


class Cards(unittest.TestCase):
    polls = [P("A", "2026-11-27", AfD=28.0), P("B", "2026-11-24", AfD=26.0), P("C", "2026-11-20", AfD=28.0), P("D", "2026-11-17", AfD=29.0), P("E", "2026-11-10", AfD=50.0)]

    def test_window_mean_and_shift(self):
        c = g.card(self.polls, "AfD", dt.date(2026, 11, 28), 7)
        self.assertEqual((c["n"], c["min"], c["max"], c["mean"]), (2, 26.0, 28.0, 27.0))
        self.assertEqual(c["mean_previous"], 28.5); self.assertEqual(c["shift_pp"], -1.5)  # E (10.11) вне обоих окон

    def test_null_is_not_zero_and_shift_needs_two(self):
        c = g.card([P("A", "2026-11-27", BSW=None), P("B", "2026-11-26", BSW=3.0), P("C", "2026-11-20", BSW=4.0)], "BSW", dt.date(2026, 11, 28), 7)
        self.assertEqual((c["n"], c["mean"]), (1, 3.0)); self.assertIsNone(c["shift_pp"])
        self.assertIn("н/д", g.md(c))

    def test_one_poll_per_institute_in_window(self):
        c = g.card([P("INSA", "2026-11-21", AfD=28.0), P("INSA", "2026-11-24", AfD=26.0), P("Forsa", "2026-11-25", AfD=28.0)], "AfD", dt.date(2026, 11, 28), 7)
        self.assertEqual((c["n"], c["mean"]), (2, 27.0))  # из двух INSA считается последний

    def test_markdown_format(self):
        t = g.md(g.card(self.polls, "AfD", dt.date(2026, 11, 28), 7))
        self.assertTrue(t.startswith("[AfD] | 7 дней\nОпросы: 26–28% (среднее 27% по 2 источникам)\nСдвиг: −1,5 п.п.\nИсточник:"))

    def test_dawum_parse_and_merge(self):
        db = {"Parliaments": {"0": {"Shortcut": "Bundestag"}, "1": {"Shortcut": "Bayern"}}, "Institutes": {"7": {"Name": "Forsa"}},
              "Parties": {"1": {"Shortcut": "CDU/CSU"}, "2": {"Shortcut": "AfD"}, "3": {"Shortcut": "Linke"}},
              "Surveys": {"10": {"Date": "2026-11-24", "Parliament_ID": "0", "Institute_ID": "7", "Results": {"1": 21, "2": 26, "3": 11}},
                          "11": {"Date": "2026-11-24", "Parliament_ID": "1", "Institute_ID": "7", "Results": {"2": 99}}}}
        new = f.bundestag_polls(db)
        self.assertEqual(len(new), 1); self.assertEqual(new[0]["values"]["CDU/CSU"], 21.0); self.assertIsNone(new[0]["values"]["BSW"])
        manual = [{"institute": "Forsa", "date": "2026-11-24", "values": {}}]
        self.assertEqual(f.merge(manual, new), manual, "ручная запись важнее выгрузки за тот же день")


if __name__ == "__main__":
    unittest.main()
