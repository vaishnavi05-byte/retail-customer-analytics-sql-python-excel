"""Render the browser's offline examples from the exact same checked SQL as the live API."""
from pathlib import Path
import json

from .analyst import EXAMPLES, PERIOD, analyse
from .routing import LocalRouter

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "analyst-snapshot.json"


def render():
    router = LocalRouter("local")
    samples = [analyse(q, router=router) for q in EXAMPLES]
    for s in samples:
        s["engine"] = "Saved example"
    return json.dumps({"period": PERIOD, "examples": samples}, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
