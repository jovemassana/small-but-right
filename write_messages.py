"""Let an AI write drawn facts as messages: python write_messages.py facts.jsonl MODEL > cases/name.jsonl"""
import json, sys
import form, model

sys.stdout.reconfigure(encoding="utf-8", newline="\n")  # Windows would write its own letters

ORDER = """Write messages of employees who want their expenses back. You get facts, one line for each message.
Write each message as a different person: some short and sloppy, some long and chatty, in English. At most 35 words for each expense.
- Use every fact, with its exact numbers. Say days as people do (3 October, last Tuesday), but so that the day is certain; "sent" is the day of writing.
- "NOT SAID": the message must not say it and must not hint at it. Do not write that it is missing either.
- receipt false: the employee has none. commute true: the way from home to the usual workplace; false: another trip for work, name it.
- customer false, or a missing alcohol, tip or breakfast: do not name it, or say plainly that there was none.
- Say wine, beer or alcohol, never only "drinks". When the receipt is "NOT SAID", write neither receipt nor bill nor invoice for that expense.
- "amount" is the whole bill, with alcohol, tip and breakfast in it. Make that clear.
- Do not calculate, do not add up, do not name any rule, limit or exchange rate.
Reply with one JSON object and nothing else: {"<id>": "<message>", ...}

"""
cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]


def sheet(facts):
    show = lambda e: {k: ("NOT SAID" if v is None and k in ("receipt", "people", "nights", "km", "commute", "time") else v) for k, v in e.items() if v is not None or k in ("receipt", "people", "nights", "km", "commute", "time")}
    out = {"sent": facts["sent"], "expenses": [show(e) for e in facts["expenses"]]}
    if facts["manager_yes"] is not None:
        out["a manager said yes before"] = facts["manager_yes"]
    return json.dumps(out)


def faults(facts, text):
    """What a program can see: numbers left out, a manager named or not named against the facts."""
    out = [str(e[k]) for e in facts["expenses"] for k in ("amount", "alcohol", "tip", "breakfast", "km") if e.get(k) and float(e[k]) not in form.figures(text)]
    if ("manager" in text.lower()) != (facts["manager_yes"] is not None):
        out.append("the manager")
    return out


todo = cases
for attempt in range(4):
    again = []
    for i in range(0, len(todo), 10):
        part = todo[i:i + 10]
        texts = form.last_json(model.ask(sys.argv[2], ORDER + "\n".join(f"{c['id']}: {sheet(c['facts'])}" for c in part), 400)["text"]) or {}
        for c in part:
            text = texts.get(c["id"], "")
            if not text or faults(c["facts"], text):
                again.append(c)
            else:
                print(json.dumps({"id": c["id"], "sent": c["facts"]["sent"], "message": text, "answer": c["answer"], "facts": c["facts"]}, ensure_ascii=False), flush=True)
    todo = again
if todo:
    print("not written:", [c["id"] for c in todo], file=sys.stderr)
