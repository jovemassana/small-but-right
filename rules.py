"""The policy as a program. No AI in here: the same facts always give the same amount."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from itertools import product

RATE = {"EUR": D(1), "USD": D("0.90"), "GBP": D("1.15"), "CHF": D("1.05")}
DEAR_CITIES = {"london", "paris", "zurich", "zürich"}
KINDS = {"meal": ["day", "amount", "currency", "receipt", "people"], "hotel": ["day", "amount", "currency", "receipt", "nights", "city"],
         "car": ["day", "km", "commute"], "taxi": ["day", "amount", "currency", "receipt", "time"]}
# For a fact that the message does not say: the values that move the amount most, down and up.
# Alcohol, tip, breakfast and customer are not here: not named means there was none.
TRY = {"day": ["2000-01-01", None], "amount": [1, 10**6], "currency": ["USD", "GBP"], "receipt": [True, False], "people": [1, 10**6],
       "nights": [1, 10**6], "city": ["London", "elsewhere"], "km": [0, 10**6], "commute": [True, False], "time": ["12:00", "23:00"]}


def cents(x):
    return x.quantize(D("0.01"), ROUND_HALF_UP)


def pay_one(e, sent):
    """Euros for one expense whose facts are all known."""
    if (date.fromisoformat(sent) - date.fromisoformat(e["day"])).days > 60:
        return D(0)
    if e["kind"] == "car":
        return D(0) if e["commute"] else cents(D(str(e["km"])) * D("0.26"))
    euros = lambda key: D(str(e.get(key) or 0)) * RATE[e["currency"]]
    bill = euros("amount")
    if bill > 25 and not e["receipt"]:
        return D(0)
    if e["kind"] == "meal":
        food = bill - euros("alcohol") - euros("tip")
        return cents(min(food + min(euros("tip"), food * D("0.10")), e["people"] * D(45 if e.get("customer") else 30)))
    if e["kind"] == "hotel":
        night = 180 if e["city"].lower() in DEAR_CITIES else 130
        room = bill - euros("breakfast")
        return cents(min(room, D(night) * e["nights"]) + min(euros("breakfast"), D(15) * e["nights"]))
    hour = int(e["time"].split(":")[0])
    return cents(bill if hour >= 21 or hour < 7 else bill / 2)


def decide(claim):
    """{"pay": 12.5}, or {"ask": ["receipt of expense 1"]} when something is missing that changes the amount."""
    possible, missing = [], []
    for n, e in enumerate(claim["expenses"], 1):
        open_ = [k for k in KINDS[e["kind"]] if e.get(k) is None]
        tries = product(*[[v or claim["sent"] for v in TRY[k]] if k == "day" else TRY[k] for k in open_])
        amounts = {pay_one({**e, **dict(zip(open_, values))}, claim["sent"]) for values in tries}
        possible.append(amounts)
        missing += [f"{k} of expense {n}" for k in open_ if len(amounts) > 1]
    yes = claim.get("manager_yes")
    totals = {D(0) if total > 500 and not answer else total
              for total in map(sum, product(*possible)) for answer in ([True, False] if yes is None else [yes])}
    if len(totals) == 1:
        return {"pay": float(totals.pop())}
    return {"ask": missing or ["yes of the manager"]}
