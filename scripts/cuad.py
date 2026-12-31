"""Loads CUAD, with the test contracts its makers set aside."""

import json
import re
from pathlib import Path


def load(folder, part):
    """[(text, {clause: [(start, end)]})]"""
    data = json.loads((Path(folder) / {"train": "train_separate_questions.json", "test": "test.json"}[part]).read_text())["data"]
    whole = {x["title"]: x for x in json.loads((Path(folder) / "CUADv1.json").read_text())["data"]}
    out = []
    for x in data:
        p = whole[x["title"]]["paragraphs"][0]
        spans = {}
        for q in p["qas"]:
            name = q["id"].split("__")[-1]
            spans[name] = [(a["answer_start"], a["answer_start"] + len(a["text"])) for a in q["answers"]]
        out.append((p["context"], spans))
    return out


def details(folder):
    """{clause: the question its makers wrote}"""
    x = json.loads((Path(folder) / "CUADv1.json").read_text())["data"][0]["paragraphs"][0]["qas"]
    return {q["id"].split("__")[-1]: re.sub(r"\s+", " ", q["question"].split("Details:")[1]).strip() for q in x}


def touches(passage, spans):
    """Does a labelled part share at least 20 characters with this passage, or all of itself when it is shorter?"""
    a, b = passage
    return any(min(b, d) - max(a, c) >= min(20, d - c) for c, d in spans)
