"""Scores clausefind and simple search on CUAD's own test contracts.

uv run python scripts/study.py data/raw [--save]
"""

import collections
import json
import math
import re
import sys
import warnings
from pathlib import Path

import numpy as np
from cuad import details, load, touches
from fit import rule, summary

from clausefind.find import USUAL, model, read
from clausefind.text import clues, passages

warnings.filterwarnings("ignore")
OUT = Path(__file__).parents[1] / "src/clausefind/data"


def simple(text, ps, asks, rarity):
    """Search for the words of the clause's name and its description, counting rare words more. {clause: scores}"""
    words = [{k: v for k, v in clues(text[a:b]).items() if " " not in k and "~" not in k} for a, b in ps]
    size = [math.sqrt(sum((x * rarity.get(k, 0)) ** 2 for k, x in w.items())) or 1 for w in words]
    return {n: np.array([sum(q * w.get(k, 0) * rarity.get(k, 0) for k, q in ask.items()) / s for w, s in zip(words, size)]) for n, ask in asks.items()}


def guess(r, x):
    return 1 / (1 + math.exp(-(np.dot(r.coef_[0], x) + r.intercept_[0])))


def runs(text):
    """Every run of 12 words, to see how much of a contract is word for word in another one."""
    w = re.findall(r"[a-z]+", text.lower())
    return {hash(" ".join(w[i : i + 12])) for i in range(len(w) - 11)}


def main():
    folder = sys.argv[1]
    m, info = model(), details(folder)
    names, rarity = list(m["about"]), m["rarity"]
    ask = lambda t: {k: v * rarity.get(k, 0) for k, v in clues(t).items() if " " not in k and "~" not in k}
    by_name = {n: ask(n) for n in names}
    by_both = {n: ask(n + " " + n + " " + info[n]) for n in names}

    # the simple searches also get to learn, from the learning contracts, how high a score means "there"
    rows, top = collections.defaultdict(list), collections.Counter()
    truth = collections.defaultdict(list)
    seen = []
    for text, spans in load(folder, "train"):
        seen.append(runs(text))
        ps = passages(text)
        for kind, asks in (("name", by_name), ("both", by_both)):
            s = simple(text, ps, asks, rarity)
            for n in names:
                rows[kind, n].append(summary(s[n]))
                if spans[n]:
                    top[kind] += any(touches(ps[i], spans[n]) for i in np.argsort(-s[n], kind="stable")[:3])
        for n in names:
            truth[n].append(bool(spans[n]))
    print("learning contracts, clauses in the top three passages:", dict(top), "of", sum(map(sum, truth.values())))
    kind = max(top, key=top.get)
    asks = {"name": by_name, "both": by_both}[kind]
    rules = {n: rule(np.array(rows[kind, n]), np.array(truth[n])) for n in names}

    copied = []
    out = []  # one row for each test contract and clause
    for i, (text, spans) in enumerate(load(folder, "test")):
        ps = passages(text)
        mine = runs(text)
        copied.append(max(len(mine & x) for x in seen) / max(len(mine), 1))
        s = simple(text, ps, asks, rarity)
        for c in read(text):
            n = c.name
            hit = [touches((p.start, p.end), spans[n]) for p in c.best]
            plain = [touches(ps[k], spans[n]) for k in np.argsort(-s[n], kind="stable")[:3]]
            out.append((i, n, bool(spans[n]), any(hit), hit[0], any(plain), plain[0], c.chance, guess(rules[n], summary(s[n]))))
    doc = np.array([r[0] for r in out])
    name = np.array([r[1] for r in out])
    there, h3, h1, p3, p1 = (np.array([r[k] for r in out]) for k in range(2, 7))
    chance, plain_chance = np.array([r[7] for r in out]), np.array([r[8] for r in out])
    share = np.array([m["share"][n] for n in name])
    usual, mixed = share >= USUAL, (share >= 0.2) & (share <= 0.8)
    says, plain_says, common = chance >= 0.5, plain_chance >= 0.5, share >= 0.5

    rng = np.random.default_rng(0)
    n = doc.max() + 1

    def lead(good, plain, use):
        a, b = np.bincount(doc[use], (good[use] * 1.0 - plain[use]), n), np.bincount(doc[use], minlength=n)
        d = [a[k].sum() / b[k].sum() for k in rng.integers(0, n, (2000, n))]
        return [float(a.sum() / b.sum()), *map(float, np.percentile(d, [2.5, 97.5]))]

    r = {"contracts": int(n), "clause types": len(names), "clauses there": int(there.sum()), "simple search uses": kind}
    r["top three"] = {"clausefind": float(h3[there].mean()), "simple": float(p3[there].mean()), "lead": lead(h3, p3, there)}
    r["first"] = {"clausefind": float(h1[there].mean()), "simple": float(p1[there].mean()), "lead": lead(h1, p1, there)}
    for k, use in (("mixed", mixed), ("all", np.ones(len(doc), bool))):
        ok, plain_ok, same = says == there, plain_says == there, common == there
        r["there or not, " + k] = {"types": len(set(name[use])), "answers": int(use.sum()), "clausefind": float(ok[use].mean()), "simple": float(plain_ok[use].mean()), "always the same": float(same[use].mean()), "lead": lead(ok, plain_ok, use), "lead over the same": lead(ok, same, use)}
    for k, s in (("clausefind", says), ("simple", plain_says)):
        gone, true = ~s & usual, ~there & usual
        r["missing, " + k] = {"said": int(gone.sum()), "right": int((gone & true).sum()), "really missing": int(true.sum())}
    fresh = np.array(copied)[doc] < 0.1
    r["fresh"] = {
        "contracts": int(sum(c < 0.1 for c in copied)),
        "over half copied": int(sum(c > 0.5 for c in copied)),
        "top three": float(h3[there & fresh].mean()),
        "simple": float(p3[there & fresh].mean()),
        "there or not": float((says == there)[mixed & fresh].mean()),
        "simple, there or not": float((plain_says == there)[mixed & fresh].mean()),
    }
    r["usual types"] = int(sum(m["share"][n] >= USUAL for n in names))
    r["honest"] = [{"from": a / 5, "cases": int(q.sum()), "said": float(chance[q].mean()), "seen": float(there[q].mean())} for a in range(5) if (q := (np.minimum(chance * 5, 4).astype(int) == a)).any()]
    r["each"] = {
        x: {"share": m["share"][x], "there": int(((q := name == x) & there).sum()), "top three": int((q & there & h3).sum()), "simple": int((q & there & p3).sum()), "there or not": float((says == there)[q].mean()), "same": float((common == there)[q].mean())}
        for x in names
    }
    easy = np.isin(name, ["Document Name", "Parties", "Agreement Date"])
    r["without the first page"] = {"clauses": int((there & ~easy).sum()), "clausefind": float(h3[there & ~easy].mean()), "simple": float(p3[there & ~easy].mean()), "lead": lead(h3, p3, there & ~easy)}
    print(json.dumps({k: v for k, v in r.items() if k != "each"}, indent=1))
    for x, v in r["each"].items():
        print(f"{x:<36}{v}")
    if "--save" in sys.argv:
        (OUT / "results.json").write_text(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
