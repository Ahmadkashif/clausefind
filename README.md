# clausefind

Reading a long contract to find who pays when something goes wrong takes hours, and it is harder still to notice what isn't there. clausefind shows where 41 kinds of clauses probably are, and lists the usual ones that it could not find.

It is a reading aid, not legal advice.

![The demo page](demo/screenshot.png)

## Quick start

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12.

```sh
uv run clausefind demo                                      # writes demo/index.html
uv run clausefind read contract.txt                         # what is missing, and what was found
uv run clausefind read contract.txt --clause "audit rights" # the three best passages in full
uv run clausefind clauses                                   # the 41 kinds
```

The contract must be a plain text file in English. It stays on your computer, and even the longest test contract, 300,000 characters, took under a second.

## How it works

1. The contract is cut into passages of at most 900 characters.
2. Each passage becomes a list of words and pairs of words. Rare ones count more.
3. For each kind of clause there is a list of up to 900 weights, such as a high one for "governed by". They were learned from 408 contracts in which people working for The Atticus Project had marked the clauses.
4. The best score, the second best and the length of the contract give the chance that the clause is there at all.
5. A clause is "usual" when at least a third of the 408 contracts have it. That is 14 kinds. A usual one with a chance under 50% is listed as missing, with the closest passage to check.

This is a small word-weight model of 0.6 MB, not a language model. It runs without any other package.

## Results

[CUAD](https://zenodo.org/records/4595826) comes with 102 test contracts set aside by its makers. I scored them once, after the tool was finished. They hold 1,244 clauses.

| | Simple search | clausefind | Lead in points (95% interval) |
|---|---|---|---|
| The clause is in the three passages shown | 53.8% | **94.4%** | 40.6 (37.8 to 43.4) |
| The same, without the contract's name, parties and date | 66.8% | **94.6%** | 27.8 (24.1 to 31.2) |
| The clause is in the first passage | 36.5% | **80.5%** | 44.1 (40.8 to 47.1) |
| Right about whether the clause is there at all | 79.7% | **89.9%** | 10.2 (8.3 to 12.2) |

- Simple search looks for the words of the clause's name and official description, and counts rare words more. On the learning contracts this did better than the name alone. It learned from the same contracts how high a score means "there".
- The second row is the fairer one. Search is bad at the name, the parties and the date, but anyone finds those on page one.
- The last row covers the 18 kinds that 20% to 80% of contracts have. Always giving the more common answer gets 70.1%.
- **Missing clauses:** for the 14 usual kinds it said so 570 times and was right 517 times (91%). It noticed 517 of the 579 that were really missing. Simple search was right 456 of 568 times.
- The chances are honest: where it said 96% on average, 96% were there, and where it said 4%, 3% were.
- Nine test contracts share a tenth or more of their text with a learning contract. Without them the first row is 94.1%.

After the scoring I added the second row and the check for shared text. I changed nothing in the finder.

## Limits

- **"Missing" is a reason to look, not an answer.** About one in eleven is there after all. In the made-up kettle contract of the demo, it misses the spare parts promised after the end (6.4) and the yearly minimum (1.3).
- It finds the place. It does not say whether a clause is good for you, or read the amounts and dates.
- A missing clause can be fine. A supply contract needs no license grant, but the list will still show it.
- It is weaker on some kinds, such as a termination fee (10 of 14 found) and handing over intellectual property (18 of 23). Some kinds are so rare that the test says little: source code escrow is there once, and price restrictions never.
- The contracts are commercial ones that US companies made public, in English. A lease, a job contract or another country's style may do worse.
- No PDF or Word files. Text copied out of a PDF often has broken lines, which can change an answer near 50%. About a third of the test contracts look like that. Large language models can also do this task, and I did not compare with one.

## Tests

```sh
uv run pytest
uv run python scripts/fit.py data/raw           # learns again, about 15 minutes, after unpacking data.zip in data/raw
uv run python scripts/study.py data/raw         # the table above
```

## Data

CUAD v1 by The Atticus Project, CC BY 4.0. No contract text is in this repo, only word weights and scores. See [DATA_LICENSES.md](DATA_LICENSES.md). The two demo contracts are made up. The code is MIT.
