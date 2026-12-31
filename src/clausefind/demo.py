"""Two made-up contracts, read for real, and a page that shows the result."""

import json
from pathlib import Path

from clausefind.cli import NOTE, label, report
from clausefind.find import missing, read
from clausefind.text import passages

DATA = Path(__file__).parent / "data"
CONTRACTS = {"supply": "Kettles for hotels", "licence": "Ticket software"}


def contract(key):
    text = (DATA / f"{key}.txt").read_text()
    ps = passages(text)
    at = {a: i for i, (a, _) in enumerate(ps)}
    found = read(text)
    row = lambda c: {"name": label(c.name), "about": c.about, "share": c.share, "chance": c.chance, "best": [at[p.start] for p in c.best]}
    return {"title": CONTRACTS[key], "parts": [text[a:b] for a, b in ps], "gone": [row(c) for c in missing(found)], "found": [row(c) for c in found if c.found]}


def run(out):
    results = json.loads((DATA / "results.json").read_text())
    for key, title in CONTRACTS.items():
        print(f"=== {title} (made up) ===\n")
        print("\n".join(x for x in report((DATA / f"{key}.txt").read_text()) if x != "\n" + NOTE), "\n")
    t = results["top three"]
    print(f"Recorded test on {results['contracts']} real contracts: the clause is in the three passages shown {t['clausefind']:.1%} of the time, with simple search {t['simple']:.1%}.")
    print(NOTE)
    page = (DATA / "page.html").read_text()
    data = {"contracts": [contract(k) for k in CONTRACTS], "results": {k: v for k, v in results.items() if k != "each"}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    print(f"Wrote {out / 'index.html'}")
