"""Cuts a contract into passages and turns a passage into clues."""

import math
import re

LONG = 900  # characters; longer paragraphs are cut at the end of a sentence
SHORT = 60  # a shorter line, such as a heading, stays with the text that follows
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+|%|\$")
_STOP = frozenset("the of and to in a or by for any as that be is on with this at an from it its which are such shall".split())


def passages(text):
    """[(start, end)] that together cover all the text with something in it."""
    out, start = [], None
    for m in re.finditer(r"[^\n]+", text):
        if not m[0].strip():
            continue
        if start is None:
            start = m.start()
        if m.end() - start < SHORT:
            continue
        out.append((start, m.end()))
        start = None
    if start is not None:
        out.append((start, len(text.rstrip())))
    cut = []
    for a, b in out:
        while b - a > LONG:
            ends = [m.end() for m in re.finditer(r"[.;:]\s+", text[a : a + LONG])]
            at = a + next((e for e in reversed(ends) if e > LONG // 3), 0)
            if at == a:
                space = text.rfind(" ", a + 1, a + LONG)
                at = space + 1 if space > a else a + LONG
            cut.append((a, at))
            a = at
        cut.append((a, b))
    return [(a, b) for a, b in cut if text[a:b].strip()]


def stem(w):
    for end, new in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", "e"), ("s", "")):
        if w.endswith(end) and len(w) - len(end) >= 3 and not (end == "s" and w[-2] in "su"):
            return w[: len(w) - len(end)] + new
    return w


def clues(text):
    """{clue: strength} for one passage: words, pairs of words, and pairs with one word between them."""
    words = []
    for w in _WORD.findall(text.lower().replace("\u2019", "'")):
        words.append("#year" if re.fullmatch(r"(19|20)\d\d", w) else "#" if w.isdigit() else stem(w))
    strong = [w for w in words if w not in _STOP]
    n = {}
    for w in words:
        n[w] = n.get(w, 0) + 1
    for a, b in zip(words, words[1:]):
        n[f"{a} {b}"] = n.get(f"{a} {b}", 0) + 1
    for a, b in zip(strong, strong[1:]):
        n[f"{a}~{b}"] = n.get(f"{a}~{b}", 0) + 1
    return {k: 1 + math.log(v) for k, v in n.items()}
