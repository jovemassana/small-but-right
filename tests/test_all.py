"""python -m unittest discover tests   (no AI, no account)"""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import exam, form, rules

SENT = "2026-06-15"
MEAL = {"kind": "meal", "day": "2026-06-01", "currency": "EUR", "receipt": True, "people": 2, "customer": None, "alcohol": None, "tip": None, "amount": 50}


def pay(*expenses, yes=None):
    return rules.decide({"sent": SENT, "expenses": [{**MEAL, **e} for e in expenses], "manager_yes": yes})


class Rules(unittest.TestCase):
    def test_policy_line_by_line(self):
        self.assertEqual(pay({}), {"pay": 50})
        self.assertEqual(pay({"day": "2026-04-16"}), {"pay": 50})                              # 60 days
        self.assertEqual(pay({"day": "2026-04-15"}), {"pay": 0})                               # 61 days
        self.assertEqual(pay({"receipt": False}), {"pay": 0})
        self.assertEqual(pay({"receipt": False, "amount": 25}), {"pay": 25})
        self.assertEqual(pay({"amount": 100}), {"pay": 60})
        self.assertEqual(pay({"amount": 100, "customer": True}), {"pay": 90})
        self.assertEqual(pay({"amount": 60, "alcohol": 12, "tip": 8}), {"pay": 44})             # food 40, tip up to 4
        self.assertEqual(pay({"kind": "car", "km": 100, "commute": False}), {"pay": 26})
        self.assertEqual(pay({"kind": "car", "km": 100, "commute": True}), {"pay": 0})
        for time, euros in (("20:59", 20), ("21:00", 40), ("06:59", 40), ("07:00", 20)):
            self.assertEqual(pay({"kind": "taxi", "amount": 40, "time": time}), {"pay": euros})
        self.assertEqual(pay({"kind": "hotel", "nights": 2, "city": "Paris", "amount": 400, "breakfast": 40}), {"pay": 390})
        self.assertEqual(pay({"kind": "hotel", "nights": 2, "city": "Porto", "amount": 400, "breakfast": 40}), {"pay": 290})
        self.assertEqual(pay({"currency": "GBP", "amount": 20}), {"pay": 23})

    def test_more_than_500(self):
        big = {"kind": "hotel", "nights": 4, "city": "Porto", "amount": 520}
        self.assertEqual(pay(big, yes=True), {"pay": 520})
        self.assertEqual(pay(big, yes=False), {"pay": 0})
        self.assertEqual(pay(big), {"ask": ["yes of the manager"]})

    def test_asks_only_when_it_matters(self):
        self.assertIn("ask", pay({"receipt": None}))
        self.assertEqual(pay({"receipt": None, "amount": 20}), {"pay": 20})
        self.assertIn("ask", pay({"people": None}))
        self.assertEqual(pay({"people": None, "receipt": False}), {"pay": 0})


class Form(unittest.TestCase):
    TEXT = "Dinner for 2 on 1 June, 50.00 euros, receipt attached."
    GOOD = {"manager_yes": [None, ""], "expenses": [{"kind": "meal", "day": ["2026-06-01", "1 June"], "amount": [50, "50.00 euros"], "currency": ["EUR", "euros"],
            "receipt": [True, "receipt attached"], "people": [2, "Dinner for 2"], "customer": [None, ""], "alcohol": [None, ""], "tip": [None, ""]}]}

    def wrong(self, **answers):
        return form.check({**self.GOOD, "expenses": [{**self.GOOD["expenses"][0], **answers}]}, self.TEXT, SENT)[1]

    def test_good_form(self):
        self.assertEqual(self.wrong(), [])

    def test_invented_answers_are_caught(self):
        self.assertTrue(self.wrong(customer=[True, "with a customer"]))   # words that are not there
        self.assertTrue(self.wrong(amount=[55, "50.00 euros"]))           # a number that is not in the words
        self.assertTrue(self.wrong(day=["2026-07-01", "1 June"]))         # after the message
        self.assertTrue(self.wrong(people=["two", "Dinner for 2"]))
        self.assertTrue(self.wrong(amount=[None, ""]))                    # overlooked: 50 euros is in the message
        self.assertTrue(form.check("nonsense", self.TEXT, SENT)[1])

    def test_free_answers(self):
        self.assertEqual(form.read_answer('So: {"pay": "1,030.50"}'), {"pay": 1030.5})
        self.assertEqual(form.read_answer('{"pay": 0}'), {"pay": 0})
        self.assertEqual(form.read_answer('{"ask": "receipt?"}'), {"ask": "receipt?"})
        self.assertEqual(form.read_answer("30 euros"), {"ask": "no usable answer"})

    def test_clock_time_is_no_amount(self):
        reply = {"manager_yes": [None, ""], "expenses": [{"kind": "taxi", "day": ["2026-04-20", "20 April"], "amount": [20, "EUR 20.00"],
                 "currency": ["EUR", "EUR 20.00"], "receipt": [False, "no receipt"], "time": ["07:10", "07:10"]}]}
        self.assertEqual(form.check(reply, "taxi 20 April 07:10 EUR 20.00, no receipt", "2026-06-13")[1], [])
        self.assertEqual(len(form.check(reply, "taxi 20 April 07:10 EUR 20.00, no receipt. Also 35 euros", "2026-06-13")[1]), 1)

    def test_a_number_in_quotes_is_a_number(self):
        reply = {"manager_yes": [None, ""], "expenses": [{"kind": "car", "day": ["2026-04-20", "20 April"], "km": ["22.70", "22.70 km"], "commute": [False, "to a customer"]}]}
        claim, wrong = form.check(reply, "20 April, 22.70 km to a customer", "2026-06-13")
        self.assertEqual((claim["expenses"][0]["km"], wrong), (22.7, []))

    def test_last_json(self):
        self.assertEqual(form.last_json('First {"pay": 1}, no: ```json\n{"pay": 2}\n```'), {"pay": 2})
        self.assertEqual(form.last_json('{"a": {"b": 1}}'), {"a": {"b": 1}})
        self.assertIsNone(form.last_json("no"))


class SavedCases(unittest.TestCase):
    def test_the_key_follows_from_the_facts(self):
        for path in (ROOT / "cases").glob("*.jsonl"):
            for case in exam.load(path):
                self.assertEqual(rules.decide(case["facts"]), case["answer"], case["id"])

    def test_marks(self):
        self.assertEqual([exam.mark(*x) for x in (({"pay": 5}, {"pay": 5.0}), ({"pay": 5}, {"ask": []}), ({"ask": []}, {"pay": 5}), ({"person": []}, {"ask": []}))], ["right", "wrong", "asked", "right"])


class Page(unittest.TestCase):
    """The results in README.md, counted again from the saved answers."""
    def count(self, name, model, way):
        cases = {c["id"]: c for c in exam.load(ROOT / "cases" / f"{name}.jsonl")}
        rows = exam.load(ROOT / "runs" / name / f"{model}.{way}.jsonl")
        self.assertEqual({r["id"] for r in rows}, set(cases))
        marks = [exam.mark(r["result"], cases[r["id"]]["answer"]) for r in rows]
        return [marks.count(m) for m in ("right", "asked", "wrong")]

    def test_the_table(self):
        page = (ROOT / "README.md").read_text("utf-8")
        for label, model in (("Claude Haiku 4.5 (older, small)", "haiku-4-5"), ("Claude Haiku 5.5 (small)", "haiku"), ("Claude Sonnet 5.6 (bigger)", "sonnet")):
            a, b = self.count("exam_2", model, "just_ask"), self.count("exam_2", model, "form")
            self.assertIn(f"| {label} | {a[0]} | **{a[2]}** | {b[0]} | **{b[2]}** |", page)

    def test_the_first_exam(self):
        self.assertEqual(self.count("exam_1", "haiku", "first_form"), [76, 24, 0])
        self.assertEqual(self.count("exam_1", "haiku", "form"), [99, 1, 0])
        self.assertEqual(self.count("exam_1", "haiku", "just_ask"), [94, 2, 4])
        key = {c["id"]: c["answer"] for c in exam.load(ROOT / "cases/exam_1.jsonl")}
        needless = [r["result"] for r in exam.load(ROOT / "runs/exam_1/haiku.first_form.jsonl") if exam.mark(r["result"], key[r["id"]]) == "asked"]
        self.assertEqual(sum(r.get("ask", [""])[0].startswith("commute") for r in needless), 21)

    def test_the_key_and_the_saved_sums(self):
        for name, model in (("exam_1", "haiku"), ("exam_2", "haiku"), ("exam_2", "haiku-4-5"), ("exam_2", "sonnet")):
            cases = {c["id"]: c for c in exam.load(ROOT / "cases" / f"{name}.jsonl")}
            for c in cases.values():
                self.assertEqual(rules.decide(c["facts"]), c["answer"])
            for r in exam.load(ROOT / "runs" / name / f"{model}.form.jsonl"):
                if "pay" in r["result"]:
                    self.assertEqual(rules.decide({**r["facts"], "sent": cases[r["id"]]["sent"]}), r["result"])


if __name__ == "__main__":
    unittest.main()
