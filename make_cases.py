"""Draw the facts of invented claims. The right answer follows from the facts, before any AI has seen them.

    python make_cases.py SEED HOW_MANY > facts.jsonl          one to three expenses in a message
    python make_cases.py SEED HOW_MANY long > facts.jsonl     five to eight, like a month of travel

Another AI then writes each set of facts as a message (see cases/README.md).
"""
import json, random, sys
from datetime import date, timedelta
import rules

sys.stdout.reconfigure(encoding="utf-8", newline="\n")  # Windows would write its own letters

CITIES = ["London", "Paris", "Zurich", "Madrid", "Berlin", "Vienna", "Chicago", "Manchester", "Basel", "Porto"]
MONEY = {"London": "GBP", "Manchester": "GBP", "Zurich": "CHF", "Basel": "CHF", "Chicago": "USD"}


def expense(r, sent):
    kind = r.choice(["meal", "meal", "hotel", "car", "taxi"])
    ago = r.randint(61, 95) if r.random() < .15 else r.randint(1, 58)
    e = {"kind": kind, "day": (sent - timedelta(days=ago)).isoformat()}
    city = r.choice(CITIES)
    if kind == "car":
        return {**e, "km": r.randint(12, 640), "commute": r.random() < .2}
    e |= {"currency": MONEY.get(city, "EUR"), "receipt": r.random() < .85}
    if kind == "taxi":
        e |= {"amount": round(r.uniform(9, 85), 1), "time": f"{r.choice([5, 6, 7, 8, 11, 14, 18, 20, 21, 22, 23]):02}:{r.choice(['00', '10', '30', '45'])}"}
    elif kind == "meal":
        n = r.randint(1, 6)
        food = round(n * r.uniform(12, 52), 1)
        alcohol = round(n * r.uniform(4, 15), 1) if r.random() < .45 else None
        tip = round(food * r.uniform(.04, .2), 0) or None if r.random() < .4 else None
        e |= {"people": n, "customer": n > 1 and r.random() < .45, "alcohol": alcohol, "tip": tip, "amount": round(food + (alcohol or 0) + (tip or 0), 2)}
    else:
        n = r.randint(1, 4)
        breakfast = round(n * r.uniform(8, 24), 1) if r.random() < .5 else None
        e |= {"nights": n, "city": city, "breakfast": breakfast, "amount": round(n * r.uniform(75, 230) + (breakfast or 0), 2)}
    return e


def claim(r, how_many=(1, 2, 2, 3)):
    sent = date(2026, 1, 1) + timedelta(days=r.randint(70, 330))
    facts = {"sent": sent.isoformat(), "expenses": [expense(r, sent) for _ in range(r.choice(how_many))]}
    total = rules.decide({**facts, "manager_yes": True}).get("pay", 0)
    facts["manager_yes"] = r.choice([True, True, False]) if total > 500 else None
    if r.random() < .3:  # leave one thing out; sometimes it matters, sometimes not
        e = r.choice(facts["expenses"])
        left_out = r.choice({"meal": ["receipt", "people"], "hotel": ["receipt", "nights"], "car": ["km", "commute"], "taxi": ["receipt", "time"]}[e["kind"]])
        e[left_out] = None
    return facts


if __name__ == "__main__":
    r = random.Random(int(sys.argv[1]))
    for n in range(1, int(sys.argv[2]) + 1):
        facts = claim(r, (5, 6, 7, 8)) if sys.argv[3:] == ["long"] else claim(r)
        print(json.dumps({"id": f"{sys.argv[1]}-{n}", "facts": facts, "answer": rules.decide(facts)}))
