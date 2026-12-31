"""Finds the passages that most likely hold each kind of clause, and the chance that the clause is there."""

import gzip
import json
import math
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from clausefind.text import clues, passages

USUAL = 1 / 3  # a clause is usual when at least this share of the learning contracts has it


@dataclass(frozen=True)
class Passage:
    start: int
    end: int
    score: float


@dataclass(frozen=True)
class Clause:
    name: str
    about: str
    share: float  # of the learning contracts that have it
    chance: float  # that this contract has it
    best: tuple  # up to three passages, the most likely first

    @property
    def found(self):
        return self.chance >= 0.5

    @property
    def usual(self):
        return self.share >= USUAL


@cache
def model():
    return json.loads(gzip.decompress((Path(__file__).parent / "data/model.json.gz").read_bytes()))


@cache
def _by_clue():
    """{clue: [(clause number, weight)]}"""
    out = {}
    for j, w in enumerate(model()["weights"].values()):
        for k, x in w.items():
            out.setdefault(k, []).append((j, x))
    return out


def scores(text):
    """One score for each clause."""
    m, weights = model(), _by_clue()
    c = {k: x * m["rarity"][k] for k, x in clues(text).items() if k in m["rarity"]}
    size = math.sqrt(sum(x * x for x in c.values())) or 1
    out = list(m["base"].values())
    for k, x in c.items():
        for j, w in weights.get(k, ()):
            out[j] += w * x / size
    return out


def read(text):
    """[Clause] in the order of the model, or [] for an empty text."""
    ps = passages(text)
    if not ps:
        return []
    m = model()
    table = [scores(text[a:b]) for a, b in ps]
    out = []
    for j, (name, about) in enumerate(m["about"].items()):
        order = sorted(range(len(ps)), key=lambda i: (-table[i][j], i))[:3]
        first, second = table[order[0]][j], table[order[min(1, len(order) - 1)]][j]
        a, b, c, d = m["chance"][name]
        chance = 1 / (1 + math.exp(-(a * first + b * second + c * math.log(len(ps)) + d)))
        out.append(Clause(name, about, m["share"][name], chance, tuple(Passage(*ps[i], table[i][j]) for i in order)))
    return out


def missing(found):
    """Usual clauses that this contract seems to lack, the most usual first."""
    return sorted((c for c in found if c.usual and not c.found), key=lambda c: -c.share)
