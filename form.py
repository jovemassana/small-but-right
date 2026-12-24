"""The two ways to use a model.

just_ask: the model gets the policy and the message and gives the amount.
form:     the model only fills in a form and copies the words it took each answer from.
          This file checks the words. rules.py decides.
"""
import json, re
from datetime import date
from pathlib import Path
import model, rules

HERE = Path(__file__).parent

JUST_ASK = """Below are the rules of a company for paying back expenses, and a message from an employee.
How many euros does the company pay for this message? Work it out step by step.
End with one line of JSON and nothing after it: {"pay": <euros in total, two decimals>}
or, when the rules say that you must ask: {"ask": "<what you need to know>"}

"""

FORM = """Read the message of an employee and fill in a form. Do not judge and do not calculate. Copy what the message says.

Reply with JSON only:
{"manager_yes": <answer>, "expenses": [{"kind": "meal" | "hotel" | "car" | "taxi", <the questions for that kind>}]}
One entry for each expense. Every answer has two parts: [<value>, "<the exact words of the message that say so>"]
When the message does not say it, the answer is [null, ""]. Never fill in what is likely.

manager_yes: did a manager say yes to these costs before? true, false or null

Every kind:
  day: day of the expense, as YYYY-MM-DD. The message was sent on {sent}, a {weekday}. When it names no year, take the last such day before that.
Meal, hotel and taxi:
  amount: the whole bill, only the number
  currency: "EUR", "USD", "GBP" or "CHF"
  receipt: does the employee have a receipt or invoice for it? true, false or null
Meal:
  people: how many people ate, the employee included; 1 when the employee ate alone
  customer: was a customer at the table? true, false or null
  alcohol: how much of the bill was alcohol, only the number, or null
  tip: how much of the bill was tip, only the number, or null
Hotel:
  nights: number of nights
  city: the city
  breakfast: how much of the bill was breakfast, for the whole stay, only the number, or null
Car (the employee's own):
  km: kilometres in total
  commute: true when the message says it was the way from home to the usual workplace.
    false when it names another place or reason: a customer, a supplier, another office, a fair, a course.
    null only when it says nothing about where or why
Taxi:
  time: when the ride started, as HH:MM in 24 hours

The message:
"""

ASKED = {"meal": ["day", "amount", "currency", "receipt", "people", "customer", "alcohol", "tip"],
         "hotel": ["day", "amount", "currency", "receipt", "nights", "city", "breakfast"],
         "car": ["day", "km", "commute"], "taxi": ["day", "amount", "currency", "receipt", "time"]}
NUMBERS = {"amount", "alcohol", "tip", "breakfast", "km"}


def last_json(text):
    """The last JSON object in a reply, with or without words around it."""
    best = None
    for start in [m.start() for m in re.finditer(r"\{", text)]:
        try:
            value, length = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            continue
        if best is None or start >= best[1]:
            best = (value, start + length)
    return best[0] if best else None


def plain(text):
    return re.sub(r"\s+", " ", text.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def figures(text):
    """Every number in a text, as a float. 1,250.50 and 1250.50 are the same."""
    return {float(n.replace(",", "")) for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def check(reply, message, sent):
    """The facts of a filled-in form, and a list of what is wrong with it."""
    wrong, claim = [], {"expenses": []}
    if not isinstance(reply, dict) or not isinstance(reply.get("expenses"), list) or not reply["expenses"]:
        return None, ["The reply is not the JSON that was asked for."]

    def take(where, field, answer):
        if not isinstance(answer, list) or len(answer) != 2:
            wrong.append(f"{where}, {field}: give [value, \"words\"].")
            return None
        value, words = answer
        if value is None:
            return None
        if not isinstance(words, str) or not words.strip() or plain(words) not in plain(message):
            wrong.append(f"{where}, {field}: the words {json.dumps(words, ensure_ascii=False)} are not in the message. Copy them exactly, or answer [null, \"\"].")
            return None
        if (field in NUMBERS or field in ("people", "nights")) and isinstance(value, str) and re.fullmatch(r"\d+(?:\.\d+)?", value):
            value = float(value) if "." in value else int(value)  # "22.70" is 22.70
        if field in NUMBERS:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) not in figures(words):
                wrong.append(f"{where}, {field}: {json.dumps(value)} does not stand in the words you copied.")
                return None
        return value

    claim["manager_yes"] = take("The message", "manager_yes", reply.get("manager_yes"))
    for n, e in enumerate(reply["expenses"], 1):
        kind = e.get("kind") if isinstance(e, dict) else None
        if kind not in ASKED:
            wrong.append(f"Expense {n}: kind must be meal, hotel, car or taxi.")
            continue
        facts = {"kind": kind, **{f: take(f"Expense {n}", f, e.get(f)) for f in ASKED[kind]}}
        try:
            if facts["day"] and date.fromisoformat(facts["day"]) > date.fromisoformat(sent):
                wrong.append(f"Expense {n}, day: {facts['day']} is after the message was sent ({sent}).")
        except (ValueError, TypeError):
            wrong.append(f"Expense {n}, day: write it as YYYY-MM-DD.")
        if kind != "car" and facts["currency"] not in rules.RATE and facts["amount"] is not None:
            wrong.append(f"Expense {n}, currency: EUR, USD, GBP or CHF.")
        for f in ("people", "nights"):
            if facts.get(f) is not None and (isinstance(facts[f], bool) or not isinstance(facts[f], int) or facts[f] < 1):
                wrong.append(f"Expense {n}, {f}: a whole number.")
        if facts.get("time") is not None and not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", str(facts["time"])):
            wrong.append(f"Expense {n}, time: write it as HH:MM.")
        for f in ("receipt", "customer", "commute"):
            if facts.get(f) not in (None, True, False):
                wrong.append(f"Expense {n}, {f}: true, false or null.")
        claim["expenses"].append(facts)
    # An amount of money that no answer uses was overlooked.
    used = {float(e[f]) for e in claim["expenses"] for f in NUMBERS if isinstance(e.get(f), (int, float))}
    # In "taxi 07:10 EUR 20.00" the amount is 20, not 10.
    money = r"(?:[€$£]|EUR|USD|GBP|CHF)\s?(\d+(?:,\d{3})*(?:\.\d+)?)|(?<![\d:.,])(\d+(?:,\d{3})*(?:\.\d+)?)\s?(?:[€$£]|euros?\b|dollars?\b|pounds?\b|francs?\b|EUR|USD|GBP|CHF)(?!\s?\d)"
    for a, b in re.findall(money, message, re.I):
        if float((a or b).replace(",", "")) not in used and not wrong:
            wrong.append(f"The message names the amount {a or b}, and your form does not use it. Look at it again.")
    return claim, wrong


def read_answer(text):
    """The amount or the question at the end of a free answer. "30.00" and 30 are the same amount."""
    out = last_json(text) or {}
    amount = figures(str(out.get("pay")))
    return {"pay": amount.pop()} if len(amount) == 1 and not out.get("ask") else {"ask": out.get("ask") or "no usable answer"}


def just_ask(name, case):
    r = model.ask(name, JUST_ASK + (HERE / "POLICY.md").read_text("utf-8") + f"\n\nThe message, sent on {case['sent']}:\n{case['message']}")
    return {"result": read_answer(r["text"]), "replies": [r["text"]], "dollars": r["dollars"]}


def form(name, case, tries=3):
    prompt = FORM.replace("{sent}", case["sent"]).replace("{weekday}", date.fromisoformat(case["sent"]).strftime("%A")) + case["message"]
    text, replies, dollars, looked_again = prompt, [], 0, False
    for _ in range(tries):
        r = model.ask(name, text)
        replies.append(r["text"])
        dollars += r["dollars"] or 0
        reply = last_json(r["text"])
        claim, wrong = check(reply, case["message"], case["sent"])
        if not wrong:
            result = rules.decide({**claim, "sent": case["sent"]})
            if "pay" in result or looked_again or len(replies) == tries:
                return {"result": result, "facts": claim, "replies": replies, "dollars": dollars}
            # Before a person is asked, one more look for exactly what is missing.
            looked_again = True
            wrong = [f"You found no answer for: {what}. Look once more. If the message really does not say it, leave it [null, \"\"]." for what in result["ask"]]
        text = f"{prompt}\n\nYou answered:\n{json.dumps(reply, ensure_ascii=False)}\n\nA program checked it:\n- " + "\n- ".join(wrong) + "\n\nGive the whole form again, corrected."
    return {"result": {"person": wrong}, "facts": claim, "replies": replies, "dollars": dollars}
