# FinePrint finance rules: context for the next person

**30 December 2026, after test round 7. Written by an AI assistant for Dixon and the team.** Paste this file into a new Claude chat, or read it before opening the others.

## Where things stand

- **The project:** FinePrint is a goal-based due diligence agent for the Hong Kong AI Agents Challenge. It covers loans, shares, start-ups, bonds, funds, cash, gold and alternatives. **The submission is due on 3 January 2027.**
- **Rules:** version 9, frozen. Hans approved it, and said that Dixon approves too. **Dixon: please confirm this yourself.**
- **Testing:** seven rounds, 202 tests, **zero passed rounds**. Testing has stopped.
- **Backend:** still on rule version 6 (`backend/config/settings.yaml`).
- **Real decisions:** the rules aren't ready for these. No qualified person has checked or signed them.

## Round 7 in numbers

| Measure | Result | Pass standard met? |
|---|---|---|
| Decisions supported by the evidence on the test date (AI review) | 28 of 30 (93%) | **No.** One is wrong and one is probably wrong because of a rule |
| Full tests | 26 of 30, strict count | Yes |
| Two separate AI checks agree | 29 of 30 | Yes |
| A missing crucial figure ends in Hold or "for now" | Two cases didn't | **No, read strictly** |

The 93% isn't a price prediction rate, and it doesn't measure the app, which runs older rules.

## Files

| File | What it holds |
|---|---|
| [due_diligence_agent_finance_reference_1.md](due_diligence_agent_finance_reference_1.md) | The rules. Open list in A14, change list in C1, pass standard in C5 |
| [test_log.md](test_log.md) | Every test from rounds 1 to 7, with problems, limits and sources |
| [finance_review_pack.md](finance_review_pack.md) | Short version for the finance reviewers |
| [test_records/round_7](test_records/round_7) | The plan and both separate checks for round 7, as they were written. Known errors in them are listed in the test log |

## What can be fixed

**None of these is approved.** The ideas are starting points, not agreed wording. A fix needs approval from Hans and Dixon, and tests on several companies, healthy and troubled.

### Fix first: these gave a wrong or doubtful decision

| Problem | Where | Idea to test | Test it on |
|---|---|---|---|
| **Holding companies get a wrong No lend.** CK Infrastructure received HK$5.4bn cash from joint ventures and associates, but EBITDA leaves it out | A3.2 | If the core test fails without these cash dividends and passes with them, give Lend with conditions or send it to a person. Count only cash received, over more than one year | Other holding, property and utility groups, and a troubled one whose dividends stopped |
| **Life insurers get a doubtful Sell.** AIA: future profit on policies already sold is left out | A4.9 | Use operating ROE, or price to embedded value, as one of the two methods for life insurers | Prudential, Manulife, China Life, Ping An, and a weak life insurer |

### Smaller rule gaps

| Problem | Where | Idea to test |
|---|---|---|
| An active fund whose benchmark isn't clear (Schroder) | A8.2, F6 | Say what replaces it, or write that the answer is Hold |
| One company held through two share lines (BYD in 2845) | A8.2, F3 | Say that the lines are added together |
| Former managers under investigation (CNOOC, China Construction Bank) | A2.5 | Say if they count. CNOOC changes from Buy to Hold if they do |
| A distressed exchange that is finished (Vedanta) | A7.5 | Say how long it stays Critical |
| A small regulator's fine holds a share at Hold (Genting) | A2.5 | Say what counts as proof that the fault is fixed |
| Loss-making growth companies nearly always fail (Oxford Nanopore, Klaviyo, Figma) | A2.2, A5.4 | Be careful. Loosening this would also loosen Allbirds, which later lost 80% |
| Holding company DCF is unstable (CK Hutchison) | A4.7 | Say how to treat associates |
| Customer advances count as debt in L9 (Kinetix, ChowChow, Lenovo) | A3.3 | Read the source of the 70% line before changing it |
| Paper gold is an unprotected claim on the bank | A9 | Show it as a risk |
| Private credit funds and Hong Kong REITs may nearly always be High | A10.2 | Test more funds and REITs before changing a level |

**One-company limits stay limits.** Rules 121 and 122 were withdrawn for that reason. Older limits are in the test log, after rounds 5 and 6.

### Backend (Yohanes)

- [ ] Move the code from rule version 6 to version 9. Every change after version 6 starts at number 68 in C1
- [ ] Run some logged cases through the app and compare the decisions. **The app itself has no measured accuracy yet**

## What is still open

**Decisions for Hans and Dixon**
- [ ] **Keep version 9 for the submission?** The AI's suggestion: yes. Show a warning for holding companies and life insurers, and send those cases to a person. Both problems rest on one company so far, and there is little time to test a fix
- [ ] **What happens to testing?** C5 stops after round 8, so two passed rounds are no longer possible. Running more rounds means changing C5. If you do, say openly that it was changed after a failed round

**Needs a person**
- [ ] Two qualified finance reviewers to check and sign (C2). The AI reviews don't count as this
- [ ] Listing Rules check by hand (A11, C3). The HKEX sites don't allow automated access
- [ ] Reviewers to approve the levels that are our own judgement (list in A14)
- [ ] Open Crystal International's 2023 annual report by hand, and check the audit opinion and share pledges
- [ ] Test the bank statement method on a real or invented applicant (A3.11)
- [ ] Find real cases for the formulas in A13.6 that have no test yet

**Team**
- [ ] Update the PRD to match the rules: the IDs, and the decisions in A2.7
- [ ] Decide who updates the Base Rate, fees and rule limits
- [ ] Decide if this repository should stay public

**Dates to watch**
- [ ] **11 January 2027:** HKMA's CR-G-2 consultation closes. Recheck A3.7 when the final text is out
- [ ] **15 January 2027:** comments on S&P's draft close. Recheck L3, L4, L13 and L14 when it is final

## How to continue without breaking the tests

1. **Don't change a rule to suit one company.** Test it on others in different sectors, and list every decision that changes.
2. **Fix rules only between rounds.** Pick new companies and peers before looking at any ratio.
3. **Use only documents and news from before the test date.**
4. **If a crucial figure is missing, write "not found".** The case ends in Hold or "for now". Never fill it with an estimate.
5. **Run two separate checks,** and lock the first before reading the second.
6. **Don't open HKEX sites with automated tools,** use mirror copies of their filings, or get around a site that blocks access.
7. **Next free numbers:** rule change 124, source [A126].

## Limits to tell the judges

- The same kind of AI wrote the rules and did both checks. No qualified person confirmed the results.
- Companies with open reports were favoured, and 30 cases is a small sample.
- Some later history was known before testing.
