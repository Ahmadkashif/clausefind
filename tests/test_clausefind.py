import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from clausefind.cli import label, main
from clausefind.find import missing, model, read
from clausefind.text import LONG, clues, passages

ROOT = Path(__file__).parents[1]
DATA = ROOT / "src/clausefind/data"
SUPPLY, LICENCE = ((DATA / f"{k}.txt").read_text() for k in ("supply", "licence"))


def by_name(text):
    return {c.name: c for c in read(text)}


def best(text, name):
    p = by_name(text)[name].best[0]
    return text[p.start : p.end]


# passages


def test_passages_cover_all_the_text_in_order():
    for text in (SUPPLY, LICENCE, "word " * 1000, "x" * 5000, "a. " * 2000, "\n\n  \n", "one", "Head\n\n" + "Long text. " * 200):
        ps = passages(text)
        assert all(a < b for a, b in ps) and all(b <= c for (_, b), (c, _) in zip(ps, ps[1:]))
        assert re.sub(r"\s", "", "".join(text[a:b] for a, b in ps)) == re.sub(r"\s", "", text)
        assert all(b - a <= LONG for a, b in ps)


def test_a_heading_stays_with_its_text():
    text = "9. AUDIT\n\nThe buyer may look at the books of the seller once a year, on ten days' notice."
    assert passages(text) == [(0, len(text))]


def test_clues():
    c = clues("Party parties; the PARTY\u2019s 30 days in 2024")
    assert c["party"] > 1 and "#" in c and "#year" in c and "30" not in c


# finding


@pytest.mark.parametrize(
    "text,name,words",
    [
        (SUPPLY, "Exclusivity", "exclusively from Supplier"),
        (SUPPLY, "Anti-Assignment", "9.1 Neither party may assign"),
        (SUPPLY, "Warranty Duration", "twenty-four (24) months"),
        (SUPPLY, "Notice Period To Terminate Renewal", "ninety (90) days"),
        (LICENCE, "Cap On Liability", "SHALL NOT EXCEED"),
        (LICENCE, "Governing Law", "laws of the State of Delaware"),
        (LICENCE, "Termination For Convenience", "for no reason"),
        (LICENCE, "Audit Rights", "audit these records"),
    ],
)
def test_finds_the_right_passage(text, name, words):
    assert by_name(text)[name].found and words in best(text, name)


def test_names_the_usual_clauses_that_are_missing():
    assert [c.name for c in missing(read(SUPPLY))][:4] == ["Governing Law", "Cap On Liability", "License Grant", "Audit Rights"]
    gone = {c.name for c in missing(read(LICENCE))}
    assert "Anti-Assignment" in gone and "Governing Law" not in gone


@pytest.mark.parametrize("name,start", [("Governing Law", "9.1 This"), ("Audit Rights", "2.2 Licensee"), ("Cap On Liability", "6.1 IN NO")])
def test_taking_a_clause_out_is_noticed(name, start):
    """The hard one: the same contract without one paragraph."""
    cut = "\n".join(x for x in LICENCE.split("\n") if not x.startswith(start) and not (name == "Cap On Liability" and x.startswith("6")))
    assert by_name(LICENCE)[name].found
    assert not by_name(cut)[name].found
    assert name in {c.name for c in missing(read(cut))}


def test_putting_a_clause_in_is_noticed():
    law = "\n\n10.5 This Agreement is governed by the laws of Ruritania.\n\n"
    assert by_name(SUPPLY.replace("\n\nIN WITNESS", law + "IN WITNESS"))["Governing Law"].found


def test_text_that_is_no_contract():
    soup = "Chop the onions and fry them in butter until they are soft. Add the carrots and the stock.\n\n" * 30
    found = {c.name for c in read(soup) if c.found}
    assert "Cap On Liability" not in found and "Governing Law" not in found
    assert read("") == [] and read(" \n ") == []


def test_answers_are_well_formed():
    out = read(SUPPLY)
    assert len(out) == 41 and all(0 <= c.chance <= 1 and 1 <= len(c.best) <= 3 for c in out)
    assert all(a.score >= b.score for c in out for a, b in zip(c.best, c.best[1:]))
    assert out == read(SUPPLY)


# using it


def test_commands(capsys, tmp_path):
    f = str(DATA / "supply.txt")
    assert main(["read", f]) == 0
    out = capsys.readouterr().out
    assert out.index("MISSING?") < out.index("Governing law") < out.index("FOUND") and "not legal advice" in out
    assert main(["read", f, "--clause", "audit"]) == 0
    assert "Customer may inspect" in capsys.readouterr().out
    assert main(["clauses"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 41
    assert main(["read", f, "--clause", "pizza"]) == 2
    assert main(["read", f + "x"]) == 2
    (tmp_path / "a.pdf").write_bytes(b"%PDF\xff\xfe")
    (tmp_path / "b.txt").write_text(" \n")
    assert main(["read", str(tmp_path / "a.pdf")]) == 2 and main(["read", str(tmp_path / "b.txt")]) == 2


def test_the_model_holds_no_passages():
    m = model()
    assert max(len(re.split("[ ~]", k)) for k in m["rarity"]) == 2
    assert len({label(n) for n in m["about"]}) == 41


def test_demo_page_is_self_contained(tmp_path):
    p = subprocess.run([sys.executable, "-c", f"from clausefind.cli import main; main(['demo','--out',{str(tmp_path)!r}])"], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    page = (tmp_path / "index.html").read_text()
    assert not re.search(r"https?://|src=|@import|url\(", page) and "made up" in page and "not legal advice" in page


def test_readme_numbers_match_the_results():
    readme = (ROOT / "README.md").read_text()
    r = json.loads((DATA / "results.json").read_text())
    for k in ("top three", "without the first page", "first", "there or not, mixed"):
        assert f"| {r[k]['simple']:.1%} | **{r[k]['clausefind']:.1%}** | " + "{:.1f} ({:.1f} to {:.1f}) |".format(*(100 * x for x in r[k]["lead"])) in readme
    g = r["missing, clausefind"]
    assert f"said so {g['said']} times and was right {g['right']} times" in readme and f"{g['right']} of the {g['really missing']}" in readme
    assert f"{r['fresh']['top three']:.1%}" in readme and f"{r['there or not, mixed']['always the same']:.1%}" in readme
