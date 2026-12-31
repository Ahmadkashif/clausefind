# Data sources

## CUAD v1 (Contract Understanding Atticus Dataset)

- Source: https://zenodo.org/records/4595826, by The Atticus Project. Paper: Hendrycks and others, "CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review", https://arxiv.org/abs/2103.06268
- Licence, in the Zenodo record: `"license": {"id": "cc-by-4.0"}` (https://creativecommons.org/licenses/by/4.0/).
- Fetched: 2026-12-31, the makers' smaller copy `data.zip` (18 MB) from https://github.com/TheAtticusProject/cuad, as one download.
- In this repo, all in `src/clausefind/data/`:
  - `model.json.gz`: word weights learned from the 408 learning contracts, and the makers' one-line description of each kind of clause. It holds single words and pairs of words that occur in at least 6 contracts, and no sentences.
  - `results.json`: scores on the 102 test contracts.
- **Not in this repo:** the contracts. They name real companies and people.
- Changes made: contracts were cut into passages, and word weights were computed.

## Made-up contracts

`supply.txt` and `licence.txt` were written for this demo. The companies in them do not exist.
