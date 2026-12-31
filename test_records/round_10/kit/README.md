# Round 10 test kit

Everything needed to run round 10 on rule version 12. **No ratio has been worked out yet and no check has started.** The [plan](../plan.md) is fixed: don't change the rules, the cases or the peers until the round ends.

## Set up (once)

Copy this folder **out of the repo**, because the checkers must not read the test log or the test records. Python 3.10 or newer is needed. Change `REPO` if your copy of the repo is somewhere else.

```bash
REPO=~/finerint-brandnewday
git -C "$REPO" fetch && git -C "$REPO" switch finance/version-12 && git -C "$REPO" pull
cp -R "$REPO/test_records/round_10/kit" ~/fineprint_round10 && cd ~/fineprint_round10
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python split.py "$REPO"
export SEC_CONTACT="your own email"
venv/bin/python get.py all
mkdir -p check1 check2
```

- `split.py` stops if the rules aren't the frozen version 12.
- `get.py all` downloads the 165 documents (about 575 MB with their text). Run it again if some fail: it only fetches what is missing. The SEC asks automated users for a contact email. Use your own, and never put it in the repo.
- **If you have Dixon's `round_10_documents.zip` (172 MB),** unzip it here instead. It holds `dl/` and `txt/`, and pages that change, such as deposit rates, are then the ones seen on 31 December 2026.

## Run

1. **First check.** Start four separate agents with the prompt below, one for each group. They write to `check1`.
2. **Lock it:** `venv/bin/python count.py lock 1`. Add the fingerprint and the time to `plan.md` in the repo, and push, **before** the second check starts.
3. **Second check.** Four **new** agents, same prompt with `2` instead of `1`. They must not see the first answers. `count.py lock 1` has moved these to `locked/`.
4. **Lock it:** `venv/bin/python count.py lock 2`.
5. **Count:** `venv/bin/python count.py result`.
6. **Record:** `venv/bin/python count.py record "$REPO"` writes both check files and prints the table for `test_log.md`. Write the rest of the section by hand, in the same form as round 9. Record a failed round too.

| Group | Cases |
|---|---|
| A | 1, 2, 3, 4, 5, 6, 22, 23 |
| B | 7, 8, 9, 16, 17, 18 |
| C | 10, 11, 12, 13, 14, 15 |
| D | 19, 20, 21, 24, 25, 26, 27, 28, 29, 30 |

On Dixon's Pro plan, one check of 30 cases used about 30% of the 5-hour limit.

## Prompt for each agent

Replace `FOLDER` with the full path of your copy, `N` with 1 or 2, `X` with the group letter and `CASES` with its cases.

```text
You are checker N. Read FOLDER/brief.md first and follow it exactly. Your output folder is FOLDER/checkN/ . Never open the folder locked/ or the other check folder, and never open test_log.md or test_records in the repository: this check must be blind. Your cases: CASES.
Work one case at a time and write each case file as soon as it is done. Be economical: search the text files instead of reading whole documents. The decision must be one from table A2.7. Judge separately from the rules whether the evidence available on the test date supports the decision: yes, doubtful or no. Say "no" or "doubtful" freely, with the reason, and if a rule caused it, name the rule. Don't polish the results: a wrong decision found now is useful.
When finished, write checkN/summary_X.json: a JSON list with one object per case and exactly these keys: case (number), entity, decision (exact words from A2.7), row, key_figures, high_families, warnings, crucial_missing, full_test (true/false), evidence_supports ("yes", "doubtful" or "no"), why_supported_or_not, rule_problems. Keep each text field under 90 words, no em or en dashes. Validate that it parses. Your final message should only say that the file is written and name any case you couldn't finish.
```

## How a case is counted

The same as in rounds 8 and 9. A case passes if all three are true:

1. Both checks give the same decision.
2. The evidence supports it. It doesn't if one check says "no", or if both say "doubtful". One "doubtful" alone still passes.
3. The rule on crucial figures is met: nothing crucial is missing, or the case ends in Hold or "for now", or the figures found already give the bad decision. `count.py` can't judge this. It lists the cases to look at by hand.

**Target: 27 of 30.** The round also has to meet the four points in C5. `count.py result` shows them.

## Files

| File | Use |
|---|---|
| `brief.md` | Instructions that every checker reads first |
| `cases.md`, `peers.md` | The 30 cases and the fixed peers, the same as in the plan |
| `sources.json` | Name and web address of all 165 documents |
| `get.py` | Downloads documents. Refuses HKEX sites and the mirrors we know |
| `split.py` | Cuts the frozen rules into short files |
| `g.py`, `pg.py` | Search in a document, and print the number lines of a page |
| `yh.py`, `fin.py` | Prices and betas from Yahoo Finance, and calculators. Check what a function does before you rely on it |
| `names.py` | For the **next** round: shows if a name was ever used. Round 9 repeated a company because this was missing |
| `count.py` | Locks, counts and records the checks |

## Known gaps in the documents

- **Case 10, Sunny Optical:** the report is dated 30 April 2025, so the test date is 30 May 2025.
- **Case 7, Chiyu:** the disclosure for March 2025 (`c7_ds2503`) was probably public before 30 May 2025, but this isn't confirmed.
- **Cases 22 and 23:** no release from a rating agency, only news stories and the companies' filings. The Boeing exchange offer (`c22_boeing_424b3_20241118`) is later than the test date: use it only for the terms of the bond.
- **Case 25:** the newest annual report found is for the year to September 2025.
- **Case 28, ChinaAMC Digital Gold ETF:** listed in May 2026, so there is no annual report yet.
- **Case 29, Apollo:** the result of the November 2026 repurchase offer wasn't on the SEC site yet.
