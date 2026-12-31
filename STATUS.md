# Status

**State:** done.

**Tests:** `uv run pytest` from a clean copy: 22 passed.

**Demo:** `uv run clausefind demo`, offline, about a second, writes `demo/index.html`.

| Criterion | Evidence |
|---|---|
| 1. Passages and chances | `test_finds_the_right_passage`, `test_answers_are_well_formed` |
| 2. Missing clauses | `test_names_the_usual_clauses_that_are_missing`; right 517 of 570 times on the test contracts |
| 3. Taken out or put in | `test_taking_a_clause_out_is_noticed`, `test_putting_a_clause_in_is_noticed` |
| 4. Beats simple search | `scripts/study.py`: 94.4% against 53.8% |
| 5. There or not | 89.9% against 79.7% and 70.1% |
| 6. Files | `test_commands` |
| 7. No advice, no real text | `test_commands`, `test_the_model_holds_no_passages`, `test_demo_page_is_self_contained` |

The page was viewed at 1000 and 500 pixels wide.

**Known gaps**

- Not compared with a large language model.
- Plain English text only. With its lines broken at 80 characters, each demo contract gained or lost one clause.
- The test contracts had been used once before the build, to measure a word search for the brief.
- The first run of the scoring script stopped with an error before it read a test contract. The finder was the same in both runs.
