"""Send a text to any model that has a command line, and get its answer back.

A model is a line in models.json: a name and the command that starts it. The text goes in
through stdin, the answer comes back through stdout.
"""
import json, os, shlex, shutil, subprocess, tempfile
from pathlib import Path

HERE = Path(__file__).parent


def ask(name, text, timeout=240):
    command = json.loads((HERE / "models.json").read_text("utf-8"))[name]
    command = [shutil.which(command[0]) or command[0]] + command[1:]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:  # the model sees the text and nothing else
        done = subprocess.run(command, input=text, capture_output=True, text=True, encoding="utf-8", cwd=empty, timeout=timeout)
    if done.returncode:
        raise RuntimeError(f"{name}: {(done.stderr or done.stdout)[-300:]}")
    try:  # Claude Code can also say what the answer cost
        out = json.loads(done.stdout)
        return {"text": out["result"], "dollars": out["total_cost_usd"]}
    except (json.JSONDecodeError, KeyError, TypeError):
        return {"text": done.stdout, "dollars": None}
