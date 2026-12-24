"""Give the same cases to several models, both ways, and count.

    python exam.py run cases/yours.jsonl haiku form just_ask
    python exam.py table cases/exam_2.jsonl
    python exam.py wrong cases/exam_2.jsonl haiku form
    python exam.py show cases/exam_2.jsonl haiku 1702-27
"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import form, rules

sys.stdout.reconfigure(encoding="utf-8", newline="\n")  # Windows would write its own letters

HERE = Path(__file__).parent
WAYS = {"just_ask": form.just_ask, "form": form.form}


def load(path):
    return [json.loads(line) for line in Path(path).read_text("utf-8").split("\n") if line]


def mark(result, answer):
    """right, asked (a question or a person where an amount was due), or wrong (a wrong amount, sure of itself)."""
    if "pay" in result:
        return "right" if "pay" in answer and abs(result["pay"] - answer["pay"]) < .015 else "wrong"
    return "right" if "ask" in answer else "asked"


def file_of(path, name, way):
    return HERE / "runs" / Path(path).stem / f"{name}.{way}.jsonl"


def run(path, name, way):
    out = file_of(path, name, way)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {r["id"] for r in load(out)} if out.exists() else set()

    def one(case):
        try:
            return {"id": case["id"], **WAYS[way](name, case)}
        except Exception as error:  # not saved, so the next run tries it again
            print("no answer:", case["id"], str(error)[:200], file=sys.stderr)

    with ThreadPoolExecutor(6) as pool, open(out, "a", encoding="utf-8") as f:
        for r in pool.map(one, [c for c in load(path) if c["id"] not in done]):
            if r:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()


def table(path):
    cases = {c["id"]: c for c in load(path)}
    print(f"{'model':10}{'way':10}{'cases':>7}{'right':>7}{'asked':>7}{'WRONG':>7}{'dollars per 1000':>18}")
    for out in sorted((HERE / "runs" / Path(path).stem).glob("*.jsonl"), key=lambda p: p.stem.split(".")[::-1]):
        name, way = out.stem.split(".")
        rows = load(out)
        marks = [mark(r["result"], cases[r["id"]]["answer"]) for r in rows]
        cost = sum(r["dollars"] or 0 for r in rows) / len(rows) * 1000
        print(f"{name:10}{way:10}{len(rows):7}" + "".join(f"{marks.count(m):7}" for m in ("right", "asked", "wrong")) + f"{cost:18.2f}")


def wrong(path, name, way):
    cases = {c["id"]: c for c in load(path)}
    for r in load(file_of(path, name, way)):
        case = cases[r["id"]]
        verdict = mark(r["result"], case["answer"])
        if verdict != "right":
            print(f"\n{r['id']} {verdict}: should be {case['answer']}, came out {r['result']}\n  {case['message']}")
            if "facts" in r and r["facts"]:
                for due, got in zip(case["facts"]["expenses"], r["facts"]["expenses"]):
                    print("  different:", {k: (due.get(k), got.get(k)) for k in {**due, **got} if (due.get(k) or None) != (got.get(k) or None)})


def show(path, name, number):
    """One claim, step by step, from the saved answers: the message, the form, the sum, and what the AI said without the form."""
    case = next(c for c in load(path) if c["id"] == number)
    print(f"THE MESSAGE, sent on {case['sent']}\n  {case['message']}\n\nTHE FORM: the AI answers and copies the words")
    saved = {way: next(r for r in load(file_of(path, name, way)) if r["id"] == number) for way in WAYS}
    filled = form.last_json(saved["form"]["replies"][-1])
    for n, e in enumerate(filled["expenses"], 1):
        print(f"  {n}. {e['kind']}")
        for field, answer in e.items():
            if field != "kind":
                value, words = answer
                print(f"     {field:10}{'not said' if value is None else str(value):14}" + (f'"{words}"' if words else ""))
    print("\nTHE PROGRAM: checks the words and applies the rules")
    for n, e in enumerate(saved["form"]["facts"]["expenses"], 1):
        known = all(e.get(k) is not None for k in rules.KINDS[e["kind"]])
        print(f"  {n}. {e['kind']:8}" + (f"{rules.pay_one(e, case['sent'])} euros" if known else "something is missing"))
    print(f"\n  with the form      {saved['form']['result']}\n  just asked         {saved['just_ask']['result']}\n  right answer       {case['answer']}")


if __name__ == "__main__":
    what, path, *rest = sys.argv[1:]
    if what == "run":
        for way in rest[1:] or WAYS:
            run(path, rest[0], way)
        table(path)
    elif what == "show":
        show(path, *rest)
    elif what == "table":
        table(path)
    else:
        wrong(path, *rest)
