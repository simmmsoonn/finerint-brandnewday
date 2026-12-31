# FinePrint finance rules: context for Hans

**31 December 2026, after test round 10. Written by an AI assistant for Hans, at Dixon's request.** Paste this whole file into a new Claude chat to continue where we left off, or read it before opening the others.

## Do this next

**Round 10 is done and did not pass: 25 of 30, against a target of 27.** That is better than rounds 8 (21) and 9 (24), but it also failed point 3 of the standard.

**Hans chose version 12 as the final rules for the submission on 3 January 2027.** No new rules before then. Describe it as "tested on 30 cases, 25 passed, below our target of 27".

1. **Yohanes: move the code from version 6 to version 12** with [RULES_CODE_CHANGES.md](RULES_CODE_CHANGES.md). It has a building order for when time is short.
2. After the submission: decide what to do with the five causes below, and whether to write version 13 and run round 11.

Dixon's goal: keep going until at least **27 of 30** cases pass in one round.

**Hans approved all 17 changes, 124 to 140, on 31 December 2026,** before round 10 started. They were approved together, from a short summary, not the exact wording of each one. The three changes to the pass standard (C5) aren't numbered. Hans approved them separately the same day, also before round 10 started. The header of the rules file now says so too.

## The project

FinePrint is a goal-based due diligence agent for the Hong Kong AI Agents Challenge (Finance and Business Track, scenario 1). It covers loans, shares, start-ups, bonds, funds, cash, gold and alternatives. **The submission is due on 3 January 2027.**

| Who | Role |
|---|---|
| Dixon (`dixon-cloud`) and Hans (`HansFilbert13`) | Finance rules |
| Yohanes (`Zeatherx`) and Simmmsoonn | Backend and code |

## Where things stand

| Branch | What it holds | Approved by |
|---|---|---|
| `main` | Rule version 10 | Dixon merged it on 31 December. Hans approved changes 124 to 130 the same day |
| `finance/version-11` | Version 11, and the results of round 9 | Dixon gave a general go-ahead without reading the wording. Hans approved changes 131 to 136 |
| **`finance/version-12`** | **Version 12, the results of round 10, and everything above. Work here** | Dixon: same. Hans approved changes 137 to 140 |

- **Passed rounds: zero of ten,** with 292 tests. "Real lending or investment decisions" stays **No**.
- **No person has signed.** The reviews so far were done by AI.
- **Round 10 tested the rules file with SHA-256 `b1a50572...`.** After the round, only status lines about approvals and results changed, no rule. `split.py` in the kit therefore no longer accepts the current file.

## Results so far

| Round | Rule version | Cases that pass (target 27) | Why it failed |
|---|---|---|---|
| 7 | 9 | 27 under today's count, but this way of counting didn't exist yet. It failed the standard of that time | Holding companies (CK Infrastructure), life insurers (AIA) |
| 8 | 10 | **21 of 30** | One loss counted twice, small fines, and others |
| 9 | 11 | **24 of 30.** 23 of 29 without WellChange, which was a repeat from round 3 by mistake | See the next table |
| 10 | 12 | **25 of 30** | See the next table |

**The five cases that failed in round 10**

| Case | Both checks | Cause |
|---|---|---|
| Junee | Lend with conditions, both doubtful | A fee from one related company counts as normal EBITDA. Without it the core test fails |
| Top Wealth | Lend with conditions, both doubtful | Profit held in stock and unpaid bills passes L16, L17 and T3 |
| Boeing bond due 2034 | Sell, both doubtful | One open investigation plus weak payer ratios gives Sell, whatever the spread and cash say |
| JPMorgan Pacific Technology | Hold, both doubtful | F6 has no answer for an index younger than five years |
| ChinaAMC Digital Gold ETF (3418) | Hold / Buy | The rules don't say if fund checks apply to a gold ETF |

Each cause failed only one case in this round. **Before you fix one, show it on several companies.** Three other unclear points can also flip a decision: N1 for US insurers (Chubb), growth in the DCF (New Oriental) and long-term deposits as cash (JD.com). Details are in the [test log](test_log.md).

**The six cases that failed in round 9**

| Case | Both checks | Cause | Version 12 |
|---|---|---|---|
| Las Vegas Sands bond | Sell, both say the evidence doesn't support it | A covenant waiver that had ended still counted as High | Fixed (139), becomes Hold |
| ChinaAMC CSI 300 ETF (3188) | Buy / Hold | F4 didn't say which funds to compare | Fixed (138), becomes Hold |
| Regal REIT (1881) | Invest with conditions / Don't invest | The note on loan renewals was read in two ways | Settled (140), becomes Don't invest |
| WuXi Biologics (2269) | Sell, both doubtful | The DCF takes off spending on new plants but gives no growth for it | 137 helps other companies, but **WuXi stays Sell** (about -0.7% a year) |
| CK Asset (1113) | Sell, doubtful / no | The DCF leaves out HK$79bn to HK$90bn of joint ventures and stakes. E1 and E9 are hard on property groups | Not fixed. Only one company shows it |
| Studio City | Lend with conditions, both doubtful | T3 ignores planned building, so a loss-maker with much cash can pass | Not fixed. Only one company shows it |

## Changes 124 to 140, approved by Hans on 31 December 2026

Exact wording is in C1 of the [rules](due_diligence_agent_finance_reference_1.md). "Looser" means that a decision can get better.

| # | Change | Looser? | Weak point |
|---|---|---|---|
| **124** | Groups that earn through associates and joint ventures get a second core test with cash dividends | Yes, Lend with conditions at best | |
| **125** | Life insurer shares get a second look on operating profit before a Sell | Yes, Hold at best | |
| **126** | L9 leaves out customers' advances | Yes | |
| **127** | F3 adds all share lines and bonds of one company | No | |
| **128** | F6 needs an index named by the fund. Otherwise Hold at best | No | |
| **129** | Former managers under investigation count as High for 12 months after they left | Settles an open question | The 12 months are our own |
| **130** | A finished distressed exchange is Critical for 12 months, then High until three years | Yes | The three years are our own |
| **131** | One loss counts once, within limits | Yes | Also loosens some shares that later fell a lot |
| **132** | A small fine (5% of profit or less) is Medium | Yes | The 5% comes from an auditing standard. Changed one logged decision, WH Group |
| **133** | Insurers' operating profit must be after tax, borrowing costs and minority interests | No | |
| **134** | A value must beat the price by more than 5% to support a Buy | No | The 5% is our own |
| **135** | An owner's undrawn loan isn't a bank line | No | One company |
| **136** | Peers alone can't fail the core test | Rarely | |
| **137** | Second look for companies that are still building, Hold at best | Yes | Rests on logic. Later share prices don't prove it |
| **138** | F4 compares an index fund with the cheapest one on the same index | No, for index funds | |
| **139** | An ended waiver is Medium if the old limits are met again | Yes | Compared fully for two companies only |
| **140** | The note on renewals covers listed REITs | No | One REIT. Many Hong Kong REITs trade far below net assets, so it may give Don't invest often |

Version 10 also changed C5: the wording of point 1, the count of cases that pass, and **no fixed last round**. The stopping rule was changed after a failed round, and C5 says so openly.

**One mismatch to settle:** the header of the rules says that Dixon hasn't read the wording of the new changes. `RULES_CODE_CHANGES.md` says that he approved version 10 on 31 December. Ask him, and correct the header after round 10.

## How a round passes (C5)

1. Crucial figures are present, or the case ends in Hold or "for now", or the figures found already give the bad decision.
2. At least 25 of 30 full tests.
3. No wrong decision caused by a rule.
4. Two separate checks agree on at least 27 of 30.

**A case passes** if both checks agree, the evidence supports the decision, and point 1 is met. The evidence doesn't support it if one check says "no" or both say "doubtful". This rule was fixed in round 8. Keep it the same.

**Watch out:** in rounds 8, 9 and 10, point 3 failed although points 1, 2 and 4 were met. A round can reach 27 cases and still fail point 3. If that happens, report both.

## If you write version 13

1. Round 10 is recorded. Don't rename or drop it.
2. The causes are listed above. **Fix only what shows on several companies.** One company alone stays a known limit.
3. Make the branch `finance/version-13`. The next free numbers are **change 141** and **source [A129]**.
4. Before writing a rule, screen it on several companies, healthy and troubled, and list every decision that changes. The [version 12 screens](test_records/version_12/screens.md) show the form.
5. Let a separate agent review the draft. The last two reviews found 10 and 8 real problems.
6. Check every new name with `names.py` from the kit. Then freeze the rules, push the plan, and only then look at figures.

**Ideas that still need more companies:** stakes and joint ventures left out of a share's DCF (CK Asset), planned building in T3 (Studio City), a test of whether a REIT can repay its next loan (Regal), shop leases in L8 and L9 (DFI), the 8% floor in currencies with very low rates (Swiss Life), a loss and a sudden CEO exit at an insurer (Direct Line).

## Working rules

- **Never open HKEX websites** (hkex.com.hk, hkexnews.hk, hkexgroup.com) or mirror copies of them with automated tools. Don't get around a site that blocks access.
- Use only documents and news from before the test date.
- A figure that you can't find is "not found". Never fill a crucial figure with an estimate, unless the rules allow it.
- Lending is Hong Kong only. Gold is the only commodity. No wider scope.
- No rule changes during a round, and no replacement of a case after the plan is pushed.
- AI reviews are recorded as AI reviews. **Never sign C2 or C3 as a person.**
- Write plain, short English with tables, and no em or en dashes.
- Never put keys or private emails in this repo. It is public.
- Finance files go into `main` only after review. Don't edit backend code.

## Files

| File | What it holds |
|---|---|
| [due_diligence_agent_finance_reference_1.md](due_diligence_agent_finance_reference_1.md) | The rules. Open list in A14, sources in A15, changes in C1, pass standard in C5 |
| [test_log.md](test_log.md) | Every test, problem and limit of rounds 1 to 10 |
| [test_records/](test_records) | Plans and both checks of rounds 7 to 10, the kit of round 10, and the screens of versions 10 to 12 |
| [finance_review_pack.md](finance_review_pack.md) | Short version for the finance reviewers |
| [RULES_CODE_CHANGES.md](RULES_CODE_CHANGES.md) | What Yohanes must change in the code to reach version 12 |

Not in the repo, because this repo is public and the documents belong to others: `round_10_documents.zip`. Dixon has it and can send it. The kit can also download everything again.

## Still open

**Before 3 January**
- [x] Round 10: run on 31 December 2026, 25 of 30, not passed
- [x] Hans's decision on changes 124 to 140: all approved on 31 December 2026
- [x] Hans's decision on the three changes to the pass standard in C5: approved on 31 December 2026
- [x] Header of the rules file corrected after round 10
- [x] Rule version for the submission: **version 12**, chosen by Hans on 31 December 2026. Dixon still has to be told
- [ ] Yohanes: move the code from version 6 to version 12. The app itself has no measured accuracy yet

**Needs a person, can wait**
- [ ] Two qualified finance reviewers (C2), and the Listing Rules check by hand (A11, C3)
- [ ] Crystal International's 2023 annual report: read the audit opinion and look for pledged shares
- [ ] A real or invented applicant for the bank statement method (A3.11)
- [ ] **11 January 2027:** HKMA's CR-G-2 consultation closes (A3.7)
- [ ] **15 January 2027:** comments on S&P's draft close (L3, L4, L13, L14)

## Limits to tell the judges

- The same kind of AI wrote the rules and did both checks. No qualified person confirmed the results.
- **Rules were changed between rounds after each failure, and the stopping rule was changed too.** A later pass would be weaker proof than a pass at the first try. Report all rounds.
- Companies with open reports were favoured, 30 cases is a small sample, and some later history was known before testing.
- The share of cases that pass isn't a price prediction rate, and it doesn't measure the app.
