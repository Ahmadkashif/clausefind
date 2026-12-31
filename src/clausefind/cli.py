"""The command line."""

import argparse
import sys
from pathlib import Path

from clausefind.find import missing, model, read

NOTE = "This is a reading aid, not legal advice. Read the contract itself before you rely on it."
LABELS = {
    "Rofr/Rofo/Rofn": "Right of first refusal or offer",
    "Unlimited/All-You-Can-Eat-License": "Unlimited license",
    "Affiliate License-Licensee": "License covers the buyer's affiliates",
    "Affiliate License-Licensor": "License covers the seller's affiliates",
    "Ip Ownership Assignment": "Handing over intellectual property",
    "Joint Ip Ownership": "Shared intellectual property",
    "Competitive Restriction Exception": "Exceptions to exclusivity or non-compete",
}


def label(name):
    return LABELS.get(name) or name[0] + name[1:].lower().replace("/", " or ")


def short(text, n=150):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: text.rfind(" ", 0, n)] + " ..."


def report(text, every=False):
    found = read(text)
    yield "MISSING? Usual clauses that were not found, with the closest passage"
    gone = missing(found)
    for c in gone:
        yield f"\n  {label(c.name)}: {c.share:.0%} of contracts have it, chance that this one does {c.chance:.0%}"
        yield f"    line {text.count(chr(10), 0, c.best[0].start) + 1}: {short(text[c.best[0].start : c.best[0].end], 90)}"
    if not gone:
        yield "\n  none"
    yield "\nFOUND, with the most likely passage"
    for c in found:
        if c.found or every:
            yield f"\n  {label(c.name)} ({c.chance:.0%})"
            yield f"    line {text.count(chr(10), 0, c.best[0].start) + 1}: {short(text[c.best[0].start : c.best[0].end])}"
    yield "\n" + NOTE


def main(argv=None):
    p = argparse.ArgumentParser(prog="clausefind", description="Finds the important clauses in a contract, and the usual ones that are missing.", epilog=NOTE)
    sub = p.add_subparsers(dest="do", required=True)
    s = sub.add_parser("read", help="report on one contract")
    s.add_argument("file", help="the contract as a plain text file, in English")
    s.add_argument("--all", action="store_true", help="also show the best passage for clauses that seem absent")
    s.add_argument("--clause", help="show the three best passages in full for one clause, such as 'audit rights'")
    sub.add_parser("clauses", help="list the kinds of clauses it knows")
    s = sub.add_parser("demo", help="read two made-up contracts and write a page")
    s.add_argument("--out", default="demo")
    a = p.parse_args(argv)
    if a.do == "demo":
        from clausefind.demo import run

        run(Path(a.out))
        return 0
    if a.do == "clauses":
        for n, about in model()["about"].items():
            print(f"{label(n)}: {about}")
        return 0
    try:
        text = Path(a.file).read_bytes().decode("utf-8-sig")
    except OSError as e:
        print(f"clausefind: {a.file}: {e.strerror}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"clausefind: {a.file} is not plain text in UTF-8. Save the contract as text first.", file=sys.stderr)
        return 2
    if not text.strip():
        print(f"clausefind: {a.file} has no text in it", file=sys.stderr)
        return 2
    if a.clause:
        want = a.clause.lower()
        hits = [c for c in read(text) if want in label(c.name).lower() or want in c.name.lower()]
        if not hits:
            print(f"clausefind: no kind of clause is called '{a.clause}'. See: clausefind clauses", file=sys.stderr)
            return 2
        for c in hits:
            print(f"{label(c.name)}: chance that this contract has it {c.chance:.0%}")
            for x in c.best:
                print(f"\n  line {text.count(chr(10), 0, x.start) + 1}\n  {' '.join(text[x.start : x.end].split())}")
            print()
        print(NOTE)
        return 0
    print("\n".join(report(text, a.all)))
    return 0
