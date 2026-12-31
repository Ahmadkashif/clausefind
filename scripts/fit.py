"""Learns the word weights from CUAD's learning contracts.

uv run python scripts/fit.py data/raw            cross-check on the learning contracts only
uv run python scripts/fit.py data/raw --ship     then learn on all of them and write the model
"""

import array
import gzip
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
from cuad import details, load, touches
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize

from clausefind.text import clues, passages

warnings.filterwarnings("ignore")
OUT = Path(__file__).parents[1] / "src/clausefind/data"
MIN_CONTRACTS = 6
TOP = 900  # weights kept for each clause


class Table:
    """All passages as one sparse table, so that the texts need not stay in memory."""

    def __init__(self, docs):
        vocab, cols, vals, rows = {}, array.array("i"), array.array("f"), array.array("q", [0])
        self.doc, self.labels, self.names = [], [], sorted(docs[0][1])
        for i, (text, spans) in enumerate(docs):
            for p in passages(text):
                for k, x in clues(text[p[0] : p[1]]).items():
                    cols.append(vocab.setdefault(k, len(vocab)))
                    vals.append(x)
                rows.append(len(cols))
                self.doc.append(i)
                self.labels.append([touches(p, spans[n]) for n in self.names])
        self.doc, self.labels = np.array(self.doc), np.array(self.labels)
        self.X = csr_matrix((np.frombuffer(vals, "f"), np.frombuffer(cols, "i"), np.frombuffer(rows, "q")), shape=(len(self.doc), len(vocab)))
        self.words = np.array(list(vocab), dtype=object)
        self.n = len(docs)


def learn(t, use, C=8.0):
    """Learn from the passages in `use`. Gives the columns kept, their rarity, the weights and the starting points."""
    X, y, doc = t.X[use], t.labels[use], t.doc[use]
    _, d = np.unique(doc, return_inverse=True)
    seen = csr_matrix((np.ones(X.nnz, "f"), (np.repeat(d, np.diff(X.indptr)), X.indices)), shape=(d.max() + 1, X.shape[1]))
    keep = np.flatnonzero(np.diff(seen.tocsc().indptr) >= MIN_CONTRACTS)
    X = X[:, keep]
    idf = np.log(X.shape[0] / np.bincount(X.indices, minlength=len(keep))).astype("f")
    X = normalize(X.multiply(idf).tocsr())
    W, b = np.zeros((len(keep), y.shape[1]), "f"), np.zeros(y.shape[1])
    for j in range(y.shape[1]):
        m = LogisticRegression(C=C, solver="liblinear", class_weight={0: 1, 1: 3}).fit(X, y[:, j])
        w = m.coef_[0]
        top = np.argsort(-abs(w))[:TOP]
        W[top, j], b[j] = np.round(w[top], 2), round(float(m.intercept_[0]), 3)
    return keep, idf, W, b


def scores(t, use, model):
    keep, idf, W, b = model
    return normalize(t.X[use][:, keep].multiply(idf).tocsr()) @ W + b


def summary(column):
    """What decides whether a clause is there: the best score, the second best and the length."""
    top = np.sort(column)[::-1]
    return [top[0], top[min(1, len(top) - 1)], math.log(len(top))]


class Always:
    """For a clause that nearly every contract has, there is nothing to learn but its share."""

    coef_ = [[0.0, 0.0, 0.0]]

    def __init__(self, y):
        self.intercept_ = [math.log((y.sum() + 1) / (len(y) - y.sum() + 1))]

    def predict(self, S):
        return np.full(len(S), self.intercept_[0] > 0)


def rule(S, y):
    return LogisticRegression().fit(S, y) if min(y.sum(), len(y) - y.sum()) >= 5 else Always(y)


def main():
    t = Table(load(sys.argv[1], "train"))
    print(t.n, "contracts", len(t.doc), "passages", t.X.shape[1], "clues", flush=True)
    held = np.zeros(t.labels.shape)
    for f in range(4):
        out = t.doc % 4 == f
        held[out] = scores(t, out, learn(t, ~out))
        print("part", f, flush=True)
    np.save(Path(sys.argv[1]).parent / "held.npy", held)
    at = [np.flatnonzero(t.doc == i) for i in range(t.n)]
    hits = total = 0
    chance, fold = {}, np.arange(t.n) % 5
    for j, n in enumerate(t.names):
        S = np.array([summary(held[a, j]) for a in at])
        y = np.array([t.labels[a, j].any() for a in at])
        h = sum(t.labels[a[np.argsort(-held[a, j])[:3]], j].any() for a in at)
        hits, total = hits + h, total + y.sum()
        ok = np.mean([(rule(S[fold != k], y[fold != k]).predict(S[fold == k]) == y[fold == k]).mean() for k in range(5)])
        r = rule(S, y)
        chance[n] = [round(float(x), 4) for x in (*r.coef_[0], r.intercept_[0])]
        print(f"{n:<36} in {y.mean():4.0%}   top three {h / y.sum():4.0%}   there or not {ok:4.0%}   always the same answer {max(y.mean(), 1 - y.mean()):4.0%}")
    print("top three", hits, "of", total, f"{hits / total:.1%}")
    if "--ship" not in sys.argv:
        return
    keep, idf, W, b = learn(t, np.ones(len(t.doc), bool))
    info, words, used = details(sys.argv[1]), t.words[keep], abs(W).max(1) >= 0.05
    share = {n: round(float(np.mean([t.labels[a, j].any() for a in at])), 3) for j, n in enumerate(t.names)}
    model = {
        "about": {n: info[n] for n in t.names},
        "share": share,
        "chance": chance,
        "base": dict(zip(t.names, b.tolist())),
        "rarity": {words[i]: round(float(idf[i]), 1) for i in np.argsort(words)},
        "weights": {n: {words[i]: round(float(W[i, j]), 2) for i in np.flatnonzero(abs(W[:, j]) >= 0.05)} for j, n in enumerate(t.names)},
    }
    OUT.mkdir(exist_ok=True)
    with open(OUT / "model.json.gz", "wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as g:
        g.write(json.dumps(model, separators=(",", ":"), ensure_ascii=False).encode())
    print("clues", len(words), "with a weight", used.sum(), "model bytes", (OUT / "model.json.gz").stat().st_size)


if __name__ == "__main__":
    main()
