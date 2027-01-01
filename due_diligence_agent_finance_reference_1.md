# Finance Reference for the Goal-Based Due Diligence Agent

**Hong Kong market · 1 January 2027 · Companion to PRD version 1.11**

This file joins the investment workflow, the ratios, the warning levels and the Hong Kong rules. It covers the three version 1 goals and five later instruments.

> **Rule version 13, 1 January 2027.** It adds changes 141 to 147, listed at the end of C1. None of them changes a ratio's formula, a warning level or a decision table. **Hans approved them on 1 January 2027,** from a summary, and asked for them to be added to this file. **Dixon approved them too,** as Hans told us on 1 January 2027. Version 13 hasn't been through a test round. In the app's own rule tests, removing or adding trend warnings (141) and dating the user's price (143) changed 0 of 287 results. The paragraph "Rule version 12" below describes the last version that was tested in full.

> **Two files work together.** The [PRD](PRD_Goal_Based_Due_Diligence_Agent.md) says what to build. This file holds every formula, warning level and rule. Section numbers start with **A** or **C** so the PRD can point to them. "PRD section 8" or "R9" means the PRD.

> **Not signed off yet.** An AI assistant compared the levels and rules with professional sources. No qualified person has approved them. Reviewers sign in part C. **Section C4 shows how well each part has been checked.**

> **Rule version 12, 31 December 2026.** It adds four changes after round 9 (C1). Dixon told the AI assistant to go ahead without asking for each approval, and hasn't read the wording yet. **Hans approved changes 124 to 140 and the changes to C5 on 31 December 2026, before round 10,** from a short summary, not the exact wording. Frozen means no formula, level or decision rule changes during a test round. It doesn't mean a qualified person has signed it off. Section C5 has the terms, including the standard for passing a test round. Rounds 1 to 9 ran 262 tests under older versions, and none passed. **Round 10 tested version 12 on 30 cases and did not pass: 25 of 30, against a target of 27.** **On 31 December 2026, Hans chose version 12 as the final version for the submission on 3 January 2027.** On 1 January 2027 he had version 13 added. Final means that no rule changes before the submission. It doesn't mean that the rules passed or are signed off.

**What this file is ready for**

| Use | Ready? | What is missing |
|---|---|---|
| **Building the calculator and agent** | Yes, but keep every level easy to change | The PRD, specification, build plan and backend must match version 13 of this file. They were built for version 12, so changes 141 to 147 still need checking |
| **Internal testing and a labelled demo** | Yes | Say that the rules aren't signed off |
| **Real lending or investment decisions** | **No** | **1.** Two passed test rounds under the standard in C5: **zero** passed after round 10. **2.** Two qualified people's signatures (C2): two AI reviews are recorded, but no person has signed. **3.** The Listing Rules check by a person (C3): not started |

### Contents

- [A0. How to use this file](#a0-how-to-use-this-file)
- [A1. The shared workflow](#a1-the-shared-workflow)
- [A2. Calculation, severity and decision rules](#a2-calculation-severity-and-decision-rules)
- [A3. Lender: "Will we be repaid?"](#a3-lender-will-we-be-repaid)
- [A4. Listed equity: "Is the return worth the risk at this price?"](#a4-listed-equity-is-the-return-worth-the-risk-at-this-price)
- [A5. Start-up: "Are the claims true, and can this become large?"](#a5-start-up-are-the-claims-true-and-can-this-become-large)
- [A6. Cash and equivalents](#a6-cash-and-equivalents)
- [A7. Fixed income](#a7-fixed-income)
- [A8. Funds and ETFs](#a8-funds-and-etfs)
- [A9. Commodities: gold](#a9-commodities-gold)
- [A10. Alternatives](#a10-alternatives)
- [A11. Hong Kong Listing Rules and related law](#a11-hong-kong-listing-rules-and-related-law)
- [A12. AI and compliance rules](#a12-ai-and-compliance-rules)
- [A13. Real test values](#a13-real-test-values)
- [A14. Still open](#a14-still-open)
- [A15. Sources](#a15-sources)
- [C. Pre-check record and sign-off sheet](#c-pre-check-record-and-sign-off-sheet)
  - [C1. Warning levels changed by the pre-check](#c1-warning-levels-changed-by-the-pre-check)
  - [C2. Finance reviewer sign-off](#c2-finance-reviewer-sign-off)
  - [C3. Rulebook sign-off](#c3-rulebook-sign-off)
  - [C4. Accuracy check, 29 December 2026](#c4-accuracy-check-29-december-2026)
  - [C5. Rule freeze](#c5-rule-freeze)

## A0. How to use this file

**Reading order for a run:** pick the goal, follow its seven-stage table, calculate the ratios it names, compare them with the levels, check the rules, run the news check (A2.5), then apply the decision table in section A2.4. For cash, bonds, funds, gold and alternatives, use section A2.6. End with the decision in section A2.7.

**Every ratio has an ID.** The workflow tables, the code and the report all use the same ID. IDs always carry a number, such as S1, so they don't get mixed up with the labels below.

| ID | Section | In PRD version 1? |
|---|---|---|
| **L** | A3. Lender | Yes |
| **T** | A3.10 Loan period checks | Yes |
| **E** | A4. Listed equity | Yes |
| **S** | A5. Start-up | Yes |
| **K** | A4.9 Banks | Yes, replaces L and most E ratios |
| **N** | A4.9 Insurers | Yes, replaces L and most E ratios |
| **M** | A5.2 Marketplace start-ups | Yes |
| **C** | A6. Cash | No, later phase |
| **B** | A7. Fixed income | No, suggested next goal |
| **F** | A8. Funds and ETFs | No, later phase |
| **G** | A9. Gold | No, later phase |
| **A** | A10. Alternatives. The ratios A1 to A5 always appear in section A10 | No, later phase |

**Labels**

| Label | Meaning |
|---|---|
| **V** | Checked against a regulator, government or statute source |
| **P** | Checked against a law firm or other professional source, not the original rule |
| **S** | Standard finance practice |
| **D** | Our own default. Not an official limit. An institution can change it (PRD R15) |

Numbers in brackets, like [A4], point to section A15.

## A1. The shared workflow

### A1.1 Seven stages, matched to the PRD

| Stage | PRD step (section 7) | What happens | Stop or go back if |
|---|---|---|---|
| **1. Frame** | Goal intake, Plan | Goal, question, date and assumptions are fixed | The company isn't confirmed (R2) |
| **2. Gather** | Gather | Documents collected from approved sources | A required document is missing: ask for upload |
| **3. Process** | Extract | Facts stored with unit, currency, period and page (R6) | A number has no source |
| **4. Value** | Assess | Ratios calculated by code (R9) | Inputs are missing or not meaningful |
| **5. Cross-check** | Cross-check | Sources and results compared (R7) | A key conflict is open: search again |
| **6. Risks** | Assess | Levels and rules applied (R8) | A Critical event is found |
| **7. Decide** | Report, Human review | One decision given (A2.7), a person makes the final call (R10, R11) | Citations don't support the text |

### A1.2 Where the agent looks

| Order | Source | Used for | Tier |
|---|---|---|---|
| **1** | SEC EDGAR, for companies that also file in the US | Audited reports, loan agreements | A |
| **2** | Company investor-relations site, where terms allow | Annual reports (A), interim results and announcements (B) | A or B |
| **3** | Regulators, courts, Companies Registry | Enforcement, charges, directors, judgments | A |
| **4** | Government statistics | Industry and economy | B |
| **5** | Rating agencies, licensed data | Credit views, prices, peers | C |
| **6** | Established news | Recent events, opposing evidence | C |
| **7** | Pitch decks, blogs, social media | Claims to test, never proof | D |
| **Any** | User upload | Anything the agent can't access | By document type |

**Share price entered by the user (D).**
- Accept it if the user gives the **price, currency, date and source**, such as Yahoo Finance. Treat it like a price from licensed data (tier C). It doesn't lower confidence just because the user typed it in.
- **Use the newest closing price on or before the test date.** Never use a price dated after the test date.
- **If it is older than the last trading day,** show its date and a warning. This includes suspended shares, which get no target price (A4.7).
- **Show price x number of shares beside it,** so that the user can spot a typing mistake.
- **If there is no price,** never guess one. The valuation can't be completed, and the existing rules decide.
- The app shows a link to the price page, but doesn't collect prices from a website whose terms forbid it.

**HKEX websites are not accessed automatically**, and mirror sites aren't used. Listed companies must also publish announcements on their own websites (Rule 2.07C) (P) [A15].

### A1.3 Hong Kong facts used in every run

- **Base Rate: 4.5%** since 10 December 2026. It is the higher of two figures: 0.5 points above the lower end of the US federal funds target range, or the average of the five-day moving averages of overnight and one-month HIBOR (V) [A27]. Refresh it on every run.
- **Trading costs per side for shares** (P) [A28]:

| Charge | Rate | On HK$100,000 |
|---|---|---|
| Stamp duty | 0.1% | HK$100.00 |
| Trading fee | 0.00565% | HK$5.65 |
| SFC levy | 0.0027% | HK$2.70 |
| AFRC levy | 0.00015% | HK$0.15 |
| **Total** | **0.1085%** | **HK$108.50** |

A purchase and a sale cost **HK$217 (0.217%)** before broker and settlement charges. ETFs pay **no stamp duty** (V) [A11].

### A1.4 Crucial documents to ask for (D)

If one of these is still missing after the search, the app pauses and asks the user for it, with a link to the right page where there is one.

| Goal | Pause and ask for |
|---|---|
| **Listed equity** | Latest annual report, any newer interim report or results, the share price (A1.2), and the exchange rate if the accounts use another currency |
| **Lender, SME** | Latest audited accounts, or 6 months of bank statements if there are none. A list of existing debts. The loan amount and purpose |
| **Lender, large company** | Latest audited group accounts, any newer interim report or results, debt due dates, and the loan amount and purpose |
| **Lender, bank or insurer** | Latest annual report, and the newest published capital or solvency figures |
| **Start-up** | Cash balance with its date, monthly spending, proof of signed and invoiced revenue, and the terms of this round |

- **Pausing never changes a result.** If the user can't give a document, the run continues, the item is "not found", and the existing rules decide (A2.3, A2.4, A3.11).
- **"None" is an answer.** A borrower without debts or a start-up without revenue can say so. Record it as the company's own claim.
- **If nobody has asked for a loan,** don't ask for its amount or purpose (A2.3).
- **The other papers** in A3.11 and A5 are still asked for, but they don't pause the run.

## A2. Calculation, severity and decision rules

### A2.1 Calculation rules

1. **Source:** every input keeps its value, unit, currency, period and page.
2. **Period:** use the last 12 months: latest full year + latest half-year - same half-year last year. Don't simply double a half-year for a seasonal business.
   - **First-quarter and nine-month results** can take the place of the half-year in this formula only if they are complete: income statement, cash flow statement and balance sheet, plus the same period of the year before.
   - **If they aren't complete,** use the newest period that is: the half-year, or else the full year. Never add an incomplete part-year figure to a full-year one. Show the newer figures beside the ratios, with their date, and say that they aren't included. If the newer balance sheet was found, also show L8 and L9 at that date, beside the main result. List a new loss or negative free cash flow as a risk.
   - **Rules that ask for newer figures still apply as written:** the one-loss rule (A2.2), the bank rules (A4.9), and the start-up ratios and public offers (A5).
3. **Averages:** ratios that mix a flow with a balance use the average of opening and closing balances. Leverage uses the closing balance.
4. **Currency:** use the average rate for income and cash flow, and the closing rate for the balance sheet.
5. **One-offs:** show reported and adjusted figures side by side, and list every adjustment. **For lending, the adjusted figure decides.** Leave out one-off gains, such as released provisions and sales of subsidiaries. Take out a one-off loss only if it used no cash and a source shows that it won't repeat. Take impairments of fixed assets, land use rights and goodwill out of EBITDA and list them, because they work like depreciation. Inventory write-downs stay in (A3.2). Banks and insurers follow A4.9.
6. **Leases:** net debt includes lease liabilities. Under Hong Kong standards most rent sits below EBITDA. Under US GAAP, operating lease rent is an operating cost and operating lease liabilities are shown separately from debt. So add those liabilities to debt **and** add operating lease cost back to EBITDA before comparing with a Hong Kong reporter. (S)
7. **HKFRS 18:** applies to years starting on or after 1 January 2027, with the prior year restated. It changes how the income statement is laid out, so never compare "operating profit" across the change without using the restated figure. (P) [A1]
8. **Bad inputs:** if the figure a ratio **divides by** is zero or negative, such as EBITDA in L3 and L4, earnings in P/E, or equity after perpetual securities in L8, return "not meaningful", never a number. It never counts as Healthy. If a ratio's own section gives another result, use that one. If only the **top** figure is negative, as in L1, L2, L13, L16 and T3 when EBITDA is negative, calculate the ratio. A negative result is below every minimum.
9. **Missing inputs:** return "not found". Never fill in an estimate silently.
10. **Rounding:** round only for display, not inside a calculation.
11. **Sector exceptions:** don't use EBITDA, current ratio or net debt ratios for banks and insurers. Use section A4.9.
12. **On the line:** a value exactly on a limit takes the better level.
13. **Maintenance capex:** use the company's own figure if it gives one. If not, use depreciation, but never more than total capex, and label it an **estimate**. Morgan Stanley's research team calls depreciation a solid proxy when it matches how long the assets really last [A62]. Show L1 with and without the estimate. Total capex means cash paid in the year. Assets taken on lease aren't included. (P)
14. **Bank lines:** count an undrawn line only if it is committed and doesn't expire within 12 months, as S&P does [A79]. If the report doesn't say, calculate L5 and L17 with and without the lines, use the figure with lines, and ask for proof. A missing word in a report never rejects a borrower by itself (section A2.4). An undrawn loan promised by an owner or director isn't a bank line. Leave it out of L5, L17 and T3, and show the result with it beside them, because an owner can stop paying when the company is in trouble. (D)
15. **Perpetual securities:** they sit in equity, but the company can still owe coupons and usually plans to redeem them. In L8, count them in full as debt and take them out of equity. Also show the reported figure and one with half counted as debt, because rating agencies often split them 50/50 [A80]. Counting them in full is our cautious choice. (D)

### A2.2 Severity (D)

| Severity | Rule |
|---|---|
| **Critical** | Could stop the decision by itself. Listed in sections A3.6, A4.9, A7.5, A10.3 and A11 |
| **High** | A ratio in the High column, or a finding that could change the next step |
| **Medium** | A ratio in the Warning column, or an unexplained conflict on a key number |
| **Low** | Worth noting, doesn't change the decision |

- **Count problems by family, not by ratio.** Ratios in one family measure the same thing. Each family gives **one** finding, at the level of its worst ratio.
- **Warnings in three or more families count as one High.** Count only families whose worst finding is a Warning. This High counts as one more family. Together with a High in any other family, it makes two.
- **Levels marked with an asterisk (\*) have no professional benchmark.** They are capped at Warning and don't count towards the rule above. Approving a group in C2 approves the cap. A level becomes High only if it is added to the exceptions below. **If a ratio's High column has an asterisk, its Warning column is treated the same way:** both are shown as Warnings, and neither counts towards the three families.
- **First exception, approved by Hans:** bank deposits down more than 10% in a quarter are High (K7), although the 10% line has no benchmark. A fall that size counts as a large withdrawal.
- **Second exception, approved by Hans:** a gold price at 2.0x or more on G3 is High. The 2.0x line is our own, but it rests on published research and our own price test (A9.5).
- **Third exception, approved by Hans after round 1:** K4 above 4%, S7 above 50%, F4 above 0.5 points (unless it rests on only one or two similar funds, A8.2), F6 below 0, G1 above 6%, A2 above 25% and K8 above 50% are High, although none has a benchmark. Capped at Warning, they hid clear problems.
- **Fourth exception, approved by Hans after round 2:** K9 above 80%, S8 in its High column and F1 in its High column are High, although none has a benchmark.
- **Fifth exception, added in version 6:** L18 in its High column is High, and so is a bank's quarterly loss with a dividend cut of half or more (K7), although neither has a benchmark.
- **Sixth exception, added in version 7:** L19 above 50% is High, although it has no benchmark.
- **K9's Warning counts** towards the three families above, although it has no benchmark. Every other asterisk Warning still doesn't.
- **Apart from these six exceptions,** a ratio without a benchmark can never make its family High.
- **Any High finding means the case can't pass without conditions** (section A2.4). One ratio alone never stops a case, except the core tests.
- **High findings in two or more families give the bad decision:** No lend, Sell or Don't invest. This doesn't apply to **loans to ordinary borrowers**, where only a Critical event or a failed core test gives No lend. It still applies to loans to banks and insurers. It also doesn't apply to cash or gold, where the worst result is "with conditions" or Hold unless a core test fails. A High news event that isn't confirmed doesn't count.
- **Refinancing exception for L1.** L1 assumes every loan due is repaid from one year's cash. Strong companies refinance instead. If L16 is 1.00x or more **and** L17 is 1.2x or more, a low L1 counts as a Warning, not High. Always report it.
- **Strong borrower exception.** A strong borrower meets all three: L16 stays at **1.50x or more in the Downside case**, L8 is Healthy, and L17 is **1.00x or more** in the base case. Then a low L1 counts as a Warning, and an L17 below 1.00x in the Downside case doesn't add conditions. Such a company can cut growth spending or dividends, or borrow again. It uses only levels already in this file.
- **A real loan condition beats our default.** If the company's own covenant is known, use it: within 10% of the limit is Warning, breached without a waiver is Critical.

**Families**

| Goal | Family | Ratios |
|---|---|---|
| **Lender** | Repayment | L1 |
| | Interest cover | L2, L13, L16 |
| | Debt load | L3, L4, L8, L9 |
| | Short-term cash | L5, L6, L7, L17 |
| | Security | L10 |
| | Customer reliance | L11, L19 |
| | Working capital | L12, L18 |
| | Currency | L14 |
| | Hidden debt | L15 |
| **All goals** | Recent events | News check (A2.5) |
| | Rules and governance | High findings from A5.4 and A11, and the auditor's report |
| **Listed equity** | Earnings quality | E1, E2, E3 |
| | Dividends | E4, E5 |
| | Dilution and control | E6, E8 |
| | Use of capital | E7, E9 |
| **Bank** | Capital | K1, K8 |
| | Funding | K2, K3, K9 |
| | Loan quality | K4 |
| | Profitability | K5, K6 |
| | Stability | K7 |
| **Insurer** | Solvency | N1 |
| | Profitability | N2, N3 |
| **Start-up** | Cash | S1, S2, S6 |
| | Unit economics | S3, S4, M4 |
| | Customer reliance | S5, S7 |
| | Growth | S8, S9 |
| **Bond** | Credit | B1, B2, B3, B5 |
| | Rate risk | B4 |
| **Fund or ETF** | Performance | F1, F6 |
| | Price | F2 |
| | Concentration | F3 |
| | Cost | F4 |
| | Size | F5 |
| **Alternatives** | Valuation | A1, A2 |
| | Borrowing | A3 |
| | Results | A4, A5 |

**Cash and gold have no families.** The rule about three Warnings doesn't apply to them. List each Warning as a risk.

An equity run on a normal company also reports the lender families Interest cover, Debt load, Short-term cash, Currency and Hidden debt.

**Rules and governance family.** It holds every High finding that comes from a rule instead of a ratio:
- late results, a dispute with the auditor, or late inside information (A11.1, A11.2)
- a qualified audit opinion or a going concern warning (A11.9), and an auditor's resignation (A2.5)
- large loans or guarantees to others, share pledges, and a loan condition on the controlling holder that is close to breach (A11.2)
- too few shares in public hands (A11.4)
- a founder's deal with the company, or IP that isn't assigned to it (A5.4)

It counts as **one** family, however many of these are found. **One fact counts only once:** if it already makes a ratio High, such as guarantees in L15, count it there. If news reports one of these facts, count it here, not in Recent events. **Medium** rule findings are listed as risks and don't count as Warnings. **Critical** findings still stop the case by themselves.

**One loss counts once (D).** One loss can turn several ratios High together. Show every ratio with its own level, but count these as **one** High finding. Don't ask if the ratio would also be High at zero profit.
- **Operating loss, and no loans or bonds:** Interest cover (L2, L13, L16) and Use of capital (E9). This applies only if the operating loss got smaller compared with revenue. Compare the last two full financial years, without one-off gains. If newer part-year figures are published, the loss must also be smaller, compared with revenue, than in the same part of the year before. If a figure isn't known, if the loss stayed the same or grew, or if the company has loans or bonds, both count.
- **Net loss:** Dividends (E4), N3, K6, and K7 if the loss is the only part of K7 that is High. This applies only if the company made a net profit in the year before. After a net loss in both years, each family counts by itself.

A High with another cause still counts by itself, such as L3 or L4 when there are loans, L5, L8, L9, L17, E5, S1, S2, S8, falling deposits, or a news event. For loans to banks, the older rule in A4.9 stays.

**Trend flag (D).** Compare each ratio with the year before and with three years ago. Raise a Warning\* if it got worse by 25% or more in one year, or worse in each of the last three years, even if it is still Healthy. Example: interest cover falling from 8.0x to 3.1x. No professional benchmark was found for the 25%.

**Compare like with like (D).** For a ratio that uses debt, the trend flag needs the **same kinds of debt** in every year compared, such as loans, bonds, notes payable and leases.
- **If a kind of debt is missing from one year because it wasn't found,** look for it first. If it still isn't found, show both years, give no percentage and no trend flag, and list it as an open point.
- **If the accounts show that it was zero, the debt is new.** The comparison is fair and the trend flag applies. A real rise in debt must never be hidden.
- This changes only the trend flag. The ratio and its level always use all the debt found for the latest year.

### A2.3 Confidence (D)

A critical question is **open** if its status is conflicting, not found or no access.

| Confidence | Rule |
|---|---|
| **High** | No critical question is open, and every key finding meets the two-source or clean Tier A rule |
| **Medium** | One critical question is open, or a key finding rests on a single source |
| **Low** | Two or more critical questions are open |

**Critical questions**

| # | Lender | Listed equity | Start-up |
|---|---|---|---|
| **1** | Who exactly is the borrower, and who approved the loan? | Is this the right company, and is it trading or suspended? | Who owns the company, before and after the round? |
| **2** | What is the money for? | What do the latest audited accounts and audit opinion say? | Does the company own its product and IP? |
| **3** | What cash will repay it, and is it enough (L1)? | Does profit turn into cash (E1)? | How much cash is left, and for how long (S1)? |
| **4** | What is owed in total, and when is it due? | What is owed in total, and when is it due? | How much revenue is signed and invoiced? |
| **5** | Any missed payment, breach or winding-up action? | Any share pledge, connected deal or regulator action? | Are the founders' key claims proven? |
| **6** | What did the auditor say? | What are the price, share count and value under at least two methods? | What are the terms of this round? |
| **7** | If secured, is the asset already charged? | n/a | n/a |

The lender list follows HKMA's credit appraisal guidance [A2]. The other two follow the PRD checklists. For banks and insurers, question 3 uses K1 to K3 or N1. If there is no loan request, leave out "who approved the loan", question 2 and question 7, because they can't be answered. Every past case was tested this way.

**Question 4 is answered** when the company's own accounts or papers show its total debt and the amount due in the next 12 months. If later years are missing, label T3 an estimate (A3.10), but the question stays answered. A figure found only on a data site leaves it open.

**In a test with an invented loan,** question 2 and "who approved the loan" count as answered.

### A2.4 From findings to a suggested next step (D)

Read from the top and stop at the first row that fits. "High findings" are counted by family (A2.2).

| Finding | Lender | Listed equity | Start-up |
|---|---|---|---|
| **Critical event confirmed** | Do not progress | Do not progress | Pass |
| **High findings in two or more families (A2.2)** | Banks and insurers only: do not progress | Do not progress | Pass |
| **Core test fails** | L16 **and** L17 are both below 1.00x in the base case, or T3 fails on every allowed schedule, or the loan type isn't offered (A3.10): do not progress. For money owed to owners or directors, this row applies only if the core test also fails without that debt, or if the owner won't sign (A3.3) | Expected return after trading costs is below 0%: do not progress | A key claim is contradicted, or M4 is below zero: pass |
| **The core test can't be calculated** | L16 or L17 can't be worked out, or for a bank or insurer, K1 or N1 can't be found: hold for information | n/a | n/a |
| **Critical event possible but not confirmed, or a High news event not confirmed (A2.5)** | Hold for information | Hold for information | Hold. Also if a regulator has confirmed action against the main business |
| **Confidence is Low** | Hold for information | Hold for information | Hold |
| **Core test is borderline** | Only one of L16 and L17 is below 1.00x, or L1 is below 1.00x without the refinancing or strong borrower exception: send with conditions, including a refinancing plan | Expected return is above 0% but below the required return: watch | n/a |
| **Fewer than two valuation methods, or the methods disagree (A4.7)** | n/a | Watch, until a second method agrees | n/a |
| **Any High finding, or the downside case fails** | Send with conditions. Also if T1, T2 or T4 isn't met, T3 needs cash already held (A3.10), or a condition in A3.11 applies. Also if the core test passes only without an owner's loan (A3.3), or T3 passes only on a changed schedule or through the refinancing rule for strong borrowers (A3.10) | Watch | Progress only if conditions are met |
| **None of the above** | Send to approver | Progress to full research | Progress to partner meeting |

**Banks and insurers as borrowers.** L16 and L17 don't apply. The core test fails if K1, K2, K3 or N1 is below its legal minimum, or for a smaller bank, the ratio that takes the place of K2 or K3 (A4.9): do not progress. If K7 is High, the best possible step is "send with conditions".

**Groups that earn through associates and joint ventures.** If the core test or T3 fails on the group's own EBITDA, run the second test in A3.2 before giving No lend.

**Life insurers as shares.** If the expected return is below 0%, run the second calculation in A4.9 before giving Sell.

**Companies that are still building (D).** If the expected return is below 0%, run the second look in A4.7 before giving Sell.

**SMEs without accounts.** If there are no audited accounts and no bank statements, the step is "hold for information" (A3.11).

**Unproven bank lines.** Use the figure with lines to pick the row. If the figure without lines would give a worse row, the best possible step is "send with conditions", and the condition is proof that the lines are committed.

**Why the lender test uses two ratios.** L16 asks if the business can pay its interest from its own cash. L17 asks if it can get through the next 12 months. Failing both means it depends on new money to survive. Failing one can be managed with conditions. Section A13.7 shows three real companies.

**Why the equity test uses the required return.** Under the CFA approach, a share looks undervalued only if its expected return is higher than its required return [A61]. Section A4.7 has the steps.

**When the downside case fails.** For a lender, see A3.5. For equity, it fails if the **bear case** gives a yearly return below 0%.

**Why one High is enough.** Credit Suisse had one High family a few weeks before it was taken over, and the older rule let it through (A13.8).

**Why a failed core test comes before open questions.** Missing information, or news that isn't confirmed, can't rescue a result that already fails. News can only make a result more cautious (A2.5). Before version 3, a clearly expensive share could show Hold only because two questions were open.

**Start-ups and regulators.** If a regulator has confirmed action against the company's **main business**, such as a fine or a ban, the step is **Hold** ("Don't invest for now") at best, until the new rules or the outcome are known. The action must still be open, or still limit the main business. An audit or inquiry is judged under A2.5, but isn't confirmed action by itself.

A person can override any suggestion, with a reason (R11).

### A2.5 News check (D)

Accounts are always months old. This check looks for what has happened since. It runs for every goal and instrument, after the ratios and before the decision.

**1. Search**
- **Who:** the company, its controlling shareholder, key directors, guarantors and main lenders. For a fund, deposit or gold product, also the manager, bank and custodian.
- **How far back:** 12 months, plus anything older that is unresolved, such as a lawsuit. For a distressed exchange, look back three years, even if it is finished (A7.5).
- **How:** search in English and Chinese, by company name and by event name. Look for good news as well as bad. Confirm that each article is about the right entity. Also read the notes on legal proceedings and on events after the year end in the company's own filings.
- Industry news is background only.

**2. Record events, not mood.** An event has a date, a named party and something that can be checked, such as "asked lenders for a waiver". Overall tone can be described in one line, but it never affects the decision.

**3. Rate the source**

| Source | Examples | What it can do |
|---|---|---|
| **Official** | Company announcements, regulators, courts | Confirm an event alone. A rating agency confirms only its own rating action. A named company statement quoted by reliable news counts, but only for what the company admits |
| **Reliable news** | Reuters, Bloomberg, SCMP, Financial Times, The Edge | One report makes an event **possible**. Two independent reports make it stronger, but still not confirmed |
| **Interested party** | Short sellers, rivals, a party to the lawsuit | A claim to test. Name the interest. It counts as **Medium** until an official source or independent reliable news confirms the evidence |
| **Not used** | Blogs, forums, social media, reposts with no named origin | Ignored |

**Count original reports, not copies.** Ten sites repeating one Reuters story are one source.

**4. Rate the event**

| Severity | Event |
|---|---|
| **Critical** | Any event in sections A3.6, A4.9, A7.5, A10.3 or A11 marked Critical |
| **High** | Asking lenders for a waiver or a restructuring, or for more time because a loan can't be repaid when due (see the notes below). Large deposit or fund withdrawals, or limits on them. An open regulator or criminal investigation into suspected wrongdoing by the company, its managers or its controlling shareholder. A fine, order or settlement, unless it is closed as described under Medium, or passes the size test below. Fraud claim with evidence. Auditor resigns, or reports a material uncertainty about going concern. A confirmed consumer boycott, or products removed from sale, in a main market. CEO or CFO leaves suddenly. Rating cut below BBB-. Rating at BBB- or Baa3 placed on review for a downgrade, also called CreditWatch negative or Rating Watch Negative [A121]. Coupon deferred as the terms allow (A7.5). Loss of a main customer or licence |
| **Medium** | Profit warning, a rating cut of any size that stays at BBB- / Baa3 or above, ordinary lawsuit, planned management change. A fine, order or settlement that is closed, if an official source says the fault is fixed and no limit on the business remains. A merger review. A tax or local inspection, until a charge or a claim against the company is reported |

- **Waivers and renewals:** a waiver counts while it runs and for 12 months after it ends, unless it passes the test for ended waivers below. A renewal is routine, and only listed, if it was agreed before the due date, L17 is 1.00x or more, and no waiver ran in the last 12 months, unless that waiver is Medium under the test below.
- **Ended waivers (D).** A waiver of a loan condition that has ended is **Medium**, not High, if all four are true:
  1. A company report or official filing dated after it ended says that the borrower meets its loan conditions.
  2. For **every** condition that was waived, the latest figure is also inside the limit that applied **before** the waiver, not only inside a looser one. If the company doesn't publish the latest figure, work it out from its accounts, in the most cautious way, and label it an estimate. If an old limit isn't known, or a figure can't be worked out, the waiver stays High.
  3. Since it ended, the company hasn't asked for a new waiver, a restructuring, or more time because a loan can't be repaid when due. The latest auditor's report has no going concern paragraph.
  4. L16 and L17 are both 1.00x or more for the company being tested.

  A waiver at a subsidiary that is in the group accounts counts as the group's event, and the same test applies.
- **Listed REITs:** the note on renewals applies to them too. When someone buys units of a REIT (A10), work out L16 and L17 and show them. They then set no level of their own, but they decide if a renewal is routine and if an ended waiver is Medium. When the REIT is the borrower or must repay a bond, L16 and L17 count in full, as in A2.4 and A2.6.
- **L17 for the note on renewals:** for every company, work it out after the renewal, so that the renewed loan is due on its new date.
- **Size test for fines (D).** A fine, order or settlement that isn't closed is **Medium**, not High, if all three are true. This also applies if it is reported but not yet confirmed, as long as the amount is known. It doesn't apply to start-ups, where it stays High and the note on regulators in A2.4 also applies.
  1. All penalties confirmed or reported in the last 12 months, plus older ones that are still open, add up to 5% or less of the average yearly profit before tax of the last three years. If that average is zero or negative, or if an amount isn't known, the event stays High. The 5% is an example of a size limit in the auditing standard ISA 320 [A127].
  2. It doesn't stop or limit the main business, and none of the company's own licences was lost, suspended or shortened.
  3. It isn't about fraud, false accounts, bribery or money laundering by the company or its managers. A fine for weak checks against money laundering counts as being about money laundering.
  An open investigation has no size test. It stays High.
- **Former managers:** an investigation into someone who left the company, or its controlling shareholder, more than 12 months before it was announced is **Medium**. This applies only if that person no longer holds a post at either of them and no longer controls either of them. It is High if an official source or the company says that the company itself is under investigation, that its accounts are affected, or that it lost money because of that person. If only reliable news says so, it is a High event that isn't confirmed (step 5). Anyone who left later than that counts as a current manager.
- **The cost of a fine still counts in the ratios,** even if the event is Medium. Put any part not yet paid and not yet provided for in the accounts into the cash uses in L17, or for a bank or insurer, show its size against capital.

**5. Effect on the next step.** News can only make the result more cautious. Good news is reported, but it never cancels a failed ratio.

| Event | Effect |
|---|---|
| **Critical, confirmed by an official source** | Do not progress (start-up: pass) |
| **Critical or High, reported but not confirmed** | Hold for information, and ask the company |
| **High, confirmed** | Counts as one High finding. The best possible step is "send with conditions", "watch", or "progress only if conditions are met" |
| **Medium** | Listed as a risk. No change by itself |

**6. Show it.** For each event: date, original source, link, severity, which ratio or risk it affects, the company's reply, and whether it changed the step. If nothing is found, write "no relevant news found", never "no risk".

**When testing on past cases,** use only articles published before the test date.

### A2.6 Next step for cash, bonds, funds, gold and alternatives (D)

Same logic as A2.4: read from the top and stop at the first row that fits. These goals belong to later phases.

| Finding | Suggested step |
|---|---|
| **Critical event confirmed** | Avoid |
| **Core test fails** | Avoid |
| **Critical event possible, or a High news event not confirmed** | Hold for information |
| **Two or more of the questions below have no answer** | Hold for information |
| **The core test can't be calculated**, for example no target weight for gold | Hold for information, and ask for the missing input |
| **High findings in two or more families (A2.2).** Not for cash or gold | Avoid |
| **Any High finding, a deposit above the protection limit, or a gold purchase that would move the holding more than 10 points above its target weight** | Progress only with conditions. For gold above its target weight, the condition is to buy less. If G3 is High, the condition is to wait until it is below 2.0x |
| **None of the above** | Progress. List every Warning |

| Instrument | Core test fails if | Questions that must be answered |
|---|---|---|
| **Cash** | The money is needed before the term ends, or must be fully protected and isn't. **Always ask if full protection is needed** | Who holds the money? Is it protected, and up to how much? When can it be taken out? |
| **Bond** | B1 is below 1.0x, or the issuer fails both L16 and L17 (for a bank or insurer, its core test), or **B5 is High**. Three exceptions are listed below | Who must repay? Where does it rank? What cash repays it? Can payment be deferred? How long will the buyer hold it? |
| **Fund or ETF** | It isn't authorised for this buyer and no exemption applies, or it is a **leveraged or inverse product** held for more than one day | What does it track or hold? What does it cost? Who is the custodian? |
| **Gold** | No level leads to "avoid". The target weight must be known, or the step is "hold for information" | Who owes or stores the gold? What is the full cost to buy and sell? What is the target weight? |
| **Alternatives** | The buyer doesn't qualify, the manager has no licence it needs, or **TVPI is below 1.0x after year 6** (not for a fund that never closes). **A fund that never closes** fails if its net yearly return since launch is below zero after three years or more | How old are the valuations? When can money be taken out? Is the fund still open to new money? What are net IRR, DPI and TVPI? (not for listed funds or bitcoin. For a fund that never closes, ask for its **net yearly return since launch** instead) |

- **A core test with several parts fails as soon as one part fails,** even if another part can't be calculated.
- **A government bond in its own currency** has no B1 test. Its core test is skipped.
- **A government-backed issuer** skips the L16 and L17 test and is judged on B1, if it is **wholly owned by the government** and a rating agency calls government support "almost certain". Still report both ratios. The bond isn't a government guarantee, so say that too.
- **A payer that earns through associates and joint ventures** and fails both L16 and L17 gets the second test in A3.2. If it passes that test, the best decision is **Hold**.
- **A distressed bond** (B5 High, a spread above 10 points) is **Sell**, unless the buyer is a distressed debt specialist. Then it is Hold at best.
- **If a deposit is above the protection limit,** the condition is to split it between banks. Money in an unprotected deposit counts as fully above the limit, and the condition is that the buyer accepts having no protection.
- **An alternative fund closed to new money** gives "Don't invest for now", unless an existing investor is offering a stake.
- **A money market fund** is tested as a fund (A8), not as a deposit.
- **A bitcoin ETF** must pass both the alternatives checks and the fund checks. The more cautious decision wins.

### A2.7 Decision output for every instrument (D)

Every check must end with **one decision** from this table. The steps in A2.4 and A2.6 give the reason. This table turns the step into the decision shown at the top of the report. It adds no new test or level.

| Instrument | Good | Middle | Bad | If information is missing |
|---|---|---|---|---|
| **Lending** | **Lend** | **Lend with conditions** | **No lend** | No lend for now |
| **Listed equity** | **Buy** | **Hold** | **Sell** | Hold |
| **Start-up** | **Invest** | **Invest with conditions** | **Don't invest** | Don't invest for now |
| **Cash and deposits** | **Deposit** | **Deposit with conditions** | **Don't deposit** | Don't deposit for now |
| **Bond** | **Buy** | **Hold** | **Sell** | Hold |
| **Fund or ETF** | **Buy** | **Hold** | **Sell** | Hold |
| **Gold** | **Buy** | **Hold**, or **Buy less** if the only problem is size. If G3 is High, **Hold**, not Buy less | **Sell** | Hold |
| **Alternatives** | **Invest** | **Invest with conditions** | **Don't invest** | Don't invest for now |

**Which column to use**

| Column | Step from A2.4 or A2.6 |
|---|---|
| **Good** | Send to approver, progress to full research, progress to partner meeting, progress |
| **Middle** | Send with conditions, watch, progress only if conditions are met, progress only with conditions |
| **Bad** | Do not progress, pass, avoid |
| **Information is missing** | Hold for information, hold |

If a start-up's key claim is contradicted, the decision is always "Don't invest".

**What the words mean**

- **Hold:** don't buy more. Someone who doesn't own it shouldn't buy yet.
- **Sell:** someone who owns it should consider selling. Someone who doesn't own it shouldn't buy. If trading is suspended, say that it can't be sold now.
- **With conditions:** no money goes out until every listed condition is met. Name at least one condition that can be checked. If no rule names it, write one that targets the High finding, with a figure and a date, and label it our own choice. For a deep discount (A2), use a written reason for the discount and the next independent valuation. For an active fund behind its index (F6), use a comparison with a cheaper index fund.
- **For now:** the decision can change once the missing information arrives. It isn't a finding that the investment is bad.

**Every decision shows five things:** the decision, the row that caused it, the two or three numbers behind it, what would change it, and the date. If information is missing, list it.

**Listed shares also show a target price** (A4.7). It never changes the decision.

**How the decision is shown**
- Write **"Model result:"** before it, such as "Model result: Buy" or "Model result: Lend with conditions".
- **With no loan request,** add **"covers the borrower only, not a specific loan"**.

**Disclosure note.** Every report carries this note close to the decision:

> We prepared this report on [COMPANY] with our own AI agent, as an independent student project, using public information and any documents provided. It is not investment advice and is not a recommendation to buy or sell any security. Prices are delayed and the figures may contain errors. The target range rests on the agent's assumptions and should be treated as an illustration.

For a lending report, replace everything after the first sentence with: "It is not lending or financial advice and is not an offer or approval of a loan. The figures may contain errors. The result rests on the agent's assumptions and should be treated as an illustration." If a report on a security has no target price, leave out the last sentence. **The note doesn't replace a qualified review or a licence** (A12).

**A person makes the final decision** (R11). A buy, hold or sell call for clients is likely to be high-risk AI use under the SFC circular (A12), so version 1 stays internal.

## A3. Lender: "Will we be repaid?"

### A3.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix the application type (SME or corporate), facility type, amount, currency, tenor, purpose and repayment source | Application form, intake, A3.11 | Lending question and assumptions |
| **2. Gather** | Collect the documents on the SME or corporate list, all borrowings, charges and guarantor accounts | A3.11, company site, Companies Registry, uploads. SEC EDGAR for companies that file there. **An SME's accounts must be uploaded** | Document list and gaps |
| **3. Process** | Clean EBITDA, build the debt list with dates, separate restricted cash | Section A2.1 rules | Base figures (A3.2) |
| **4. Value** | Calculate repayment, debt and liquidity ratios, then run the stress test | L1 to L19, sections A3.5 and A3.10 | Ratio table, three cases, loan period check |
| **5. Cross-check** | Compare purpose with actual spending, and charges with the registry | PRD section 8 contradiction types | Contradiction log |
| **6. Risks** | Check covenants, auditor, large exposures and Listing Rule events | Sections A3.6, A3.7 and A11 | Risk list with severity |
| **7. Decide** | Apply sections A2.4 and A3.11, and write conditions | Sections A2.4 and A3.11 | Next step, conditions, documents to request |

### A3.2 Base figures

$$\text{EBITDA} = \text{Operating profit} + \text{Depreciation} + \text{Amortisation}$$

$$\text{Net debt} = \text{Borrowings} + \text{Lease liabilities} - \text{Unrestricted cash}$$

$$\text{Free cash flow} = \text{Operating cash flow} - \text{Capital spending}$$

$$\text{Cash left after interest} = \text{EBITDA} - \text{Cash tax} - \text{Interest}$$

**Rules for these figures (added after round 1)**
- **Interest** always includes capitalised interest, in every ratio that uses it.
- **Unrestricted cash** leaves out developers' pre-sale deposits, even if the accounts show them inside cash. Take out restricted cash and any pre-sale money that the accounts say sits inside cash. If the accounts say neither, take out the full pre-sale deposits owed, but never more than the cash held, and label it an estimate.
- **Cash tax** means tax paid in the year. If it isn't found, use the current tax charge and label it an estimate. If the charge is higher than the tax paid, run the core test and T3 again with the charge. If either then fails, the best decision is **Lend with conditions**, and the condition is proof that the tax owed is paid or has a payment plan. List tax still owed as a risk.
- **EBITDA** doesn't add back inventory write-downs. Show the figure with them added back beside it.
- **EBITDA** also leaves out interest income, even if the company includes it in operating profit. It leaves out the share of profit from associates and joint ventures too. Show a second figure with the dividends received from them in cash. It can change a failed core test only under the rule for groups below.
- **Money raised after the balance sheet date** counts as cash in L5, L17 **and T3** if an official source confirms it before the test date. If it was borrowed, add the same amount to debt, and add its interest and repayments to T3. If it came from selling shares, add nothing to debt. A repayment confirmed in the same way comes off both cash and debt.
- **The loan being requested:** L1 to L9 and L13 to L17 use the debt the borrower already has. L10 and T3 are the only checks that include the new loan. Show L3, L4 and L8 again with our loan added. If one of them moves into High, list it as a risk.
- **Property profit** counts only when the cash is received, not when the profit is booked. If the accounts don't show the cash received, use booked profit, label it an estimate, and show cash from operations beside it.
- **Groups that earn through associates and joint ventures (D).** Use this only if the core test (A2.4) or T3 fails on the group's own EBITDA. Work out L1, L16, L17 and T3 a second time, with the cash dividends from associates and joint ventures added to EBITDA:
  1. Count only dividends and distributions shown as cash received in the cash flow statement. Leave out special dividends, returned capital, repaid loans and money from selling stakes. If the group paid more new capital and loans into these companies over the last three years than it received from them in dividends, the first result stands.
  2. The group must have received such dividends in **each of the last three years**, counted as one total for all these companies. Use the lower of the latest year and the three-year average.
  3. Leave out dividends from a company with a Critical event (A3.6), or from one that has announced that it is stopping them. If it has announced a lower amount, use that amount. If the group's papers don't show how much came from such a company, the first result stands.
  4. In the stress test (A3.5), cut them by the same share as EBITDA.

  This second run uses its own L16, L17 and stress test, also when it decides if an exception in A2.2 or a refinancing rule in A3.10 applies. If L16 and L17 are then not both below 1.00x, and T3 passes where T3 applies, the best decision is **Lend with conditions**. The conditions are a list of these dividends by company for three years, and proof that no loan of those companies blocks them. If L16 and L17 are still both below 1.00x, or T3 still fails, the first result stands. **For a bond,** the payer's core test (A2.6) is run the same way, and the best decision is then **Hold**. Always show both sets of figures.
- **After a shutdown:** if a confirmed event means last year can't be repeated, the base case uses current trading. If there is no figure yet, use zero EBITDA and label it an estimate.

### A3.3 Ratios and warning levels

| ID | Ratio | Formula | Healthy | Warning | High | Basis for the level |
|---|---|---|---|---|---|---|
| **L1** | Debt service cover | (EBITDA - cash tax - maintenance capex) / (interest + scheduled principal due in 12 months) | 1.25x or more | 1.00x to 1.25x | Below 1.00x | Below 1.00x, cash doesn't cover the debt. A real GDS loan set a 1.10x minimum [A24] |
| **L2** | Interest cover | EBIT / interest expense | 3.0x or more | 1.5x to 3.0x | Below 1.5x, or an operating loss | The GDS loan set 1.75x rising to 4.0x, but it divides **cash flow**, not EBIT, by net finance charges, so it is only a rough guide [A24] |
| **L3** | Net leverage | Net debt / EBITDA | 3.0x or less | 3.0x to 5.0x | Above 5.0x | S&P calls 2x to 3x intermediate, 4x to 5x aggressive and above 5x highly leveraged [A39]. Its December 2026 draft keeps these levels [A60] |
| **L4** | Gross leverage | Total debt / EBITDA | 4.0x or less | 4.0x to 6.0x | Above 6.0x | The ECB treats above 4.0x as leveraged and above 6.0x as exceptional [A25]. The GDS loan allowed 5.0x falling to 2.5x [A24] |
| **L5** | Short-term debt cover | (Unrestricted cash + committed undrawn lines) / debt due in 12 months | 1.0x or more | 0.5x to 1.0x | Below 0.5x | 1.0x is one of China's "three red lines" for developers [A26]. S&P uses a stricter 1.2x on total sources and uses of cash [A41] |
| **L6** | Current ratio | Current assets / current liabilities | 1.2x or more | 1.0x to 1.2x | Below 1.0x\* | No benchmark |
| **L7** | Quick ratio | (Current assets - inventory) / current liabilities | 0.8x or more | 0.5x to 0.8x | Below 0.5x\* | No benchmark |
| **L8** | Net gearing | (Net debt + perpetual securities) / (total equity - perpetual securities) | 60% or less | 60% to 100% | Above 100% | 100% is a "red line" for developers [A26]. It equals debt at 50% of capital, where S&P's aggressive range starts [A39] |
| **L9** | Liabilities to assets | (Total liabilities - customers' advances) / (total assets - customers' advances). See the note | 60% or less | 60% to 70% | Above 70% | 70% is a "red line" for developers, excluding advance receipts [A26] |
| **L10** | Loan-to-value | (Our loan + prior-ranking debt) / asset value | 60% or less | 60% to 70% | Above 70% | HKMA caps property mortgage loans at 70% [A40] |
| **L11** | Largest customer | Largest customer / revenue | 20% or less | 20% to 40% | Above 40%\* | No benchmark for the level. HKFRS 8 makes companies report customers of 10% or more, so the data should exist [A42] |
| **L12** | Cash conversion days | Change in one year | Up 20% or less | Up 20% to 40% | Up more than 40%\* | No benchmark |
| **L13** | EBITDA interest cover | EBITDA / interest expense | 3.0x or more | 2.0x to 3.0x | Below 2.0x | S&P: 2x to 3x is aggressive, below 2x is highly leveraged [A43] [A60] |
| **L14** | Currency mismatch | Unhedged debt in currencies the company doesn't earn / total debt | 15% or less | Above 15% | Above 15%, **and** a 10% currency move pushes L1 below 1.00x or L3 into High | S&P's draft treats above 15% as significant [A60]. The 10% test is ours |
| **L15** | Hidden debt | (Guarantees for, and loans to, parties outside the group) / total assets | 8% or less | Above 8% | Above 8%, **and** L3 or L4 is High once the guarantees are added to debt | 8% is the level at which Listing Rules 13.13 and 13.16 require disclosure [A15] [A69] |
| **L16** | Interest-only cover | (EBITDA - cash tax - maintenance capex) / interest | 1.50x or more | 1.00x to 1.50x | Below 1.00x | Below 1.00x, the business can't pay its interest from its own cash. The 1.50x line is ours |
| **L17** | 12-month cash cover | Cash sources / cash uses over the next 12 months (see the note) | 1.2x or more | 1.0x to 1.2x | Below 1.0x | S&P needs 1.2x or more for "adequate" liquidity [A79]. Below 1.0x, uses are larger than sources |
| **L18** | Operating cash before interest | Operating cash flow after tax, with interest paid added back and interest received taken out | Zero or more | Below zero in the latest year\* | Below zero in each of the last 2 years | Below zero, the business uses cash before it pays any lender. No benchmark for two years. High by exception (A2.2) |
| **L19** | Sales to related companies | Sales to related companies / revenue | 50% or less | n/a | Above 50% | No benchmark. High by exception (A2.2). GreenVector sold about 80% to its own affiliate, and its operating profit fell 91% in the next year |

**Note on L1.** Use scheduled repayments. If a report shows only total short-term debt, use that and label the result an **estimate**, because some of it may be rolled over.

**Loans the bank can call back at any time.** Many Hong Kong loans have a "repayable on demand" clause. The accounts must then show the whole loan as due now, even if it has a yearly repayment schedule (P) [A120].
- In L1, L5, L17 and T3, use the **agreed schedule**.
- Then show L17 again as if the bank asked for everything. This second figure is a listed risk and doesn't change the decision.
- **Count the full amount** if the loan has no schedule, such as an overdraft, if the schedule isn't known, or if the borrower has missed a payment or broken a loan condition.

**Money owed to owners or directors, with no repayment date.** Work out T3, L5 and L17 twice, with this debt and without it.
- **If the core test passes with it,** list it as a risk. No signed agreement is needed. Every other row of A2.4 still applies, using the figures **with** the loan.
- **If the core test passes only without it,** the best decision is **Lend with conditions**. The condition is a signed agreement, before any money goes out, that ranks the owner's loan behind ours **and says that none of it is repaid until our loan is repaid in full**.
- **If the owner won't sign,** it counts in full.
- **An owner or director is never an "other lender".** The exceptions in A2.2 and the refinancing rules in A3.10 don't leave out this debt. Only the run without it does.
- **Each run uses its own L17,** also when it decides if a refinancing rule applies (A2.2, A3.10).

**Note on L17**

$$\text{L17} = \frac{\text{Unrestricted cash} + \text{undrawn lines} + \text{cash left after interest, if positive}}{\text{Debt due} + \text{capital spending} + \text{dividends and distributions} + \text{cash shortfall after interest, if any}}$$

- **Debt due in 12 months** means the same in L1, L5, L17 and T3: loans, bonds and lease liabilities due. If rent has already been taken off EBITDA, as under US rules, leave those lease liabilities out and don't add the rent back.
- **Dividends and distributions** include minority shareholders and perpetual coupons. Use last year's dividends, including any settled by offset, unless the board has formally stopped them.
- **Capital spending:** use the company's guidance for next year. If there is none, use last year's figure and label it an estimate.
- **Simplified against S&P:** working capital and asset sales are left out. S&P counts asset sales only when they are predictable [A79]. If planned sales would change the result, say so and ask for signed contracts.

**If there is no interest or debt to pay,** L1, L2, L5, L13 and L16 can't be divided. Treat them as Healthy if the top figure is zero or more. If the top figure is negative, treat them as High, and count L16 and L1 as below 1.00x.

**If the company has debt and EBITDA is zero or negative,** L3 and L4 are High. Here, debt means loans and bonds. Lease liabilities alone don't trigger this rule, but list large leases as a risk. If the company has net debt, and equity after perpetual securities is zero or negative, L8 is High.

**If last year's figure is zero or negative,** L12 and the trend flag show both years and give no percentage.

**Note on L18.** It shows when profit doesn't turn into cash, which EBITDA ratios can't see. Use the cash flow statement, not an estimate. If only one year is available, it can be a Warning at most.

**Note on L19.** Related companies are the parent, the controlling owner's other companies, and companies controlled by the borrower's directors or their families. Count sales to the owner, the directors and their close families as persons too. Control means holding more than 50%. If the share isn't given, show L19 with and without that customer, and ask. Leave out associates and joint ventures that nobody in this list controls, but show them. **For a state-owned borrower,** count only companies in the same group, not every state-owned customer. Look in the note on related party transactions. Always show the share, even if it is small. If the accounts don't give it, write "not found" and ask.

**Note on L9.** Customers' advances are money paid before the goods or service are delivered: contract liabilities, deferred revenue and pre-sale deposits. The source of the 70% line leaves them out, so the ratio does too. Always show the plain ratio beside it. The advances still count everywhere else: they are taken off a start-up's free cash (A5.2) and a developer's cash (A3.2). If the advances are as large as total assets or larger, the ratio can't be divided, and L9 is High.

**Notes on L14 and L15**
- **L14:** Hong Kong accounting rules make companies show how sensitive they are to each important currency, so look in the financial risk note [A70]. The Hong Kong dollar is pegged to the US dollar. Treat the two as one currency, but state that the peg is an assumption.
- **L15:** look in the notes on contingent liabilities, financial guarantees and related parties. Leave out normal trade receivables.

All levels are **D**. "Basis" shows what each one was checked against. **An asterisk (\*) means no professional benchmark was found, so the result counts only as a Warning, unless it is one of the exceptions in A2.2.**

$$\text{Cash conversion days} = \underbrace{\frac{\text{Inventory}}{\text{Cost of sales}} \times 365}_{\text{Inventory days}} + \underbrace{\frac{\text{Receivables}}{\text{Revenue}} \times 365}_{\text{Receivable days}} - \underbrace{\frac{\text{Payables}}{\text{Cost of sales}} \times 365}_{\text{Payable days}}$$

### A3.4 Sector adjustments (D)

| Sector | Change | Why |
|---|---|---|
| **Data centres, utilities, infrastructure with long contracts** | L3 and L4: Healthy to 4.0x, High above 7.0x. L13: Healthy from 2.75x, High below 1.75x | S&P's draft levels for industries with steadier cash flow [A60]. Whether a company qualifies is our judgement |
| **Property developers** | Lead with L16, L17 and L8, then L3 and L13. Still report L5 and L9 | L5, L8 as reported and L9 all looked Healthy at New World Development months before it needed covenant waivers (A13.7) |
| **Restaurants, supermarkets** | L6: 0.8x and 0.6x | Customers pay at once, suppliers are paid later |
| **Banks, insurers** | Don't use L1 to L19 | Use section A4.9 |

**If a document shows that the sector case applies, the sector level decides,** and the general result is shown beside it. Without that evidence, the general level decides. The agent must show **both** the general and the sector result, and cite evidence that the sector case applies, such as contract length. S&P's draft is open for comment until 15 January 2027, so recheck these levels when it is final.

### A3.5 Stress test (D)

| Case | Assumption |
|---|---|
| **Base** | The agent's forecast from verified inputs |
| **Downside** | EBITDA down 20%, interest rate up 1 percentage point |
| **Severe** | EBITDA down 35%, interest rate up 2 percentage points, largest customer lost |

**The rate rise applies to all borrowings,** including trade and gold loans, whether the rate is fixed or floating. Leave out leases. This is cautious. Tax and maintenance capex stay at the base figure in every case.

**Largest customer lost:** calculate this only if the profit from that customer is known. If not, write "not included".

**If EBITDA is already negative,** make the loss bigger, not smaller: 20% bigger in the Downside case and 35% bigger in the Severe case.

Rule: if L16 or L17 falls below 1.00x in the **Downside** case, the suggested step can't be "send to approver" without conditions. The strong borrower exception (A2.2) covers L17 only. Show L1 in all three cases, but it doesn't trigger this rule by itself.

### A3.6 Critical events for any borrower

- Breach of a significant loan with no waiver
- Winding-up petition, receiver or liquidator
- Adverse opinion or disclaimer from the auditor. A material uncertainty about going concern is High, not Critical (A2.5)
- Asset offered as security is already charged and this wasn't disclosed
- Missed payment to any lender. A coupon deferral that the terms allow is High, not Critical (A7.5)

### A3.7 Lending rules

| Rule | What the agent does | Label |
|---|---|---|
| Repayment ability comes first. Collateral and guarantees are secondary (CR-G-2, 2.7.1) | Never let strong collateral cancel a failed repayment test | V [A2] |
| Assess cash flow in normal and stressed conditions, including debt owed to other lenders (CR-G-2, 2.3.1) | Always run section A3.5 and include all lenders' debt | V [A2] |
| Check the guarantor's strength and whether the guarantee can be enforced (CR-G-2, 2.7.4) | Request guarantor accounts and legal confirmation | V [A2] |
| Lending price should reflect risk and cover funding, costs and expected losses (CR-G-2, 2.6.1) | Report expected loss beside the proposed margin | V [A2] |
| **HKMA is consulting on a revised CR-G-2 until 11 January 2027** | Recheck this table when the final version is issued | V [A3] |
| Exposure to one counterparty or linked group is capped at **25% of the bank's Tier 1 capital** | Ask the bank for its headroom. The agent can't calculate this from public data | V [A4] |
| Connected lending: **15%** of Tier 1 capital in total, **5%** for all connected individuals, **HK$10 million** for each individual | Ask if the borrower is connected to the bank | V [A5] |
| A registrable charge must be delivered to the Companies Registry **within one month**. If not, it is void against a liquidator or creditor | Compare the charge date with the registration date. Late or missing = High | V / P [A6] |

### A3.8 Loan quality labels (HKMA) (V) [A7]

| Category | Plain meaning | Overdue guide |
|---|---|---|
| **Pass** | Repayment not in doubt | Up to date |
| **Special mention** | Early difficulties, loss not expected yet | Early signs such as payment delay |
| **Substandard** | Clear weakness, some loss possible | Generally over **3 months** |
| **Doubtful** | Full repayment unlikely | Generally over **6 months** |
| **Loss** | Uncollectible after all efforts | n/a |

A loan can be downgraded earlier if there are other serious weaknesses. Good-quality security can justify a better label.

### A3.9 Expected credit loss (HKFRS 9) (P) [A8]

$$\text{Expected loss} = \text{PD} \times \text{LGD} \times \text{EAD}$$

PD is the chance of default, LGD is the share lost if it happens, and EAD is the amount owed at that time.

| Stage | When | Loss measured over |
|---|---|---|
| **1** | No significant rise in credit risk | Next 12 months |
| **2** | Significant rise, presumed when over **30 days** late | Full remaining life |
| **3** | Credit-impaired. Default is presumed no later than **90 days** late | Full remaining life |

Both presumptions can be rebutted with evidence.

### A3.10 Loan periods (D)

**Who counts as what.** Read from the top and stop at the first row that fits.

| Borrower | Definition |
|---|---|
| **Business under 1 year old** | Has traded for less than 1 year. Count from when the business itself started trading. A new holding company placed above an existing business takes that business's age. A new company that starts a new business doesn't take the age of its parent |
| **Start-up** | Not listed, spends more cash than its business brings in, and relies on investors' money |
| **SME** | Not listed. Fewer than **100** people engaged in manufacturing, or fewer than **50** in any other business. This is Hong Kong's official definition [A104]. **Our addition:** the whole group's yearly sales are HK$500 million or less [A122] |
| **Large or listed company** | Everyone else, except banks and insurers |

If the number of people or the group's sales isn't known, **and the figure that is known fits an SME,** treat an unlisted company as an SME and label it an assumption. If the known figure is over its limit, it is a large company.

**Why the group sales line.** Without it, a small holding company in a large group would count as an SME. The Banking (Capital) Rules use the same line for a "small business": yearly sales of HK$500 million or less, for the company or for its whole group (V) [A122]. In force since 1 January 2025 [A123].

**Documents and guarantees for each type** are in A3.11.

**Longest period we offer**

| Borrower | Working capital line | General loan, no asset | Equipment or expansion | Property |
|---|---|---|---|---|
| **Business under 1 year old** | Not offered | Not offered | Not offered | Not offered |
| **Start-up** | 12 months | 3 years, only after an equity round | 3 years | Not offered |
| **SME** | 12 months, renewable | 5 years | 5 years, or 10 with the 80% government-backed guarantee | 20 years |
| **Large or listed company** | 12 months, renewable | 5 years | 5 years, or longer if a signed contract lasts longer than the loan | 20 years |

**Where these come from**
- **SMEs:** loans without collateral run up to 5 years at HSBC, Hang Seng and BOCHK [A105]. Equipment loans run up to 5 years at BOCHK [A106]. The guarantee scheme's 80% product allows 10 years and HK$18 million, needs 1 year in business and isn't for listed companies. Applications close on 31 March 2028 [A107].
- **Working capital:** one year and renewable is usual in the Federal Reserve's manual [A108].
- **Property:** HKMA's maximum is 30 years, or 15 for car parks [A109]. HSBC and Shanghai Commercial Bank offer up to 30 [A110]. Our 20 years is stricter. For a car park, use 15.
- **Start-ups:** HSBC's UK venture loans usually run 36 to 48 months, and 60 at most [A111]. Our 3 years is stricter. No published Hong Kong period was found.
- **Large companies:** examples only. Fortune REIT and GP Industries signed 3-year loans [A112].
- **HKMA sets no maximum for ordinary business loans** in CR-G-2 [A2].

**The four checks**

| ID | Check | If it isn't met |
|---|---|---|
| **T1** | The period is within the table | Lend with conditions: a shorter period. If the table says "not offered": No lend |
| **T2** | A loan that buys an asset is shorter than the asset's useful life [A108] | Lend with conditions: a shorter period |
| **T3** | Cash covers interest and repayments at least **1.00x in every year** of the loan | Test every whole number of years that T1 and T2 allow, and the longest period that T1 and T2 both allow, with equal monthly payments. Test another payment pattern only if the borrower asks for it. If the requested schedule fails and another passes: **Lend with conditions**, and the condition is that schedule. If none passes: **No lend** |
| **T4** | If a large payment is left at the end, the borrower names the cash that will repay it | If the answer is only "refinance": Lend with conditions |

$$T3_{year} = \frac{\text{EBITDA} - \text{cash tax} - \text{maintenance capex} + \text{cash carried forward}}{\text{interest} + \text{repayments, on this loan and other debt}}$$

**How to calculate T3**
1. **First without cash carried forward.** If every year is 1.00x or more, T3 passes.
2. **Then with it.** Start from unrestricted cash and committed undrawn lines that haven't expired (A2.1), and carry what is left into the next year. If the loan passes only this way, the best decision is **Lend with conditions**. If T3 draws on a line, add interest on the part drawn, at the borrower's average rate. Count the line only in the years it is open. If the report doesn't give its end date, proof of that date is part of the condition.
3. **Don't count** this loan's own money, future investment rounds or lines that aren't committed.
4. **Leave out** debt that this loan repays. If the refinancing or strong borrower exception applies (A2.2), also leave out repayments to other lenders, but keep their interest.
   - **Strong borrowers that refinance:** if neither A2.2 exception applies because L17 is below 1.00x, do the same when L16 is **1.50x or more in the Downside case** and L8 is Healthy. The best decision is then **Lend with conditions**, and the condition is a refinancing plan. If an A2.2 exception applies, don't use this rule. It then adds no condition.
   - **Trade and gold loans** that are renewed against stock or unpaid customer invoices: count their interest only, up to the value of that stock and those invoices. This applies only if L16 is **1.00x or more** in the base case. The value is the book value after provisions in the latest accounts. Use the stock and invoices pledged for these loans. If the accounts don't say what is pledged, use all stock and unpaid customer invoices once, for all such loans together, and label it an estimate. Anything above that value counts once, as due in year 1. **A loan counts here only if** the accounts, the bank or the loan letter link it to stock, customer invoices, imports or gold. If the papers don't give the type and the borrower buys and sells goods, show T3 both ways. If T3 passes only when they count as trade loans, the best decision is Lend with conditions, and the condition is a loan list that proves it before any money goes out. Property held for sale is never stock here. **If an A2.2 exception or the rule for strong borrowers applies,** it covers trade and gold loans too, and this rule isn't used.
   - **Lease payments due in the year,** both interest and principal, count as debt payments, unless the rent has already been taken off EBITDA. The refinancing rules never leave them out. The same applies in L1.
5. **Keep yearly cash flat** at the base case unless signed contracts support a change. If the debt list doesn't show later years, label the result an estimate. **Income that may not last:** if a document shows that income was one-time, or comes from a contract that ends before the loan does, show T3 again without it, and without the sales counted in L19. If T3 then fails on every allowed schedule, the best decision is Lend with conditions. The condition names the signed contract or cash that replaces this income.
6. **For a working capital line,** count interest only, and name the sales or receivables that will repay it.

**Other rules**
- **A start-up** gets Lend with conditions at best.
- **A new company set up by an established group** is under 1 year old, so no loan is offered to it alone. If its parent signs a full guarantee, test the parent instead, with every lender check. The best decision is **Lend with conditions**, and the signed guarantee is the condition. Without it: No lend. This rule comes before T1, which would otherwise say "not offered".
- **A guarantee doesn't fix a failed T3.** HKMA puts repayment ability first (CR-G-2, 2.7.1) [A2]. A longer period that needs a guarantee is only allowed once the guarantee is in place.
- **If the user gives no period,** use the longest one in the table and label it an assumption.
- **If there is no loan amount or purpose,** skip T1 to T4. Say that the decision covers the borrower, not a particular loan.
- **Banks and insurers:** T1 to T4 don't apply.

**Example (invented).** An SME borrows HK$5 million at 6%, repaid monthly, for a machine that lasts 8 years. It has HK$1.0 million a year for debt, no spare cash and no other debt.

| Period | Paid each year, HK$ | T3 | Result |
|---|---|---|---|
| **5 years** | 1,159,968 | 0.86x | Fails T3 |
| **8 years less a month, with the guarantee** | 794,958 | 1.26x | Passes |
| **10 years, with the guarantee** | 666,123 | 1.50x | Passes T3, fails T2 |

**Decision: Lend with conditions.** Just under 8 years, with the government-backed guarantee in place first. If the SME is a limited company, its owner's guarantee must be signed too (A3.11).

### A3.11 SME and corporate applications (D)

Hong Kong banks ask SMEs and large companies for different papers and use different contracts. **The ratio limits, stress test and T1 to T4 are the same for both.** No Hong Kong source was found that sets different limits for SMEs.

**Step 1. Pick the application type**

| Borrower type in A3.10 | Application |
|---|---|
| **SME**, **start-up** | SME |
| **Large or listed company** | Corporate |
| **Business under 1 year old** | None. No loan is offered |
| **Banks and insurers** | Corporate papers, but use the tests in A4.9 |

Other Hong Kong tests of an "SME" serve other purposes. Don't use them to pick the application: the credit agency scheme covers unlisted companies with turnover up to **HK$100 million** [A113], and the government-backed guarantee has its own conditions [A107].

**Step 2. Ask for the right documents**

| Document | SME | Corporate |
|---|---|---|
| **Company papers** | Certificate of incorporation or business registration [A105] | Constitutional documents of the borrower and every guarantor [A115] |
| **Identity** | ID and recent address proof of owners, directors and guarantors [A114] | Identity checks on the company, directors and main owners |
| **Approval to borrow** | Form signed by an authorised director and all guarantors [A114] | Board resolution of the borrower and each guarantor [A115] |
| **Accounts** | Latest **audited accounts**. Ask the borrower, because a private company with share capital doesn't file them publicly [A118]. Also ask for the two years before, if they exist. **Having fewer years never lowers the result by itself** | 3 to 5 years of audited **group** accounts, plus guarantors' accounts. A large private group must also be asked for them |
| **Bank statements** | **Last 6 months** [A114] | Only if something needs checking |
| **Tax papers** | Latest profits tax papers | Only if something needs checking |
| **Existing debt** | Loan letters from all other banks [A114] | Full debt list with dates, main loan agreements, and proof that borrowing limits won't be broken [A115] |
| **Proof of trading** | Utility bill, lease, or a recent invoice or order [A114] | Main contracts behind the repayment cash |
| **Credit data** | Signed **consent** for a credit agency check [A117] | Not covered if listed, or above HK$100 million turnover. Use ratings if there are any |
| **Legal opinion** | Only if the loan is secured or crosses a border | Usual before the first payout [A115] |

Rows with no source are our own choice. The sourced rows are examples from one bank's form or one sample agreement, not a rule for every Hong Kong bank.

**Step 3. Apply the extra rules**

| Application | Finding | Effect |
|---|---|---|
| **SME** | No audited accounts, but 6 months of bank statements | Estimate the cash flow as shown below. **Lend with conditions at best** |
| **SME** | No audited accounts and no bank statements | **No lend for now** |
| **SME limited company, or any other unlisted company run by its owner** | The owner's or director's personal guarantee isn't signed | **Lend with conditions.** The condition is the signed guarantee. HSBC asks for this too [A105] |
| **SME** | No consent for the credit agency check, and the borrower is covered by the scheme | **Lend with conditions.** The condition is consent |
| **Corporate** | An existing loan bans security for other lenders (**negative pledge**), and our loan is secured | **Lend with conditions.** The condition is a written waiver |
| **Corporate** | Another loan can force ours into default (**cross default**), or a **change of owner** triggers early repayment | List it as a risk. If the event has already happened, treat it as a breach (A3.6) |
| **Corporate** | Financial covenants are known | Test them. They replace our default levels (A2.2) |

- **"Run by its owner"** means that one person, or close family together, holds **more than 50%** of the shares, directly or through other companies, and at least one of them is a director. If the owner is another company, ask for that company's guarantee instead.
- **A personal guarantee never fixes a failed core test, L1 or T3** (A3.7).
- **Sole proprietors and partners** don't need a separate guarantee, because they already owe the business's debts personally.
- **Normal signing papers,** such as the board resolution and legal opinion, are listed as steps before the money goes out. They don't turn Lend into Lend with conditions.
- **In a syndicated loan,** do our own credit analysis. HKMA says a lender shouldn't rely only on the arranger's [A116].

**Cash flow from bank statements**

$$\text{Yearly cash for debt, estimate} = 2 \times (\text{6 months of business receipts} - \text{6 months of business payments})$$

- **Leave out** loans received, loan repayments and interest, money put in or taken out by the owners, and transfers between the company's own accounts.
- **Use it in place of** EBITDA - cash tax - maintenance capex in L1, L16 and T3. **In L17,** use it in place of EBITDA - cash tax, and leave capital spending out of the uses, because the payments already include it. If no tax was paid in the 6 months, take off the latest yearly tax bill.
- **Seasonal business:** ask for 12 months and don't multiply by 2.
- **L18 and ratios that need a balance sheet** are "not available". Critical question 6 (the auditor) stays open, so confidence is Medium at best.

**Examples (invented)**

| Borrower | What the agent finds | Decision |
|---|---|---|
| **Trading company, 20 staff**, audited accounts, L16 2.4x, L17 1.5x, guarantee signed, loan passes T1 to T4 | Nothing outstanding | **Lend** |
| **Same company**, no audited accounts. Receipts HK$6.0 million, payments HK$5.4 million in 6 months. It owes HK$0.9 million a year in interest and repayments | Yearly cash 2 x 0.6 = HK$1.2 million. L1 = 1.2 / 0.9 = 1.33x | **Lend with conditions** |
| **Same company**, but payments were HK$5.7 million, and it holds no spare cash | Yearly cash HK$0.6 million, so T3 is 0.67x | **No lend**, unless a longer allowed period passes |
| **Unlisted holding company, 8 staff**, group sales HK$2 billion | Group sales are above HK$500 million, so it is corporate | Ask for the corporate papers first |

## A4. Listed equity: "Is the return worth the risk at this price?"

### A4.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix the question, holding period, benchmark and what would rule it out | Intake | Investment question |
| **2. Gather** | Collect reports, results, presentations, price and peer data | SEC EDGAR, company site, licensed prices, uploads | Document list and gaps |
| **3. Process** | Convert currency, remove one-offs, build 3 to 5 years of history | Section A2.1 rules | Clean history |
| **4. Value** | Calculate growth, quality and valuation | E1 to E9 (K or N for banks and insurers), sections A4.4 to A4.7 | Value range |
| **5. Cross-check** | Work out what today's price assumes, compare with peers and history | Reverse DCF, peer median | Implied growth, conflicts |
| **6. Risks** | Check governance, dilution, large deals and suspension | E6 to E9, section A11 | Risks and dated catalysts |
| **7. Decide** | Build bull, base and bear cases, then apply section A2.4 | Section A4.7 | Next step and what would change it |

### A4.2 Growth, profit and returns

| Ratio | Formula |
|---|---|
| **Revenue growth** | Revenue this year / revenue last year - 1 |
| **Gross margin** | (Revenue - cost of sales) / revenue |
| **EBITDA margin** | EBITDA / revenue |
| **Net margin** | Profit to shareholders / revenue |
| **ROE** | Profit to shareholders / average shareholders' equity |
| **ROIC** | EBIT x (1 - tax rate) / average (equity + net debt) |

$$\text{ROE} = \text{Net margin} \times \frac{\text{Revenue}}{\text{Average assets}} \times \frac{\text{Average assets}}{\text{Average equity}}$$

Use this split to see whether ROE comes from profit, efficiency or simply more debt. **A company creates value when ROIC is above WACC.**

### A4.3 Quality and governance levels

| ID | Check | Formula | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|---|
| **E1** | Cash quality | Operating cash flow / net profit | 1.0x or more | Below 1.0x in the latest year | Below 1.0x in each of the last 3 years | CFA study notes flag a ratio that stays below 1 [A44] |
| **E2** | Receivables gap | Receivables growth - revenue growth | 10 pts or less | 10 to 20 pts | Above 20 pts\* | Receivables growing faster than revenue is a known warning sign [A44]. No benchmark for the size |
| **E3** | One-off share | One-off gains / pre-tax profit | 10% or less | 10% to 30% | Above 30%\* | No benchmark |
| **E4** | Dividend cover | EPS / dividend per share | 1.5x or more | 1.0x to 1.5x | Below 1.0x | Below 1.0x, dividends exceed profit |
| **E5** | Cash dividend cover | Free cash flow / dividends paid | 1.0x or more | 0.7x to 1.0x | Below 0.7x | Below 1.0x, cash doesn't cover dividends |
| **E6** | Dilution | Share count growth in 12 months | 5% or less | 5% to 20% | Above 20% | 20% is the general mandate limit (Rule 13.36) [A33] |
| **E7** | Goodwill weight | Goodwill / equity | 30% or less | 30% to 50% | Above 50%\* | No benchmark |
| **E8** | Pledged shares | Pledged / controlling holder's shares | 25% or less | 25% to 50% | Above 50%\* | No benchmark |
| **E9** | ROIC gap | ROIC - WACC | 0 pts or more | 0 to -3 pts | Below -3 pts | Below 0, growth destroys value |

**If net profit is zero or negative, E1 and E3 are "not meaningful".** If the company made a loss and still paid a dividend, E4 is High. If it paid no dividend, E4 and E5 are "not meaningful". If E3 is High, recalculate E1 without the one-offs.

**At a public offer,** treat preferred shares that convert into ordinary shares as ordinary shares: in both years for E6, and as equity in E9.

### A4.4 Valuation multiples

$$\text{EV} = \text{Market cap} + \text{Net debt} + \text{Minority interests} + \text{Preferred shares} - \text{Associates}$$

| Multiple | Formula | Watch for |
|---|---|---|
| **P/E** | Price / diluted EPS | One-offs in EPS |
| **EV/EBITDA** | EV / EBITDA | Lease treatment must match |
| **EV/Sales** | EV / revenue | Only when profit is negative |
| **P/B** | Price / book value per share | Best for banks and insurers |
| **PEG** | P/E / EPS growth in % | Fails for low or negative growth |
| **Dividend yield** | Dividend per share / price | A very high yield may signal a coming cut |
| **Free cash flow yield** | Free cash flow / market cap | One year of low capex |
| **A/H premium** | (A-share price in HKD / H-share price) - 1 | Only for dual-listed companies |

**Peer rule (D):** use at least four peers and report the median, not the average. State why each one is comparable. For dual-listed companies, use the total share count.

**Peers with collapsed profit (D):** leave out a peer that made a loss, or whose net profit fell by more than half in the year used. If fewer than four are left, the peer method can't be used.

**P/E and EV/EBITDA together count as one method,** because both compare the price with the same peers. If they point in opposite directions, the methods disagree. If they point the same way, use the lower value as the peer value.

### A4.5 Intrinsic value

$$\text{Cost of equity} = r_f + \beta \times \text{Equity risk premium}$$

**One source for each input (D)**

| Input | Source |
|---|---|
| **Risk-free rate** | US 10-year Treasury yield for HKD and USD cash flows, China 10-year government yield for RMB, at the test date. **For any other currency,** use the 10-year government yield of that currency. For the euro, use Germany's |
| **Beta** | Five years of weekly returns against the Hang Seng Index, with dividends. If listed for less time, use what exists and say so. **Listed elsewhere:** use the main index of its home market. **Unlisted bank:** use the median beta of listed local banks. **Public offer:** use the rule below the table. Label all three as estimates |
| **Equity risk premium** | Damodaran's January table for that year, by country |

**Beta at a public offer (D).** Take the average unlevered beta of the company's industry from Damodaran's January table for that year, and adjust it for the company's own debt:

$$\beta = \beta_{\text{unlevered}} \times \left[1 + (1 - \text{Tax rate}) \times \frac{D}{E}\right]$$

- *D* is debt after the offer. *E* is the value of all shares at the offer price. If the company has no debt, use the unlevered beta.
- Use the table for the market where the company makes most of its sales. If there is none, use the global table.
- The 8% floor still applies (A4.7). Show the result with the rate 1 point higher and lower.
- The second method, with at least four peers, is still required.

$$\text{WACC} = \frac{E}{D+E} \times \text{Cost of equity} + \frac{D}{D+E} \times \text{Cost of debt} \times (1 - \text{Tax rate})$$

$$\text{Enterprise value} = \sum_{t=1}^{n} \frac{\text{FCFF}_t}{(1+\text{WACC})^t} + \frac{\text{Terminal value}}{(1+\text{WACC})^n} \qquad \text{Terminal value} = \frac{\text{FCFF}_n \times (1+g)}{\text{WACC} - g}$$

$$\text{FCFF} = \text{EBIT} \times (1 - \text{Tax rate}) + \text{D\&A} - \text{Capex} - \text{Increase in working capital}$$

$$\text{Value per share} = \frac{\text{Enterprise value} - \text{Net debt} - \text{Minority interests} - \text{Preferred shares} + \text{Associates}}{\text{Diluted shares}}$$

**DCF rules**
- WACC must be higher than *g*. If not, stop and report an error.
- Keep *g* at or below long-run nominal economic growth.
- Match currencies: RMB cash flows need an RMB discount rate.
- Show a grid of WACC ± 1 point against *g* ± 0.5 point.
- Flag if terminal value is more than 75% of total value. (D)

**Rights issue:** theoretical ex-rights price, for *N* existing shares per *M* new shares:

$$\text{TERP} = \frac{N \times \text{Market price} + M \times \text{Subscription price}}{N + M}$$

### A4.6 Which method for which company (S)

| Company | Main method | Second check |
|---|---|---|
| Consumer, industrial | EV/EBITDA, P/E | DCF |
| Bank | Fair price-to-book (A4.9) | Peer P/B |
| Insurer | Fair price-to-book (A4.9) | Peer P/B, or price / embedded value for life insurers |
| Utility, telecom | DCF, dividend discount | EV/EBITDA |
| Loss-making tech | EV/Sales | DCF with scenarios |
| Biotech | Risk-adjusted value per product | Cash runway |
| Conglomerate | Sum of the parts | Holding discount |

For banks and insurers, dividend discount can be shown, but it doesn't count as a method. For their warning levels, use section A4.9.

### A4.7 Scenarios and next step (D)

$$\text{Expected return} = \sum p_i \times \text{Return}_i \qquad \text{Return} = \frac{\text{Target price} + \text{Dividends}}{\text{Current price}} - 1$$

**How to judge the result**

1. Value the company with **at least two methods** from section A4.6.
2. Build bull, base and bear cases, and weight them by probability.
3. Take off trading costs of 0.217% for buying and selling (A1.3).
4. If the holding period isn't one year, turn the result into a yearly figure:

$$\text{Yearly return} = (1 + \text{Total return})^{1 / \text{Years held}} - 1$$

5. Compare the yearly expected return with the **required return**, which is the cost of equity in section A4.5, but never below 8%.

$$\text{Expected alpha} = \text{Expected return} - \text{Required return}$$

| Expected return, after costs | Result |
|---|---|
| **Above the required return** | Passes the core test |
| **0% up to the required return** | Watch |
| **Below 0%** | Do not progress. For a life insurer, first run the second calculation in A4.9. For a company that is still building, first run the second look below |

An institution can set a higher bar.

**Default DCF recipe.** Use this when the analyst gives no forecast, so that every company is treated the same way. All of it is our judgement.

| Input | Default |
|---|---|
| **Starting cash flow** | Latest free cash flow, after lease payments, before interest paid or received, and **before working capital changes**. If it is negative or unusual, use the 3-year average. If that is negative, don't use this recipe |
| **Growth** | Last year's revenue growth, fading in a straight line to 3% in year 10 |
| **Bear and bull** | First-year growth 5 points lower and higher |
| **Weights** | 25% bear, 50% base, 25% bull |
| **Discount rate** | Cost of equity if net cash, WACC if net debt. **Never below 8%.** The same floor applies to the required return |
| **Time for the price to reach the value** | 3 years |
| **From company value to share value** | Add net cash or subtract net debt, then subtract minority interests and preferred shares. Divide by diluted shares |
| **Stakes in other companies** | Leave them out of the main result. Show a second result that includes them |
| **Trading costs** | 0.217% for buying and selling (A1.3), taken off once |

The value itself grows at the required return while you wait, so:

$$\text{Expected yearly return} = \left(\frac{\text{Weighted value per share} \times (1 - 0.217\%)}{\text{Current price}}\right)^{1/3} \times (1 + \text{Required return}) - 1$$

- Dividends are already inside this figure. Don't add them again.
- **"Unusual" cash flow** means it rose or fell by more than 50% from the year before. Then use the average of the last three full financial years, and show the last 12 months beside it. All years are measured the same way, before working capital changes. The rule works in both directions, so one very good year can't make a share look cheap. The 50% line is our own judgement.
- **A year when the authorities closed the business (D).** This applies only when the 3-year average is used, and only if all three points are true:
  1. An official source, or the company's audited report, shows that the authorities closed or limited the main business in **one** of the three years.
  2. The limit has ended.
  3. Sales in that year were **less than half** of the latest year's sales. The half is our own judgement.

  Then also work out the average without that year, and show both. If the two give the same decision, it stands. **If they give different decisions, the decision is Hold.** If one average is negative, so that the recipe can't be used, count that side as Hold. The average with all three years stays the main result. An ordinary bad year is never left out.
- **Capital spending** here means all cash paid for property, plant and equipment (including prepayments), investment property, land use rights and intangible assets. Data sites often leave some of these out, so take the figures from the cash flow statement.
- **Second look for a company that is still building (D).** The recipe takes off all spending on new plants, for ever, but gives no extra growth for it. If the main result is below 0% a year, work out a second result when both are true: the company made a net profit in the latest year, and its capital spending over the last three years was at least 1.5 times its depreciation and amortisation. In the second result:
  1. Replace each year's capital spending with that year's depreciation and amortisation, if that is lower. Then apply the "unusual" test again.
  2. Use 3% growth in every year and in every case. A company that only replaces what wears out can't also grow fast. **If last year's sales growth was below 3%, use the growth path and the three cases of the main result instead,** so that a shrinking company never gets more growth here.
  3. Keep everything else the same, such as the discount rate, net debt and minority interests.

  Depreciation here leaves out leased assets, because lease payments are already taken off. Investment property at fair value has no depreciation. So leave spending on it out of the 1.5 times test, and keep taking it off in the second result.

  **If the second result is 0% a year or more, the core test isn't failed, and the best decision is Hold.** If it is below 0%, or can't be worked out, the first result stands. The second look never gives a Buy, a target price or a method that "agrees", and it doesn't change High findings. Show both results. The 1.5 times is our own judgement.
- **Count leases once.** Lease payments are already taken off the cash flow, so leave lease liabilities out of net debt here. This is the one exception to the rule in A2.1.
- **Count interest once.** Net cash or net debt is handled separately, so interest must not also be in the cash flow. If the company reports interest inside operating cash flow, take it out after tax.
- **Why the 8% floor.** A low beta and low interest rates can push the rate almost down to the 3% growth rate, and the value then becomes absurd. Vitasoy in July 2021 had a rate of 3.06%, which gave HK$717 a share against a price of HK$21.80. The 8% is our own judgement. It applies to the DCF recipe and to fair price-to-book (A4.9), not to K6 or N3.
- **After a big change in sales,** up or down by more than 10%, also show the value with first-year growth of 0%. If that gives a different decision, show both and cap confidence at **Medium**. The main result still decides.
- **Always show the reverse DCF as well:** the first-year growth that today's price needs, beside last year's actual growth.
- Show the result with the discount rate 1 point higher and lower.
- This recipe counts as **one** method. A second one, such as peer multiples, is still required.
- **The core test uses the DCF, or fair price-to-book for a bank or insurer.** If that method can't be used, peers alone can't fail the core test. The row "fewer than two valuation methods" then applies: Hold at best, unless an earlier row gives Sell.

**When a method counts as "above the price" (D).** Its value must be above today's price after trading costs **by more than 5%**: value x 0.99783 is more than 1.05 x the price. Peer medians and discount rates aren't exact enough to support a Buy on a smaller gap. The 5% is our own judgement. A value between the price and that line counts as neither above nor below, so the methods don't agree and the best decision is Hold. The target price table below uses the same test.

**When methods disagree:** if one method says the share is worth more than today's price and another says less, show both, explain the gap, and cap confidence at **Medium**. One hopeful method can't make a company pass.

**12-month target price (D).** Every report on a listed share shows one, or says why there is none.

$$\text{Target price} = \text{Current price} \times (1 + \text{Expected yearly return}) - \text{Dividends expected in the next 12 months}$$

1. **Turn each method's value into an expected yearly return** with the formula above: 3 years for the price to reach the value, 0.217% costs, and the same required return.
2. **Choose the value:**

| Situation | What to show |
|---|---|
| **Both methods give a value above today's price (more than 5%, after trading costs)** | One target, from the **lower** value |
| **Neither gives a value above today's price (same test)** | One target, from the method that decides the yearly return |
| **One is above and the other isn't** | A range between the two targets, and no single target |
| **Fewer than two methods, or trading is suspended** | "No target price", with the reason |

3. **Show three cases** from the chosen method: bear, middle and bull. The middle one is the target: the weighted value for DCF, the main formula for fair price-to-book, and the median for peers. For DCF and fair price-to-book, use their own cases. Fair price-to-book uses an ROE 3 points higher for its bull case. For peers, use the lower quartile, the median and the upper quartile of the same peers.
4. **Dividends:** ordinary dividends per share of the last 12 months, without specials, unless the board has announced a different amount.
5. **Pay in shares:** if the accounts show it, calculate the value and the target again with this pay taken off the starting cash flow, and show both. If the decision would change, cap confidence at **Medium**. The main result still decides.
6. **At a public offer,** show the value per share against the offer price, not a target price.
7. Turn a value in another currency into the share's currency at the rate on the test date.
8. Show the date of the price, and the target's difference from it in %. **A target is an estimate, not a forecast that we have proved.** Bank of Communications is the warning: its value of HK$18.76 would have given a target of about HK$10.50 before dividends, and the lower peer value about HK$7.70. The price a year later was HK$7.04 (test log, round 5).

**Example (invented).** Price HK$10.00, lower value HK$12.60, required return 9%, dividend HK$0.40. Expected yearly return = (12.60 x 0.99783 / 10.00)^(1/3) x 1.09 - 1 = 17.6%. Target = 10.00 x 1.176 - 0.40 = **HK$11.36**, or 13.6% above the price.

**What the return means each year (display only, D).** Show this table beside the target price. **It never changes the decision.**

$$\text{Worth after } n \text{ years} = \text{Current price} \times (1 + \text{Expected yearly return})^n \qquad n = 1, 2, 3$$

Same example, with invented low and high values:

| Case | Value today | Worth more than the price? | Yearly return | Year 1 | Year 2 | Year 3 |
|---|---|---|---|---|---|---|
| **Bear** | HK$10.20 | Too close to call | 9.6% | 10.96 | 12.02 | 13.18 |
| **Middle** | HK$12.60 | Yes | 17.6% | 11.76 | 13.84 | 16.28 |
| **Bull** | HK$15.00 | Yes | 24.7% | 12.47 | 15.55 | 19.38 |

- **"Worth more than the price?"** uses the 5% test above: **Yes** if the value after costs is more than 5% above the price, **Too close to call** from the price up to that line, and **No** below the price.
- It is one average return, not a forecast for each year. Stop at year 3, because the method goes no further.
- The yearly amounts include dividends. The target price takes them off, so year 1 is higher than the target.
- **A value below the price can still give a return above 0%,** because the value is expected to grow during the three years. Explain this when it happens. The decision table above still applies.
- If the methods disagree, show a table for each. Leave the table out if there is no usable price or value, at a public offer, during a suspension, or if the user gave target prices of their own.
- Label it: "An illustration based on our assumptions, not a forecast."

**Cases and decision**

- Give bull, base and bear cases, each with the evidence that would disprove it.
- Probabilities are the reviewer's judgement and must be labelled that way.
- The decision shown is **Buy, Hold or Sell** (A2.7). **Buy** needs a yearly return at or above the required return, a bear case of 0% a year or more, two valuation methods that agree, no High finding, and confidence that isn't Low (A2.4). List any open question beside the decision. **Sell** is a return below 0% that a second look (A4.7 or A4.9) doesn't change to Hold, High findings in two or more families, or a confirmed Critical event (A2.4). Everything else is **Hold**.

### A4.8 Extra checks for a Hong Kong IPO

**Public share of the offer** (P) [A30]

| | Start | 15x to under 50x | 50x to under 100x | 100x or more |
|---|---|---|---|---|
| **Mechanism A** | 5% | 15% | 25% | 35% |
| **Mechanism B** | 10% to 60%, fixed | No change | No change | No change |

Confirmed by four professional sources, including Norton Rose Fulbright and KPMG [A51]. Specialist Technology Companies follow separate rules.

**Newer rules from 24 July 2026** (P) [A75]
- A company may apply to list **without publishing its draft prospectus**. So a missing draft isn't a warning sign.
- Companies worth HK$40 billion or more at listing may give founders' shares up to **20 votes each**. Always report the voting structure.

**Minimum public float at listing** (P) [A31]

| Expected market value | Minimum in public hands |
|---|---|
| Up to HK$6 billion | 25% |
| Above HK$6 billion to HK$30 billion | The higher of 15% and the share worth HK$1.5 billion |
| Above HK$30 billion | The higher of 10% and the share worth HK$4.5 billion |
| Mainland companies also listed in the mainland (A+H) | 10%, or HK$3 billion |

**Free float at listing:** shares the public can sell straight away must be at least 10% of the class and worth HK$50 million, **or** worth HK$600 million (P) [A30] [A31]. For A+H companies the first test is lower: 5% of the class and worth HK$50 million (P) [A30].

**Lock-ups:** cornerstone investors, six months (P) [A30]. Controlling shareholders can't sell in the first six months after listing. In the next six months they can't sell so much that they lose control (Rule 10.07) (P) [A58].

### A4.9 Banks and insurers

Debt is a bank's raw material and claims are an insurer's, so normal debt ratios don't work. Use these for **both** the lender and the equity goal. **For shares only,** E4, E6 and E8 also apply.

**Banks**

| ID | Ratio | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **K1** | CET1 capital ratio | 2 pts or more above its own requirement | Less than 2 pts above | Below its requirement. **Critical** below the legal minimum: 4.5% in Hong Kong, 5% for mainland banks | Hong Kong: 4.5% minimum + 2.5% conservation buffer + 0.5% countercyclical buffer = **7.5%**. Major banks add 1% to 3.5% [A63]. Tier 1 and total capital minimums are 6% and 8% before buffers |
| **K2** | Liquidity coverage ratio | 120% or more | 100% to 120% | Below 100% | 100% is the legal minimum for large ("category 1") banks [A73]. Their average was 150.5% in Q2 2026 [A64] |
| **K3** | Net stable funding ratio | 110% or more | 100% to 110% | Below 100% | 100% is the legal minimum for the same banks [A73] |
| **K4** | Bad loan ratio (classified or impaired loans / total loans) | 2% or less | 2% to 4% | Above 4% | Sector average 1.82% in June 2026, on HKMA's "classified" definition [A64]. A bank's own "impaired" figure can differ slightly. No benchmark for 4% |
| **K5** | Cost-to-income ratio | 45% or less | Above 45% | None: capped at Warning | A study guide uses 55% to 60% as the upper limit [A66]. A high cost ratio alone doesn't threaten repayment. Use the reported figure. Hong Kong bank average 41.1% in 2025 [A65] |
| **K6** | ROE gap = ROE - cost of equity. **Leave one-off gains out of ROE** | 0 pts or more | 0 to -3 pts. **For lenders:** any gap below 0, if ROE isn't negative | **For shares:** below -3 pts. **For lenders:** only if ROE is negative | Below 0, the bank earns less than shareholders require. That matters to shareholders first. Bank of East Asia had 17.7% CET1 and an A- rating with a gap of -3.25 pts |
| **K7** | Stability. **Leave one-off gains out of profit** | Profit for the year and the latest quarter, and deposits haven't fallen by more than 5% in a quarter | Deposits down 5% to 10% in a quarter\*, or a loss in the latest quarter\* | A loss for the year, a loss in the latest quarter **with** a dividend cut of half or more, deposits down more than 10% in a quarter, or a large withdrawal confirmed by the bank or its regulator | A loss eats into capital. Credit Suisse lost clients' money fast while K1 and K2 looked fine (A13.8). The 5% and 10% lines have no benchmark. Above 10%, and a quarterly loss with a dividend cut, are High by exception (A2.2) |
| **K8** | Hidden bond losses = unrealised losses on bonds not yet taken off CET1 / CET1 capital | 20% or less | 20% to 50% | Above 50% | No benchmark. Silicon Valley Bank's losses on held-to-maturity bonds alone equalled 95% of its total equity, 11 days before it failed |
| **K9** | Uninsured deposits / total deposits | 50% or less | 50% to 80%\* | Above 80% | No benchmark for the levels. Large US banks averaged about 41% at the end of 2022. Silicon Valley Bank had about 94% [A102]. High by exception (A2.2) |

- **Use the bank's own rules.** The 7.5% is for banks incorporated in Hong Kong. A UK or mainland group listed here has its own requirement, shown in its annual report. Never test it against 7.5%.
- **Show for context, no level:** net interest margin (Hong Kong retail banks: 1.53% in the first half of 2026 [A64]) and provisions / bad loans, against peers.
- **Smaller banks** don't report K2 and K3. They use a liquidity maintenance ratio of at least 25%, and some also a core funding ratio of at least 75% [A73]. The liquidity maintenance ratio takes the place of K2, and the core funding ratio, if it applies, takes the place of K3. Below the minimum is High and fails the core test. There is no Warning level.
- **Use the latest report (D).** K1 to K4 and K7 use the newest published figures, with the last year-end beside them. K5 and K6 use the last full year, because part of a year isn't comparable. This replaces the last 12 months in A2.1 for these two. Show the part-year figure too.
- **A requirement that will rise:** if the bank's own papers give a higher requirement and its start date, show K1 against it as well. The level uses the requirement in force on the test date. If K1 would get a worse level, list it as a risk.
- **Shares sold after the last report:** if an official source confirms the sale, show K1 again with the net money added to CET1 capital and risk-weighted assets unchanged. Label it an estimate. It doesn't set the level.
- **One bank loss counts once.** For lenders, if K7 is High only because of a loss, a negative ROE in K6 is the same fact. Show it, but don't count it a second time, as a High or as a Warning.
- **If no beta is found for K6,** use 1.0 and label it an estimate. It is shown for information and can't create a Warning or a High. The same applies to N3.
- **K8** is in the note on fair values. Use losses before tax. If the bonds are worth more than their book value, there is no hidden loss and K8 is 0%. Look for bonds held at cost ("held to maturity" or "amortised cost"). If it isn't found, list it as an open question. If K9 isn't published, write "not found".
- **One-off gains in K6 and K7:** take them out after tax, such as a gain on buying another bank or selling a business. One-off losses stay in. Show the reported figure as well.
- **Latest quarter in K7:** if the bank reports only every six months, use the latest half-year. The latest half-year is also used for deposits, with the same 5% and 10% lines. Compare the dividend with the last ordinary dividend for the same kind of period.
- **For K1, the legal minimum in the core test is 4.5% in Hong Kong,** without buffers. Between the legal minimum and the bank's own requirement, K1 is High, but the core test doesn't fail. The 4.5% for K1 and the 100% for N1 are the Hong Kong minimums. For a bank or insurer elsewhere, use the minimum set by its own regulator, and name the scale. For mainland banks it is **5%**: ICBC reports 13.07% CET1 and 8.07% left after the minimum [A125].
- **If K2 or K3 doesn't apply to a bank,** say so. That alone isn't a failure, but the report must also show K8 and K9. A smaller bank must still meet the ratios that take the place of K2 and K3 (see above).
- **Valuation:** a bank whose ROE is below its cost of equity normally deserves a price below book value. A low P/B alone isn't cheap. Use this for banks and insurers as shares: (S)

$$\text{Fair price-to-book} = \frac{\text{ROE} - g}{\text{Cost of equity} - g} \qquad \text{Value per share} = \text{Fair price-to-book} \times \text{Book value per share}$$

Use *g* = 3%, as in the default DCF recipe, and the average ROE of the last three years. **In this formula, the cost of equity is never below 8%.** In K6, N3 and this formula, ROE = (profit - payments to holders of other equity instruments, such as additional capital securities) / average ordinary shareholders' equity. Leave those instruments out of equity and out of book value per share. **Leave one-off gains out of each year's ROE here too,** and show the value on reported ROE beside it. Turn the value into a yearly return with the formula in A4.7: 3 years, costs of 0.217% and a required return of at least 8%. **Bear case:** the same formula with ROE 3 points lower. If that ROE is 3% or less, the bear case fails. If ROE is 3% or less, the formula can't be used. It counts as one method. Peer P/B, or price / embedded value for life insurers, is the second.

**Insurers**

| ID | Ratio | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **N1** | Solvency = capital base / prescribed capital amount | 150% or more | 100% to 150% | **Critical** below 100% | Hong Kong law requires at least 100% since 1 July 2024. The lower floor is generally 50% of the prescribed amount [A67] |
| **N2** | Combined ratio, general insurers | 100% or less | Above 100% in the latest year | Above 100% in each of the last 3 years. **Warning** if each of the last two years was better than the year before it | Above 100%, claims and costs exceed premiums [A68] |
| **N3** | ROE gap = ROE - cost of equity. **Leave one-off gains out of ROE,** as in K6 | 0 pts or more | 0 to -3 pts. **For lenders:** any gap below 0, if ROE isn't negative | **For shares:** below -3 pts. **For lenders:** only if ROE is negative | Same test as K6, for lenders and for shares |

- **For a group**, use its published group coverage ratio, such as AIA's group figure in A13.5.
- **If the insurer doesn't publish N1,** critical question 3 is open and the core test can't be calculated (A2.4). **If a general insurer doesn't publish N2,** list it as a gap, not as a critical question. An estimate can be shown, but must be labelled.
- **Use the insurer's own regime.** Ratios from Hong Kong, mainland China and Europe aren't comparable with each other.
- **Life insurers:** N2 doesn't apply. Look at price / embedded value and the growth in value of new business.
- **Life insurers as shares: a second look before Sell (D).** The accounts leave most of the future profit on policies already sold out of ROE and book value, so fair price-to-book can be too low. If fair price-to-book gives an expected return below 0% for a life insurer, work it out again with operating return on equity, averaged over the last three years. For each year, divide the operating profit after tax that the insurer itself publishes by average ordinary shareholders' equity, measured the same way as the book value. That profit must belong to ordinary shareholders: after tax, borrowing costs, minority interests and payments to holders of other equity instruments. If the insurer doesn't publish it that way, and doesn't publish the items to take off, the first result stands. Use a published operating return on equity only if no operating profit is given, and say which equity it uses. Never use a return on embedded value here. Use the same book value, cost of equity and *g*. If this second return is 0% or more, the core test doesn't fail, the best possible decision is **Hold**, and confidence is Medium at best. Every other row of A2.4 still applies, so a confirmed Critical event or High findings in two or more families still give Sell. If the second return is also below 0%, if the operating return is 3% or less, or if no operating figure is published, the first result stands. This can never lead to a Buy. Always show price / embedded value beside it if it is published. A life insurer here earns more than half of its profit from life, health and long-term savings policies.
- The Warning ranges for K1, K2, K3 and N1 are our own safety margins above the legal minimum.

## A5. Start-up: "Are the claims true, and can this become large?"

### A5.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix stage, amount, valuation and must-have conditions | Intake, pitch deck | List of claims to test |
| **2. Gather** | Collect deck, data room, cap table, registry and patent records | Uploads, SEC Form C, registries, news | Evidence per claim |
| **3. Process** | Separate signed revenue from pilots and forecasts, rebuild the cap table | Section A5.4 | Clean traction and ownership |
| **4. Value** | Calculate runway, commitments, unit economics and ownership after the round | S1 to S9, M1 to M4, section A5.3 | Ratio table |
| **5. Cross-check** | Test each claim against outside proof | PRD section 8 | Proven, unproven or contradicted |
| **6. Risks** | Check IP ownership, founder history and terms | Section A5.4 | Risk list |
| **7. Decide** | Apply section A2.4 and list conditions | Section A2.4 | Next step and conditions |

### A5.2 Ratios and warning levels

| ID | Ratio | Formula | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|---|
| **S1** | Runway | Cash the company can freely use / net monthly burn | 12 months or more | 6 to 12 | Below 6 | 12 to 18 months is common advice for early rounds [A45] |
| **S2** | Burn multiple | Net burn / net new annual recurring revenue | 2.0x or less | 2.0x to 3.0x | Above 3.0x | David Sacks: up to 2x good, 2x to 3x suspect, above 3x bad [A46] |
| **S3** | Lifetime value to CAC | Customer lifetime value / acquisition cost | 3.0x or more | 1.0x to 3.0x | Below 1.0x | 3x is a common investor benchmark [A47]. Below 1.0x, each customer loses money |
| **S4** | CAC payback | CAC / (monthly revenue per customer x gross margin) | 12 months or less | 12 to 24 | Above 24\* | No strong benchmark. One practitioner article gives under 12 months as the usual aim and up to 24 for enterprise software [A48] |
| **S5** | Largest customer | Largest customer / revenue | 25% or less | 25% to 50% | Above 50%\* | No benchmark |
| **S6** | Fixed commitments | Total payments the company can't cancel, such as leases / cash it can freely use | 1.0x or less | 1.0x to 3.0x | Above 3.0x\* | No benchmark. WeWork had about 24x (A13.8) |
| **S7** | One-off revenue | Revenue from an event that won't last, such as a pandemic / revenue | 50% or less | n/a | Above 50% | No benchmark. Prenetics earned 94% of 2021 revenue from diagnostics, mostly COVID testing [A101]. Its shares fell about 84% in the next year |
| **S8** | Shrinking business | Change in paying customers in one year, read with gross margin | Neither has fallen | At least one has fallen, but the High test isn't met\* | Paying customers down more than 10% **and** gross margin lower | No benchmark. Boqii's active buyers fell 29% while its gross margin fell from 25.4% to 18.1%. Its shares fell about 68% in the next year |
| **S9** | Latest quarter's sales | Sales in the latest quarter / same quarter last year - 1 | 0% or more | Below 0%\* | None: capped at Warning | No benchmark. Onion's sales fell about 7% in the quarter before its listing |

**Net burn** = (operating cash used + capital spending) / months. Never use net loss as burn unless nothing else exists, and then label it an estimate. Leave out cash held in part-owned funds or set aside. If burn is zero or negative, S1 is "not meaningful". **Leave out clients' money**, such as a broker's client accounts, from both cash and cash flow. **Take customers' prepaid money off the cash**, such as tuition or subscriptions paid in advance and refunds owed. If nothing is left and the company burns cash, S1 is High.

**Marketplaces.** S2 assumes subscription income. For a marketplace, such as a tutoring platform, use these as well:

| ID | Ratio | Formula | How to read it |
|---|---|---|---|
| **M1** | Take rate | Platform revenue / total value of sales on the platform | Never report total sales value as revenue |
| **M2** | Match rate | Requests that find a match / all requests | The main sign that supply meets demand |
| **M3** | Repeat rate | Purchases by returning users / all purchases | Falling = users leave, or deal outside the platform |
| **M4** | Margin per transaction | Platform fee - payment costs - discounts - support cost | Below zero = the core test fails, because each sale loses money |

**Retailers that sell their own goods:** S2 and M1 to M3 are "not meaningful". Use M4 as gross profit minus delivery and fulfilment cost, per order.

M1 to M3 have no fixed levels, because investors at Andreessen Horowitz note that benchmarks vary widely by category [A71]. Judge the trend and compare with similar platforms. Measure the cost of winning buyers and sellers separately.

**When a figure is zero or negative**
- **S2:** if the company burns cash and its recurring revenue didn't grow, S2 is High. If it doesn't burn cash, S2 is "not meaningful".
- **S4:** if gross margin is zero or negative, S4 is "not meaningful" and S3 is High.
- **S6:** if no freely usable cash is left and there are commitments, treat S6 as above 3.0x.
- **S9:** sales means the company's revenue, not the total value sold on its platform. If there were no sales in the same quarter last year, S9 is "not meaningful". If quarterly sales aren't available, write "not found" and ask.

**Before revenue:** S2 to S5, S7 to S9 and M1 to M4 are "not meaningful". Rely on S1, the claim tests and the team checks.

$$\text{CAC} = \frac{\text{Sales and marketing spend}}{\text{New customers}} \qquad \text{Lifetime value} = \frac{\text{Monthly revenue per customer} \times \text{Gross margin}}{\text{Monthly churn}}$$

$$\text{Net revenue retention} = \frac{\text{Opening recurring revenue} + \text{Upgrades} - \text{Downgrades} - \text{Churn}}{\text{Opening recurring revenue}}$$

**Naming:** "LTV" means lifetime value here but loan-to-value in lending. The code must use two different field names.

### A5.3 Round terms

$$\text{Post-money} = \text{Pre-money} + \text{New investment} \qquad \text{Investor share} = \frac{\text{New investment}}{\text{Post-money}}$$

$$\text{Holding after round} = \text{Holding before} \times (1 - \text{New investor share} - \text{New option pool})$$

$$\text{Note conversion price} = \min\left(\text{Round price} \times (1 - \text{Discount}),\ \frac{\text{Valuation cap}}{\text{Fully diluted shares}}\right)$$

$$\text{Non-participating preference payout} = \min(\text{Money left after debt and senior preferences},\ \max(\text{Preference amount},\ \text{Share} \times \text{Exit value}))$$

### A5.4 Claim rules (D)

1. A claim is **proven** only with a signed document or one independent source.
2. Revenue means signed and invoiced. Pilots, letters of intent and forecasts are listed separately.
3. Market size is rebuilt bottom-up: number of customers x price x realistic share.
4. IP owned by a founder or a university, with no signed assignment = **High**.
5. Any deal between the company and a founder, such as a lease, a loan or a licence = **High**, until the terms are shown to be fair and approved by independent directors. For a borrower, money owed to owners or directors follows A3.3. Other founder deals, such as leases and licences, follow this rule.
6. **At a public offer, also check the price.** Run the full listed equity test: the ratios and High findings of A4 and A2.2, and the valuation in A4.7. Use the more cautious decision. If High findings alone give Sell, the result is Sell even without a valuation. Otherwise, if the valuation can't be completed, the best possible result is **Invest with conditions**, and the condition is a completed valuation.

| Equity result | Start-up result, at best |
|---|---|
| **Buy** | Invest |
| **Hold**, or the test can't be run | Invest with conditions |
| **Sell** | Don't invest |

## A6. Cash and equivalents

### A6.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix when the money is needed and in which currency | Intake | Time limit and currency |
| **2. Gather** | Collect bank rates, fund key facts and the Base Rate | Bank sites, HKMA, fund documents | Rate list with dates |
| **3. Process** | Turn every option into one annual net yield | Section A6.2 | Comparable yields |
| **4. Value** | Rank options for the same term and currency | C1 | Ranked list |
| **5. Cross-check** | Ask why any rate is unusually high | C1, conditions | Explained or flagged |
| **6. Risks** | Check protection and access | C2, section A6.3 | Protected or not |
| **7. Decide** | Place, move or avoid | Section A6.3, section A2.6 | Choice with reason |

### A6.2 Formulas and levels

| Measure | Formula |
|---|---|
| **Deposit interest** | Principal x annual rate x days / 365 (HKD convention) |
| **Effective annual rate** | (1 + rate / m)^m - 1, where *m* is payments a year |
| **Real yield** | (1 + yield) / (1 + inflation) - 1 |
| **Net fund yield** | Gross yield - annual fees |

| ID | Check | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **C1** | Yield above similar products | 0.5 pts or less | 0.5 to 1.0 pts | Above 1.0 pt\* | No benchmark |
| **C2** | Deposit above the protection limit | None | Up to half of the balance | More than half | HK$800,000 limit [A9] |
| **C3** | Yield below the median of similar deposits, same term, currency and amount | 0.5 pts or less | More than 0.5 pts | n/a | No benchmark. Shows the buyer what is lost. Counts only as a flag |

### A6.3 Rules

| Rule | What the agent does | Label |
|---|---|---|
| Deposit protection is **HK$800,000 per depositor per bank** | Flag any amount above it | V [A9] |
| Not protected: structured or offshore deposits, terms over 5 years, e-wallets, funds, bonds, stocks | Label as "not protected" | V [A9] |
| Money market funds: average maturity 60 days or less, average life 120 days or less, at least 7.5% daily and 15% weekly liquid assets | Check the factsheet | V [A10] |
| A money market fund isn't a bank deposit | Never describe it as guaranteed | V [A10] |

## A7. Fixed income

### A7.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Ask if the yield pays enough for time, default and illiquidity | Intake | Lending question |
| **2. Gather** | Collect the offering circular, issuer accounts and ratings | Company site, SEC EDGAR, hkgb.gov.hk, uploads | Bond terms and gaps |
| **3. Process** | List cash flows, ranking, call dates and covenants | Section A7.2 | Cash flow table |
| **4. Value** | Calculate yield, spread and duration | B1 to B5, sections A7.2 and A7.3 | Yield and price risk |
| **5. Cross-check** | Compare with a government bond and similar bonds | B1 | Spread explained |
| **6. Risks** | Run lender ratios on whoever must legally pay (A7.5) | L1 to L19 (K or N for banks and insurers), section A7.5 | Default risk |
| **7. Decide** | Buy, hold or sell | Section A7.5, sections A2.6 and A2.7 | Choice with reason |

### A7.2 Price and yield

$$P = \sum_{t=1}^{n} \frac{C/m}{(1+y/m)^t} + \frac{F}{(1+y/m)^n}$$

*P* is the full price, *C* the annual coupon, *F* the face value, *m* payments a year and *n* payments left.

| Measure | Formula | Use |
|---|---|---|
| **Accrued interest** | Coupon payment x days since last coupon / days in period | Full price = quoted price + accrued |
| **Current yield** | Annual coupon / quoted price | Quick check only |
| **Yield to maturity** | The *y* that solves the price formula | Main yield measure |
| **Yield to worst** | Lowest of yield to maturity and every yield to call | Required for callable bonds |
| **Credit spread** | Bond yield - government yield, same currency and maturity | Pay for credit risk |
| **Expected annual loss** | PD x LGD | Compare with the spread |

**Source for PD and LGD.** Both come from the Basel Committee. They are long-run reference figures, so they don't move with the market. (V) [A99] [A100]

| Rating | Default within three years | PD a year |
|---|---|---|
| **AAA to AA-** | 0.10% | 0.03% |
| **A+ to A-** | 0.25% | 0.08% |
| **BBB+ to BBB-** | 1.00% | 0.33% |
| **BB+ to BB-** | 7.50% | 2.57% |
| **B+ to B-** | 20.00% | 7.17% |

- **PD a year** = 1 - (1 - three-year figure)^(1/3).
- **LGD:** 40% for senior bonds of ordinary companies, 45% for senior bonds of banks and other financial companies, 75% for subordinated bonds and perpetuals.
- **Unrated, or CCC and below:** B1 is "not found".

### A7.3 Rate risk

$$D_{\text{mac}} = \frac{1}{P} \sum_{t=1}^{n} \frac{t}{m} \times \frac{CF_t}{(1+y/m)^t} \qquad D_{\text{mod}} = \frac{D_{\text{mac}}}{1+y/m}$$

$$\frac{\Delta P}{P} \approx -D_{\text{mod}} \, \Delta y + \tfrac{1}{2} \times \text{Convexity} \times (\Delta y)^2$$

### A7.4 Warning levels

| ID | Check | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **B1** | Spread / expected annual loss | 2.0x or more | 1.0x to 2.0x | Below 1.0x | Below 1.0x, the spread doesn't cover the loss |
| **B2** | Rating. **If agencies differ, use the lowest** | BBB- / Baa3 or above | BB+ to BB-, or **unrated** | B+ or below | BBB- / Baa3 is the investment-grade line (S) |
| **B3** | Issuer short-term debt cover | As L5 | As L5 | As L5 | Same test as L5 |
| **B4** | Duration longer than holding period. **Always ask the holding period** | 1 year or less | 1 to 3 years | More than 3 years\* | No benchmark |
| **B5** | Distress signs | None | Price below 80 per 100 | Spread above 10 percentage points over government bonds | S&P defines distressed bonds as spreads above 1,000 basis points [A49]. Price alone misleads for long bonds |

### A7.5 Rules

| Rule | Severity |
|---|---|
| Compare spreads only with the same currency, similar rating, tenor and ranking | n/a |
| Issuer credit uses L1 to L19, or K and N for banks and insurers | All High findings from these ratios count together as **one** High in the bond's Credit family. The issuer's core test is applied separately (A2.6). The issuer's Warnings are listed only. The rule on three Warnings uses the bond's own families |
| **Whose accounts:** use those of whoever must legally pay: the guarantor if there is one, otherwise the issuer. Companies that the payer doesn't own are outside its group, also for L15 | n/a |
| Perpetual or subordinated: check deferral, write-down and step-up terms | Medium (D) |
| Coupon deferred on any of the issuer's securities, and the terms allow it | High (D) |
| Keepwell deed: not a guarantee. Record it separately | Medium (S) |
| Rating below BBB- or Baa3 is below investment grade | Medium (S) |
| Unrated: run the full lender ratios on the issuer before any decision | Medium (D) |
| Sale limited to professional investors: confirm the buyer qualifies (section A10.3) | Critical if not |
| Payment missed when it was due, including a deferral the terms don't allow, or a distressed exchange that isn't finished. For a finished one, use the next row | Critical (S) |
| **A distressed exchange that is finished:** Critical for 12 months after it was completed, then High until three years after it. Any payment still missed stays Critical | As stated (D) [A126] |

**Ranking in a default (S):** secured, then senior unsecured, then subordinated, then perpetual or hybrid, then ordinary shares.

### A7.6 Real example: Silver Bond, August 2026 (V) [A32]

Three-year term, HK$50 billion target, interest linked to inflation with a **4.25% minimum**. Open to Hong Kong ID card holders born in 1967 or before. There is no secondary market, but the Government buys back at par plus accrued interest. So there is almost no price risk, and duration matters little.

## A8. Funds and ETFs

### A8.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix the exposure wanted | Intake | Exposure and benchmark |
| **2. Gather** | Collect key facts statement, factsheet and annual report | Fund site, SFC list | Documents and authorisation |
| **3. Process** | Use returns after fees with dividends included | Section A8.3 | Comparable returns |
| **4. Value** | Calculate tracking, cost and risk | F1 to F6 | Ratio table |
| **5. Cross-check** | Look for a cheaper fund on the same index | F4 | Cheaper choice or none |
| **6. Risks** | Check concentration, size and overlap | F3, F5 | Risk list |
| **7. Decide** | Select, keep or switch | Section A8.4, section A2.6 | Choice with reason |

### A8.2 Warning levels

| ID | Check | Formula | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|---|
| **F1** | Tracking difference | Fund return - index return, 1 year | Within 0.5 pts | Beyond 0.5 pts | Behind the index by more than 1.0 pt **and** by more than twice the fund's yearly charge | No benchmark. High by exception (A2.2). A gap much larger than the charge means something else is costing money. One year means the latest 12 months shown, with the same dates for fund and index. If the last calendar year would be High, list it as a risk |
| **F2** | Premium or discount | (Price - NAV) / NAV | Within 0.5% | 0.5% to 1.5% | Beyond 1.5%\* | No benchmark |
| **F3** | Largest holding, leaving out government bonds and cash funds | Largest holding in one company / NAV | 10% or less | 10% to 20% | Above 20% | 10% is the general SFC single-entity limit [A10] |
| **F4** | Extra cost | Ongoing charge - cheapest fund on the same index, or similar-fund median | 0.2 pts or less | 0.2 to 0.5 pts | Above 0.5 pts | No benchmark. See the note below on which funds count |
| **F5** | Fund size | Net assets | HK$800m or more | HK$400m to HK$800m | Below HK$400m | HK$400m is about US$50m. Since 2021, over 85% of US ETFs that closed were smaller than US$50m [A98]. No Hong Kong figure was found |
| **F6** | Active funds only: five-year result | Fund return - index return, five years | 0 pts or more | n/a | Below 0 pts | No benchmark. Replaces F1 for active funds |

- **F3:** add together everything the fund holds in one company: all its share classes and listings, such as its A and H shares, and its bonds.
- **F4, which funds count (D).** Use only live funds that the SFC has authorised for the public in Hong Kong, in the share class that a retail buyer can buy. Closed, leveraged and inverse funds and funds listed only abroad don't count. Name every fund used, with its charge.
  - **Index funds:** if at least one other fund follows the same index, compare with the **cheapest** of them. The same index in another currency counts as the same index. A buyer can get the same shares for less, so dearer funds must not hide the gap.
  - **If no other fund follows the same index, and for active funds and gold funds:** use the median of similar funds of the same type. Use at least three. With one or two, show the result, but F4 is at most a Warning.
- **F6 needs an index named by the fund itself,** in its offering document, key facts statement, factsheet or report. An index that the fund names only for comparing results counts, even if the fund says that it isn't managed against it. If the fund names no index at all, F6 is "not found" and the decision is **Hold** at best. Any mix of indexes that we choose is shown for information only.

### A8.3 Formulas

$$\text{Tracking error} = \text{StDev}(R_{\text{fund}} - R_{\text{index}}) \times \sqrt{12} \quad \text{(monthly data)}$$

$$\text{Sharpe} = \frac{R_p - R_f}{\sigma_p} \qquad \text{Information ratio} = \frac{R_p - R_b}{\text{Tracking error}} \qquad \beta = \frac{\text{Cov}(R_p, R_b)}{\text{Var}(R_b)}$$

$$\text{Alpha} = R_p - \left[R_f + \beta (R_b - R_f)\right] \qquad \text{Maximum drawdown} = \min_t \left(\frac{\text{Value}_t}{\text{Previous peak}} - 1\right)$$

$$\text{Total yearly cost} = \text{Ongoing charge} + \frac{\text{Entry fee} + \text{Exit fee} + \text{Bid-ask spread}}{\text{Years held}}$$

### A8.4 Rules

| Rule | Label |
|---|---|
| Public funds need SFC authorisation unless an exemption applies. This isn't a recommendation of the fund | V [A10] |
| A fund's exposure to a single entity is generally capped at **10%** of NAV, with exceptions | V [A10] |
| Fund borrowing is capped at **10%** of NAV | V [A10] |
| Passive ETFs must publish an indicative NAV at least every 15 seconds in trading hours, NAV daily and full holdings monthly | V [A10] |
| **ETF trades are exempt from Hong Kong stamp duty** since 13 February 2015 | V [A11] |
| Compare total returns after fees, against an index that includes dividends | S |
| **Leveraged or inverse products** aim at a multiple of one day's return. Held for longer than one day, the decision is **Sell** (A2.6) | D |

## A9. Commodities: gold

### A9.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Fix gold's role and target weight before looking at the price | Intake | Role and target weight |
| **2. Gather** | Collect gold price, 10 years of monthly prices and US inflation, real yields, US dollar and product terms | Licensed prices, official statistics, product documents | Dated inputs |
| **3. Process** | Convert units and add all costs | Section A9.2 | HKD price and break-even |
| **4. Value** | Check if the price is high, then compare scenarios. No DCF | G3, section A9.4 | G3 level, price range by scenario |
| **5. Cross-check** | Compare with the return on cash | Section A6 | Opportunity cost |
| **6. Risks** | Check premium, storage and who owes the gold | G1, section A9.4 | Risk list |
| **7. Decide** | Buy, buy less, hold or sell | G2, G3, sections A2.6 and A2.7 | Change in weight |

### A9.2 Formulas

$$\text{HKD per tael} = \text{USD per ounce} \times 1.20337 \times \text{USD/HKD rate}$$

$$\text{Dealer premium} = \frac{\text{Dealer price}}{\text{Spot value}} - 1 \qquad \text{Break-even rise} = \text{Purchase premium} + \text{Sale discount} + \text{Fees} \times \text{Years}$$

$$\sigma_p = \sqrt{w_g^2 \sigma_g^2 + w_o^2 \sigma_o^2 + 2 w_g w_o \rho \, \sigma_g \sigma_o}$$

The last formula shows if adding gold lowers portfolio risk. Here *g* is gold, *o* is everything else and *ρ* is their correlation.

$$\text{Real price} = \frac{\text{USD price per ounce}}{\text{US consumer price index}} \qquad G3 = \frac{\text{Real price today}}{\text{Average real price over the last 120 months}}$$

**For G3:** use monthly average prices. The 120 months include the current one, and today's price stands in for it. Use the latest published inflation figure if this month's isn't out.

### A9.3 Warning levels

| ID | Check | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **G1** | Premium over the gold price, for bars, coins and jewellery | 3% or less | 3% to 6% | Above 6% | No benchmark. High means **Hold**: the condition is to find a cheaper product |
| **G2** | Distance from target weight | 5 pts or less | 5 to 10 pts | Above 10 pts\* | No benchmark |
| **G3** | Is the price high? Real price / 10-year average real price | Below 1.5x | 1.5x to below 2.0x | 2.0x or more | Research finds weaker returns after high real prices [A96]. The 1.5x and 2.0x lines come from our own test (A9.5) |

**What G3 does:** High means the best decision is **Hold**. It never leads to Sell by itself, and it never overrides a confirmed Critical event. Warning is only listed as a risk. Healthy doesn't mean cheap.

### A9.4 Rules

| Rule | Label |
|---|---|
| No DCF, P/E or yield for gold, because it has no cash flow | S |
| Always show the return on cash as the opportunity cost | S |
| Falling real yields usually help gold. Rising real yields and a strong US dollar usually hurt it | S |
| Paper gold account: record who owes the gold and whether metal is allocated | S |
| Show the US 10-year real yield as background. It doesn't change the decision | D |

### A9.5 How G3 was tested

Monthly gold prices from December 1977 to November 2026 [A97]. "Lost money" is after US inflation, before trading costs.

| G3 when bought | Lost money after 3 years | Lost money after 5 years |
|---|---|---|
| **Below 1.5x** | 48% of 434 months | 49% of 410 months |
| **1.5x to below 2.0x** | 28% of 78 months | 33% of 78 months |
| **2.0x or more** | 87% of 40 months | 95% of 40 months |

- **Few separate cases.** Almost all the High results come from two peaks, 1979 to 1981 and 2009 to 2012.
- **One false alarm.** G3 was High in early 2008, and gold then rose about 12% a year for three years after inflation.
- **Not independent proof.** The 2.0x line was chosen with the same history. At 1.9x, 75% of purchases lost money after three years.
- **Still unknown.** G3 was High again from December 2025 to April 2026.
- US inflation for October 2025 was missing, so it was estimated from the months either side.

## A10. Alternatives

### A10.1 Workflow

| Stage | What the agent does | Uses | Output |
|---|---|---|---|
| **1. Frame** | Ask if the extra return pays for lock-up and fees | Intake | Question and time limit |
| **2. Gather** | Collect offering document, audited accounts, NAV and manager record | Uploads, SFC register and alert list | Documents and licence check |
| **3. Process** | Use net returns, split cash received from estimates | Section A10.2 | DPI and RVPI |
| **4. Value** | Calculate IRR, multiples and NAV discount | A1 to A5 | Ratio table |
| **5. Cross-check** | Compare with a listed equity ETF | Section A8 | Extra return or none |
| **6. Risks** | Check valuation date, debt, access and fraud signs | A1 to A5, section A10.3 | Risk list |
| **7. Decide** | Commit, pass or exit | Section A10.3, section A2.6 | Choice with reason |

### A10.2 Formulas and levels

$$0 = \sum_{t=0}^{n} \frac{CF_t}{(1+\text{IRR})^t}$$

$$\text{DPI} = \frac{\text{Cash paid out}}{\text{Cash paid in}} \qquad \text{RVPI} = \frac{\text{Remaining value}}{\text{Cash paid in}} \qquad \text{TVPI} = \text{DPI} + \text{RVPI}$$

| ID | Check | Healthy | Warning | High | Basis |
|---|---|---|---|---|---|
| **A1** | Age of the valuations behind the NAV, not of the NAV report | 3 months or less | 3 to 6 months | Over 6 months | SFC expects at least quarterly for listed alternative funds [A13] |
| **A2** | Discount to NAV, listed funds | 10% or less | 10% to 25% | Above 25% | No benchmark |
| **A3** | Fund borrowing / NAV | 20% or less | 20% to 30% | Above 30% | 30% is the SFC's expected limit for listed alternative funds [A13] |
| **A3, REITs only** | Borrowing / total assets | 40% or less | 40% to 50% | Above 50% | The SFC doesn't let a REIT borrow more than 50% of its total assets [A103]. The 40% line is ours |
| **A4** | DPI after year 6 | 0.5x or more | 0.2x to 0.5x | Below 0.2x\* | No benchmark |
| **A5** | TVPI after year 6 | 1.3x or more | 1.0x to 1.3x | Below 1.0x | Below 1.0x, investors have less than they paid in, and the core test fails (A2.6). The 1.3x line is ours |

**Always report net IRR, DPI and TVPI together.** A high IRR with a low DPI means most of the gain isn't cash yet.

**A fund that never closes** is an unlisted fund with no end date that takes in and pays out money all the time. Listed funds, listed REITs and bitcoin products aren't in this group. Money moves in and out, so DPI and TVPI have no meaning. A4 and A5 don't apply to funds that never close, or to listed REITs. The REIT line of A3 covers listed and unlisted REITs. Report its net yearly return since launch, and the date it launched. **If that return is below zero after three years or more, the core test fails** (A2.6). The three years are our own choice. Use the share class with the longest record, and count the three years from its launch to the date of the return figure. A return of exactly 0% passes. Show the return of the class the buyer would buy beside it.

### A10.3 Rules

| Rule | Label |
|---|---|
| Individual professional investor: portfolio of at least **HK$8 million** | V [A12] |
| Corporate professional investor: portfolio of at least HK$8 million or total assets of at least **HK$40 million** | V [A12] [A78] |
| Listed closed-ended alternative funds: expected size at least **HK$780 million**, borrowing not expected above **30%** of NAV, NAV at least quarterly. Treated as complex products, with a client knowledge check | V [A13] |
| Virtual assets: use SFC-licensed platforms only, and check the licence list | V [A14] |
| Virtual assets: no agreed valuation method. Show a total-loss case | S |
| A manager on the SFC alert list = **Critical** | D |

## A11. Hong Kong Listing Rules and related law

Status on 29 December 2026. **All Listing Rules here are P**: read from law firms and professional sites, not from HKEX. Part C shows how many sources agree on each. Before launch, a person should check each one against the official rulebook.

### A11.1 Results and reports

| Rule | Requirement | Agent action | Severity |
|---|---|---|---|
| **13.49(1)** | Annual results within **3 months** of year-end [A17] | Compare the date with the deadline | Late: High |
| **13.49(6)** | Interim results within **2 months** of the half-year [A17] | Same | Late: High |
| **13.46** | Annual report within **4 months**, and at least 21 days before the AGM [A17] | Same | Late: Medium |
| **13.48** | Interim report within **3 months** [A17] | Same | Late: Medium |
| **13.50** | Trading normally suspended if results are late [A29] | Search for suspension | **Critical** |
| **13.50A** | Trading normally suspended if annual results carry a disclaimer or adverse audit opinion. **Exception:** no suspension if it relates only to going concern. Regulators have signalled closer scrutiny of this exception [A54] | Read the audit opinion first, then check if going concern is the only reason | **Critical** |
| **13.51(4)** | Change of auditor, with reasons [A15] | Look for disagreement or unpaid fees | High if there is a dispute |

### A11.2 Events to search for by name

| Rule | Event | Severity |
|---|---|---|
| **13.09 and SFO Part XIVA** | Inside information must be disclosed as soon as reasonably practicable [A17] | Late or missing: High |
| **13.13, 13.14** | Advance to one entity above **8%** of total assets, or a rise of **3%** or more since the last disclosure [A15] | High |
| **13.16** | Financial help and guarantees for affiliated companies above **8%** of assets [A15] [A69] | High |
| **13.17** | Controlling holder pledges shares to secure the **issuer's own** debts or obligations. Personal loans aren't covered [A16] | High |
| **13.18** | A loan requires the controlling holder to do something, such as keep a minimum stake, and a breach would cause default on significant loans [A16] | Medium. High if close to breach |
| **13.19** | Breach of a significant loan, lender can demand repayment, no waiver [A15] | **Critical** |
| **13.25** | Winding-up petition, receiver or similar, for the company, its holding company or a major subsidiary [A15] | **Critical** |
| **13.24A** | Suspended companies must update the market **every three months** [A34] | **Critical** (the company is suspended) |

### A11.3 Suspension and delisting

| Rule | Requirement |
|---|---|
| **13.24** | The business must have enough operations and assets to stay listed [A29] |
| **6.01A** | A Main Board company suspended for **18 months** in a row can be delisted. For GEM it is **12 months** (9.14A) [A29] |

**Agent output:** suspension date, months elapsed, date the 18 months end, and which resumption conditions are still open.

### A11.4 Public float (from 1 January 2026) [A31]

| Case | Ongoing minimum |
|---|---|
| **Standard** | 25%, or the lower percentage set at listing |
| **Alternative** | At least **10%**, worth at least **HK$1 billion**. A new company can use it only after 125 trading days |
| **Mainland companies with other listed shares** | H shares in public hands worth at least **HK$1 billion**, **or** at least **5%** of the class |

Market value uses the average price over 125 trading days, weighted by volume [A72].

**If the float falls short:**
- First announcement within one business day, the recovery plan within 15 business days, then monthly updates. No action that lowers the float further [A52] [A72].
- It becomes a **significant shortfall** when the float is under 15% (or under half of a lower set limit) **and** is worth less than HK$500 million or is under 5% of the class. For mainland companies with other listed shares, it is when the H shares are under HK$500 million **and** under 5% [A53] [A72].
- After 18 months in significant shortfall (12 for GEM), the company is delisted [A53].
- **Severity:** shortfall = High. Significant shortfall = **Critical**.

### A11.5 Large transactions (Chapter 14) [A17] [A20]

| Class | Largest ratio | Shareholder vote |
|---|---|---|
| **Share transaction** | Acquisition under 5%, paid at least partly in new listed shares | No |
| **Discloseable** | 5% to under 25% | No |
| **Major** | 25% to under 100% (acquisition), under 75% (disposal) | Yes |
| **Very substantial** | 100% or more (acquisition), 75% or more (disposal) | Yes, at a meeting |

The five ratios are assets, profits, revenue, consideration and equity capital. Deals within 12 months may be added together (14.22).

### A11.6 Connected transactions (Chapter 14A) [A17] [A21]

| Size, leaving out the profits ratio | Treatment |
|---|---|
| Under **0.1%**; or under **1%** if connected only through a subsidiary; or under **5%** and below **HK$3 million** | Fully exempt |
| Under **5%**; or under **25%** and below **HK$10 million** | No circular or shareholder vote |
| Larger | Announcement and a vote, with interested holders abstaining |

The exemptions apply only on **normal commercial terms or better**. The full exemption doesn't cover issuing new shares to a connected person. Deals with people connected only at subsidiary level can also skip the vote if the board and independent directors approve them [A21] [A74].

### A11.7 New shares and dilution [A33]

| Rule | Limit |
|---|---|
| **13.36** | General mandate: up to **20%** of issued shares. For cash placings, the discount must be under **20%** |
| **7.19A** | A rights issue that raises shares or market value by more than **50%** in 12 months needs minority approval |
| **7.27B** | Rights issues, open offers and specific mandate placings with a value dilution of **25%** or more are barred, except in exceptional cases |

### A11.8 Ownership law

| Law | Trigger | Label |
|---|---|---|
| **SFO Part XV** | Holders of **5%** or more must disclose, normally within **3 business days** | V [A18] |
| **Takeovers Code, Rule 26** | Mandatory offer at **30%**, or a rise of more than **2%** in 12 months for holders of 30% to 50% | V [A19] |
| **Directors' dealings (Appendix C3)** | No dealing in the 60 days before annual results or 30 days before interim results | P [A17] |

### A11.9 Audit opinions (S)

| Opinion | Severity |
|---|---|
| Unmodified | None |
| Unmodified, with a going-concern paragraph | High |
| Qualified | High |
| Adverse, or disclaimer | **Critical** |

### A11.10 Changes that may come soon

HKEX consulted on Chapter 14 and 14A reforms until 30 November 2026. **These are proposals, not rules** [A35]:

| Now | Proposed |
|---|---|
| Five ratios | Drop the profits ratio |
| Major from 25% | Major from **50%**, but still 25% for financial help and investment deals |
| Very substantial classes | Removed |
| Connected subsidiary at 10% | At **30%** |

Keep these limits in a settings file, not in the code, so they can be changed quickly.

## A12. AI and compliance rules

| Rule | What the product does | Label |
|---|---|---|
| The SFC generally treats AI-made investment recommendations, advice or research for clients as **high-risk** | Version 1 stays internal | V [A22] |
| High-risk use needs model validation, a human checking facts, testing with varied prompts, and disclosures | PRD R11. Prompt variation is in PRD section 11 | V [A22] |
| Licensed firms planning high-risk AI use are reminded of their duty to **notify** the SFC | Open item in PRD section 16 | V [A23] |
| Personal data on application forms | Leave ID numbers and home addresses blank | PRD section 11 |

## A13. Real test values

Every value below comes from a real published document. Demo cases are in Appendix B of the PRD.

### A13.1 GDS Holdings, year 2025, RMB million [A36]

| Test | Real inputs | Expected | Level |
|---|---|---|---|
| Total debt, as the company reports it (includes finance leases) | 3,648.9 + 42,561.6 | 46,210.5 | n/a |
| Net debt, before operating leases | 46,210.5 - cash 14,306.0 | 31,904.5 | n/a |
| Operating lease liabilities | 110.1 + 1,203.5 | 1,313.6 | n/a |
| Net debt with all leases | 31,904.5 + 1,313.6 | 33,218.1 | n/a |
| **L1**, estimate | (5,403.5 - 469.7 tax expense - 3,459.3) / (1,634.9 + 3,648.9) | 0.28x | High |
| **L1**, without maintenance capex | (5,403.5 - 469.7) / (1,634.9 + 3,648.9) | 0.93x | High |
| **L2** | -55.8 / 1,634.9 | -0.03x | High (operating loss) |
| **L2**, before the impairment | (-55.8 + 1,561.2) / 1,634.9 | 0.92x | High |
| **L3**, adjusted | 33,218.1 / 5,403.5 | 6.15x | General: High. Long contracts: Warning |
| **L3**, unadjusted | 33,218.1 / (-55.8 + 3,459.3) | 9.76x | High in both |
| **L4**, adjusted | (46,210.5 + 1,313.6) / 5,403.5 | 8.80x | High in both |
| **L5**, cash only | 14,306.0 / 3,648.9 | 3.92x | Healthy |
| **L6** | 18,547.5 / 7,128.4 | 2.60x | Healthy |
| **L8** | 33,218.1 / 26,680.4 | 124.5% | High |
| **L9**, plain ratio, advances not taken off | 52,261.4 / 79,998.5 | 65.3% | Warning |
| **L13**, adjusted | 5,403.5 / 1,634.9 | 3.31x | Healthy |
| **L16** | (5,403.5 - 469.7 - 3,459.3) / 1,634.9 | 0.90x | High |
| **L17**, no undrawn lines collected | (14,306.0 + 3,298.9) / (3,648.9 + 4,610.6) | 2.13x | Healthy |
| **E1**, reported | 3,365.3 / 959.4 | 3.51x | Healthy |
| **E3** | 2,364.1 / (959.4 + 469.7) | 165% | Above 30%\*, so capped at Warning |
| **E1**, without the gain and the impairment | 3,365.3 / (959.4 - 2,364.1 + 1,561.2) | 21.50x | Healthy, but underlying profit is small |
| Free cash flow | 3,365.3 - 4,610.6 | -1,245.3 | n/a |
| Revenue growth | 11,432.3 / 10,322.1 - 1 | 10.8% | n/a |
| Adjusted EBITDA margin | 5,403.5 / 11,432.3 | 47.3% | n/a |

**What this shows**
- **Three families are High:** Repayment (L1), Interest cover (L2, L16) and Debt load (L3, L4, L8). Debt load counts once, not three times.
- **Short-term cash is Healthy.** L16 is 0.90x but L17 is 2.13x, so only one core test fails. Under section A2.4 the result is **"send with conditions"**, not "do not progress".
- **L5 and L17 leave out the operating leases due (110.1),** because under US rules their rent is already taken off EBITDA (A3.3).
- **What is approximate:** L1 uses tax expense, not tax paid. It uses all depreciation and amortisation as maintenance capex, and total short-term debt as scheduled principal. L3 and L4 may be slightly high, because only part of the operating lease cost could be added back to EBITDA.
- **The RMB 2,364.1 million gain** is from removing subsidiaries from the accounts. The company also reports a RMB 1,561.2 million impairment. Both are one-offs.

### A13.2 Hong Kong government bonds, interest on HK$10,000 [A37]

| Test | Real inputs | Expected |
|---|---|---|
| Silver Bond due 2027, paid April 2026 | 4.00%, 182 days / 365 | HK$199.45 |
| Retail infrastructure bond due 2027, paid 17 June 2026 | 3.50%, 182 days / 365 | HK$174.52 |

Both match the published amounts.

### A13.3 China Evergrande, RMB billion [A38]

| Test | Real inputs | Expected |
|---|---|---|
| Implied reported revenue, 2019 | 213.9 / 44.79% | About 477.6 |
| Implied revenue after correction, 2019 | 477.6 - 213.9 | About 263.7 |
| Implied reported revenue, 2020 | 350.2 / 69.03% | About 507.3 |
| Implied revenue after correction, 2020 | 507.3 - 350.2 | About 157.1 |

These are derived from the published amounts and percentages. Confirm against the annual reports.

### A13.4 Real loan conditions to test the covenant check [A24]

Read in full from clause 22 of the loan agreement.

| Condition | How the loan defines it | Level | For periods ending from |
|---|---|---|---|
| Debt service cover | Cash flow / (net finance charges + scheduled repayments + finance lease capital) | At least 1.10x | 31 March 2017 |
| Gross leverage | Total debt / EBITDA before exceptional items | At most 5.0x, 3.5x, 2.5x | 30 June 2017, 31 December 2017, 31 December 2018 |
| Interest cover | Cash flow / net finance charges | At least 1.75x, 2.25x, 3.0x, 4.0x | 31 December 2016, 31 March 2017, 30 September 2017, 31 March 2018 |
| Debt to equity | Total debt / contributed equity | At most 65:35 | First drawdown or 31 March 2016, whichever is earlier |

**Lesson for the agent:** always use the loan's own definitions when testing a covenant. They can differ from ours.

### A13.5 A real bank and a real insurer, 2025

**BOC Hong Kong (Holdings), 2388.HK** [A76]

| Test | Published figure | Level |
|---|---|---|
| **K1** CET1 ratio | 24.01%, against 7.5% plus its major-bank add-on (at most 3.5%) | Healthy |
| **K4** Impaired loan ratio | 1.14% | Healthy |
| **K5** Cost-to-income | 23.62% | Healthy |
| **K6** ROE | 11.51%. Needs a cost of equity | Not tested |

**AIA Group, 1299.HK** [A77]

| Test | Real inputs, US$ million | Expected | Level |
|---|---|---|---|
| **N1** Group coverage | 81,341 / 34,949 | 233% | Healthy. Matches the published 233% |

The CET1 figure comes from the results call and the two AIA amounts from a summary site. Confirm them in the annual reports.

### A13.6 Formulas with no real test yet

Updated after round 7.

- **Lender:** L10 and the bank statement method. L12, L14 and L15 were worked out for only a few companies in round 5. T1 to T4 and L18 were tested on real SME accounts with invented loans, not on a real loan request. L19 was first tested in round 5: High at Uptrend, Healthy at Hang Feng
- **Listed equity:** E8 (found only once, for Bank of Communications, with no shares pledged) and the theoretical ex-rights price. Four shares have earned a Buy: JD Sports and CNOOC (test log, round 7), Luk Fook (round 6), and Bank of Communications, by a thin margin (round 5). Crystal International's figures would too, once its audit opinion is read
- **Start-up:** S3 with real customer data, M2 and M3. S9 was first tested in round 5, on three start-ups. All were Healthy, so its Warning still needs a new case
- **Funds and alternatives:** tracking error, Sharpe, drawdown and IRR from cash flows. The information ratio was checked against one published figure (-1.49, ours -1.51 from rounded inputs)

Bond yield and duration were calculated on a real bond but not compared with a published figure. Each item needs one real case before it is used in a demo.

### A13.7 Three real borrowers

HK$ million for New World Development (17.HK, year to 30 June 2024) [A81] and CLP Holdings (2.HK, year 2024) [A82]. GDS is from A13.1.

| Test | New World | CLP | GDS |
|---|---|---|---|
| **EBITDA**, adjusted | 7,604.1 | 23,175 | RMB 5,403.5 |
| **L1** | 0.05x, High | 0.64x, Warning by the exception | 0.28x, High |
| **L13** | 1.38x, High | 10.28x, Healthy | 3.31x, Healthy |
| **L3** | 17.6x, High | 2.6x, Healthy | 6.15x, High |
| **L5** with lines | 1.07x, Healthy | 2.25x, Healthy | 3.92x, Healthy |
| **L8** as reported / perpetuals as debt | 59.4% / 90.0%, Warning | 55.5% / 55.5%, Healthy | 124.5%, High |
| **L9**, plain ratio, advances not taken off | 49.5%, Healthy | 52.9%, Healthy | 65.3%, Warning |
| **L16** base / Downside | 0.40x / 0.10x | 5.17x / 2.41x | 0.90x / 0.19x |
| **L17** base / Downside | 0.74x / 0.70x | 1.22x / 1.10x | 2.13x / 1.94x |
| **L17** without bank lines | 0.44x | 0.53x | 2.13x |
| **Suggested step** | **Do not progress** | **Send with conditions:** prove the bank lines are committed. Then send to approver | **Send with conditions:** only one core ratio is below 1.00x. Was "do not progress" under version 2 |
| **Decision (A2.7)** | **No lend** | **Lend with conditions** | **Lend with conditions** |

**L16 inputs**
- New World: (7,604.1 - 4,146.4 - 1,228.6) / 5,508.1
- CLP: (23,175 - 2,247 - 9,276) / 2,254

**L17 inputs**
- New World: (27,399.6 + 18,280.0) / (42,813.2 + 14,800 + 2,175.5 + 2,050.4)
- CLP: (4,976 + 30,982 + 18,674) / (15,997 + 18,773 + 7,832 + 2,259)

**What to know before using these**
- **These cases shaped the new rules, so they don't prove them.** Rounds 1 to 5 tested the rules on other companies (test log), but no round was clean.
- New World's capital spending comes from a results call summary. Its perpetual coupon is the holders' share of profit. Its ordinary dividend is left out because the company paused it, and payments to minority shareholders were not found.
- New World's tax is for the whole group, but its EBITDA is for continuing operations. This makes L16 slightly harsh.
- CLP's L17 is only just above 1.2x, and its reports don't say whether the bank lines are committed.
- "Do not progress" for New World is a cautious result, not a fact. Japan Credit Rating Agency rated it A, stable, in October 2024 [A83], and its lenders refinanced it in 2025.
- The trend flag was also tested: New World's L5 fell from 1.74x to 1.07x, down 39%, so the flag fires.

### A13.8 Investing side

Expected results under version 7. HSBC's uninsured deposits (K9) weren't checked. Above 50%, its decision would become Lend with conditions. **These cases shaped the rules, so they don't prove them.**

| Case | Key values | Step now | Decision | What happened |
|---|---|---|---|---|
| **Li Ning** (2331.HK), 17 March 2023, HK$57.70 [A84] | E1 0.96x, Warning. P/E 32.8x. Cash flow before working capital fell 31%, so the latest year is used. Weighted DCF value HK$30.9. The price needs 35% first-year growth, against 14.3% actual. Yearly return -11% | Do not progress | **Sell** | Shares fell nearly 70% in 2023 |
| **Tencent** (0700.HK), 20 March 2024, HK$288.9 [A85] | E1 1.93x, E4 3.9x, Healthy. P/E 21.9x. Before working capital, cash flow rose 38%, so the latest year is used. Weighted DCF value HK$326. The price needs 7% growth, against 10% actual. Yearly return 14%, above the required 10%. Only one method, so it can't be Buy | Watch | **Hold** | HK$519.50 a year later |
| **Credit Suisse**, 9 February 2023 [A86] | K1 14.1%, K2 144%. K5 121.7%: Warning. K6 on ROE of -16.1%, K7 loss for the year and CHF 110.5bn of withdrawals in a quarter: High in two families | Do not progress | **No lend** | Taken over by UBS in March 2023 |
| **HSBC**, 2024 [A87] | K1 14.9%. K4 2.4% and K5 50.2%, Warning. ROE 13.6% as reported, about 10.7% without the gain on selling its Canadian bank (estimate, K6) | Send to approver | **Lend** | ROTE 17.2% excluding notable items in 2025 |
| **ZhongAn** (6060.HK), 2020 [A88] | N2 120.9%, 113.3%, 102.5%, improving: Warning. N3 on ROE of 1.5%: High | Watch | **Hold** | 99.4% in the first half of 2021 |
| **WeWork**, August 2019 [A89] | S1 about 17 months on net loss, an estimate. S6 about 24x, Warning\*. Founder leased buildings to the company: High | Progress only if conditions are met | **Invest with conditions** | Listing withdrawn weeks later |
| **Klook**, November 2025 [A90] | M1 16.7%, M4 above zero. "Largest" claim rests on a report it paid for: not proven | Hold: cash and other questions open | **Don't invest for now** | Not checked |
| **New World 4.125% 2029**, November 2025 [A91] | Price 75.5, yield 12.6%, modified duration 3.2. Unrated: Warning. Perpetual coupons deferred: High. Issuer fails L16 and L17 on its June 2024 accounts (A13.7), so the core test fails | Avoid | **Sell** | Not checked |
| **Tracker Fund** (2800), November 2026 [A92] | F1 -0.08 points, F3 7.19%, F5 HK$130bn: Healthy | Progress | **Buy** | n/a |
| **Fubon 3-month deposit**, December 2026 [A93] | 3.35%, minimum HK$1,000,000, so HK$200,000 is above the protection limit: C2 Warning. Interest for 91 days HK$8,352 | Progress only with conditions: split it between two banks | **Deposit with conditions** | n/a |
| **BOC Hong Kong 9999 gold bar**, 28 December 2026 [A94] | HK$28,385 an ounce x 1.20337 = HK$34,158 a tael. Bank sells at HK$34,029: G1 -0.4%, Healthy. G3 1.48x at HK$7.80 per US dollar, Healthy but close to Warning | Hold until a target weight is given | **Hold** | n/a |
| **Yucaipa II**, 2008 fund held by CalPERS [A95] | A4 0.89x, Healthy. A5 0.91x: core test fails. Net IRR -1.3% | Avoid | **Don't invest** | Lost money |

- **DCF assumptions:** cost of equity 10%, exchange rates of RMB 0.877 and 0.922 per HK$.
- **Tencent before working capital, RMB billion [A124]:** 2023: 167.0 - 19.2 = 147.8. 2022: 88.4 + 18.5 = 106.9. Growth 9.8%. Yearly return 20% at a 9% cost of equity and 10% at 11%. At 0% starting growth the value is HK$218, a return of 0%.
- **DCF inputs, RMB billion, version 1 method** (after working capital). For Li Ning, version 2 adds back working capital of 1.133 in 2022 and takes out 0.826 in 2021. That gives 2.236 and 3.257

| | Li Ning, 2022 [A84] | Tencent, 2023 [A85] |
|---|---|---|
| Free cash flow after lease payments, latest year | 3.914 - 2.184 - 0.627 = 1.103 | 167.0, as the company reports it |
| One year earlier | 6.525 - 1.941 - 0.501 = 4.083 | 88.4 |
| Two years earlier | 2.763 - 0.746 - 0.325 = 1.693 | 108.1, the four quarters the company reported added up (33.2 + 17.3 + 24.1 + 33.5) |
| **Average used** | **2.293** | **121.1** |
| Net cash, leases left out | 19.05 | 54.74 |
| Minority interests | 0.0025 | 65.09 |
| Diluted shares, billion | 2.633, as reported | 9.610, as reported |
| Yearly return at a 9% / 11% cost of equity | -8% / -13% (version 2) | 12% / 3% |

- **Tencent's stakes in other companies** (about RMB 888 billion) are left out. They would add to the value, but the step would still be "watch", because a second method is missing.
- **What the 50% rule changed under version 1.** On the latest year alone, Li Ning would be HK$19 and -23.5%, and Tencent HK$368 and +19%. Neither step would change.
- **Li Ning's inputs come from its 2020, 2021 and 2022 annual reports.** It had no bank borrowings at the end of 2022.
- **Why data sites disagreed on Li Ning's 2022 capital spending, RMB billion:** one shows 2.044, which leaves out intangibles and investment property. Another shows 1.830, which leaves out property prepayments and investment property. The full figure is 2.184.
- **New World's bond** was tested on June 2024 accounts, the latest used in this file. Its June 2025 accounts were not tested, and they could change the result.
- **Unit check:** some gold sites use about 1.215 ounces for a tael. The Hong Kong tael is 1.20337.
- K1 was not compared with each bank's own requirement. Klook's and WeWork's cash flow figures were not found.

## A14. Still open

**What to settle first**

| When | Item | Until then |
|---|---|---|
| **Before the decision code is written** | Hans's approval of versions 10, 11 and 12. Version 9 is approved | C1 lists what changed |
| **Before real use** | Two passed test rounds (C5), qualified signatures (C2) and the rulebook check (C3). None of these holds up testing or a labelled demo | Internal testing only |
| **Can wait** | Everything else below | The written rule or a cautious default applies |

**Qualified finance reviewers (needed before real use)**
- [ ] Approve or change each **D** level, starting with those marked with an asterisk
- [ ] Approve the families, critical questions and decision table (A2.2 to A2.4), stress cases (A3.5) and sector adjustments (A3.4)
- [ ] Confirm that net debt includes leases
- [ ] Approve the new lender core test, L16, L17 and the L1 exception
- [ ] Approve the news check (A2.5), section A2.6, K7 (including its 10% exception), S6, A5 and the default DCF recipe
- [ ] Approve the five gap fixes listed in section C4
- [ ] Approve the 50% line for "unusual" cash flow in the default DCF recipe
- [ ] Approve the new levels from round 1: K8, S7, F6, C3, and High status for K4, F4, G1 and A2
- [ ] Approve "two High families = bad decision" for banks, insurers, shares, start-ups, bonds, funds and alternatives. It no longer applies to ordinary borrowers
- [ ] Approve the version 3 levels: the 8% DCF floor, K9, S8, F1 High, the 40% REIT line, and Sell for spreads above 10 points
- [ ] Approve the loan periods and T1 to T4 (A3.10), mainly the 3 years for start-ups and 20 years for property
- [ ] Approve the SME and corporate rules (A3.11), mainly the HK$500 million group sales line and the bank statement estimate
- [ ] Approve the Rules and governance family (A2.2), and the lender rule for N3 (A4.9)
- [ ] Approve the changes of versions 6 to 13 and the details listed with them (C1), mainly L18, L19, the quarterly loss test in K7, the changes to T3 and the target price
- [ ] Approve the strong borrower exception (A2.2) and Basel's default and loss rates for B1 (A7)
- [x] Tencent (A13.8) recalculated with cash flow before working capital. Still Hold, now only because a second method is missing
- [x] Tencent's 2021 free cash flow and 2023 diluted share count confirmed in its own results documents
- [x] L2, L13 and L16 now include capitalised interest (fix 10)

**Rule check by a person (needed before real use)**
- [ ] Check section A11 against the official rulebook
- [x] The HK$500 million line is confirmed in the final Banking (Capital) Rules (A3.10) [A122]
- [ ] Recheck L3, L4, L13 and L14 when S&P finalises its draft (comments close 15 January 2027)
- [ ] Recheck Chapters 14 and 14A when HKEX publishes its conclusions
- [ ] Recheck section A3.7 when HKMA finalises CR-G-2 (consultation closes 11 January 2027)

**Team**
- [ ] Decide if and when goals C, B, F, G and A are added
- [x] Round 4 run on 29 new cases under version 6. Not a clean round
- [x] Round 5 run on 30 new cases under version 7. Not a clean round
- [x] The 17 rule changes and 16 wording corrections from round 5 approved and applied in version 8
- [x] Round 6 run on 30 new cases under version 8. It did not pass
- [x] Proposals 119, 120 and 123 approved on 30 December 2026. Hans told us that Dixon approves too
- [x] Version 9 written with 119, 120 and 123, after testing them on more companies (test log). Numbers 121 and 122 were withdrawn, because each rests on one company
- [x] Round 7 run on 30 new cases under version 9. It did not pass
- [x] Round 8 run on 30 new cases under version 10. It did not pass: 21 of 30
- [x] Round 9 run on 30 new cases under version 11. It did not pass: 24 of 30
- [x] Round 10 run on 30 new cases under version 12. It did not pass: 25 of 30
- [ ] **Decide what to do with the five causes from round 10** (test log). After the submission: no rule changes before 3 January 2027
- [ ] **Hans to approve or reject versions 10, 11 and 12** (C1, changes 124 to 140). Changes 124 and 125 deal with the two limits that gave wrong or doubtful decisions in round 7. Changes 126, 127, 129 and 130 deal with four more, and 131 and 132 partly with loss-making growth companies and small fines. The limits that are left are in the test log
- [x] A3.11 tested on six real SMEs with audited accounts (test log, version 6 rerun and round 4)
- [ ] Test the bank statement method. No company publishes its bank statements, so this needs a real applicant or an invented one
- [ ] Open Crystal International's 2023 annual report by hand, and check the audit opinion and share pledges. If both are clean, it is a Buy
- [ ] Find real test cases for section A13.6
- [x] A new company in an established group (A3.10) and the beta at a public offer (A4.5) are settled in version 8
- [ ] Update the PRD to match this file: the IDs (K1 to K9, L1 to L19, S1 to S9, T1 to T4) and the decisions in A2.7
- [ ] Set who updates the Base Rate, fees and rule limits, and how often. **Suggested:** Dixon or Hans, on the first of each month and before every demo

## A15. Sources

"Extract" means a search extract was read, not the full page.

**[A1]** HKICPA, HKFRS 18 articles (extract): <https://aplus.hkicpa.org.hk/jul-24-hkfrs-18-a-paradigm-shift-in-financial-performance-presentation/>

**[A2]** HKMA, CR-G-2, current version: <https://www.hkma.gov.hk/media/eng/img/key-functions/banking-stability/supervisory-policy-manual/CR-G-2.pdf>

**[A3]** HKMA, consultation on CR-G-1, CR-G-2 and CR-G-3: <https://brdr.hkma.gov.hk/eng/doc-ldg/current/20261208-3-EN>

**[A4]** HKMA, Exposure Limits (extract): <https://www.hkma.gov.hk/eng/key-functions/banking/banking-legislation-policies-and-standards-implementation/exposure-limits/>

**[A5]** HKMA, CR-G-9 Exposures to Connected Parties: <https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20241021-5-EN/20241021-5-EN.pdf>

**[A6]** Companies Ordinance, Part 8 (extract): <https://www.cr.gov.hk/en/companies_ordinance/docs/part8-e.pdf> ; effect of late filing (extract): <https://hkics.org.hk/company-secretary/register-of-charges/>

**[A7]** HKMA, Guideline on loan classification system, May 1999: <https://www.hkma.gov.hk/media/eng/doc/key-functions/banking-stability/banking-policy-and-supervision/regulatory-framework/ma(bs)2aci(app2)_e.pdf>

**[A8]** PKF, IFRS 9 expected credit losses (extract; HKFRS 9 follows IFRS 9): <https://www.pkf-l.com/insights/ifrs-9-expected-credit-losses-an-overview/>

**[A9]** Hong Kong Deposit Protection Board (extract): <https://www.dps.org.hk/index_EN.html>

**[A10]** SFC, Handbook for Unit Trusts and Mutual Funds, Nov 2026 (relevant sections), and SFC fund FAQs (extract): <https://www.sfc.hk/-/media/EN/assets/components/codes/files-current/web/codes/sfc-handbook-for-unit-trusts-and-mutual-funds/sfc-handbook-for-unit-trusts-and-mutual-funds.pdf>

**[A11]** Inland Revenue Department, ETF stamp duty: <https://www.ird.gov.hk/eng/faq/ETFs.htm>

**[A12]** Cap. 571D (extract): <https://www.elegislation.gov.hk/hk/cap571D> ; SFC consultation 10CP6 (extract): <https://apps.sfc.hk/edistributionWeb/gateway/EN/consultation/listing-and-takeovers/openFile?refNo=10CP6>

**[A13]** SFC, listed closed-ended alternative asset funds: <https://apps.sfc.hk/edistributionWeb/gateway/EN/circular/products/product-authorization/doc?refNo=25EC9>

**[A14]** SFC, funds with exposure to virtual assets (extract): <https://apps.sfc.hk/edistributionWeb/gateway/EN/circular/doc?refNo=26EC31>

**[A15]** Charltons, Responsibilities of directors of Main Board companies, written January 2016, page last changed June 2026 (first part read): <https://charltonslaw.com/hong-kong-law/responsibilities-of-directors-of-companies-listed-on-the-main-board-of-the-stock-exchange-of-hong-kong-limited/>

**[A16]** Hong Kong Stock Loans (a lender's website), Listing Rules 13.17 and 13.18, Oct 2026: <https://hkstockloans.com/insights/listing-rules-13-17-13-18-share-pledges>

**[A17]** 1BusinessWorld, Hong Kong continuing obligations, 2026: <https://1businessworld.com/ipo-center/hong-kong/continuing-obligations/>

**[A18]** SFC, Outline of Part XV, May 2024 (3 business days read): <https://www.sfc.hk/-/media/EN/assets/components/codes/files-current/web/outline-of-part-xv-of-the-securities-and-futures-ordinance-cap571-disclosure-of-interests/Part-XV-Outline-24-May-2024-English.pdf> ; SFC, SFO Part XV (extract): <https://www.sfc.hk/en/Rules-and-standards/Securities-and-Futures-Ordinance-Part-XV---Disclosure-of-Interests>

**[A19]** SFC, Takeovers Code (extract): <https://www.sfc.hk/-/media/EN/assets/components/codes/files-current/web/codes/the-codes-on-takeovers-and-mergers-and-share-buy-backs/the-codes-on-takeovers-and-mergers-and-share-buy-backs.pdf>

**[A20]** Han Kun Law Offices, listed company handbook, 2024 (extract): <https://www.hankunlaw.com/upload/portal/20240625/fad7451a4eafd62d9e037f1edae02fd1.pdf>

**[A21]** Charltons, connected transactions (extract): <https://charltonslaw.com/hong-kong-law/the-connected-transactions-rules-in-hong-kong/>

**[A22]** SFC, circular 24EC55, generative AI: <https://apps.sfc.hk/edistributionWeb/gateway/EN/circular/doc?refNo=24EC55>

**[A23]** SFC, circular 26EC32 (extract): <https://apps.sfc.hk/edistributionWeb/api/circular/list-content/circular/intermediaries/supervision/doc?lang=EN&refNo=26EC32>

**[A24]** GDS term loan agreement, SEC exhibit 4.4 (clause 22 on financial covenants read): <https://www.sec.gov/Archives/edgar/data/1526125/000104746916015923/a2229616zex-4_4.htm>

**[A25]** ECB leveraged transactions guidance, summarised by Cleary Gottlieb (the 4.0x and 6.0x levels read): <https://www.clearygottlieb.com/-/media/organize-archive/cgsh/files/publication-pdfs/alert-memos/2016/20161141-ecb-guidance-on-leveraged-transactions.pdf> . A European benchmark, not a Hong Kong rule

**[A26]** UBS Asset Management, China's three red lines, 2021 (extract): <https://ubs.com/global/en/asset-management/insights/china/2021/china-three-red-lines.html> . A 2020 policy for mainland developers, used here only as a benchmark

**[A27]** HKMA, Adjustment of Base Rate, 10 December 2026 (extract): <https://www.hkma.gov.hk/eng/news-and-media/press-releases/2026/12/20261210-3/>

**[A28]** Delta Asia, Hong Kong stock charges from 1 March 2026 (extract): <https://www.delta-asia.com.hk/wp-content/uploads/%E9%A6%99%E6%B8%AF%E8%AD%89%E5%88%B8%E6%94%B6%E8%B2%BB_Eng_202602.pdf> ; HKSI Paper 8 notes, October 2026 (extract): <https://hksiprep.hk/notes/p8-stock-market-administration>

**[A29]** Hong Kong Stock Loans, Trading suspension and delisting risk, 2026: <https://hkstockloans.com/insights/trading-suspension-delisting-pledged-hkex-shares>

**[A30]** Charltons, Listing Rule changes effective 4 August 2025: <https://www.charltonslaw.com/hkex-listing-rule-changes-effective-4-august-2025-further-consultation-on-ongoing-public-float/> ; KPMG, August 2025 (extract): <https://assets.kpmg.com/content/dam/kpmg/cn/pdf/en/2025/08/hk-capital-markets-05-25.pdf>

**[A31]** AW Lawyers, Listing on HKEX (extract): <https://awlawyers.co/blog/hkex-ipo-guide-listing-hong-kong-stock-exchange> ; Bird & Bird (extract): <https://www.twobirds.com/en/insights/2026/china/hkex-revises-ongoing-public-float-requirements-what-listed-issuers-need-to-know> ; JSM (extract): <https://www.jsm.com/publications/2025/hong-kong-stock-exchange-announces-more-flexible-public-float-requirements-for-2026/>

**[A32]** HKSAR Government, Silver Bond, 6 August 2026: <https://www.info.gov.hk/gia/general/202608/06/P2026080600626.htm>

**[A33]** Charltons, capital raising rules (extract): <https://www.charltonslaw.com/tightened-hong-kong-listing-rules-on-capital-raisings-by-listed-issuers-effective-3-july-2018/> ; HKSI Paper 7 notes (extract): <https://hksiprep.hk/notes/p7-equity-market>

**[A34]** Modern Land (China), announcement, July 2026 (extract): <https://www.modernland.hk/u/cms/modernlandEn/202607/13164249dnw0.pdf>

**[A35]** Charltons, Phase 2 consultation, 2026: <https://charltonslaw.com/hkex-listing-rules-consultation-2026-phase-2-reforms/> ; Stevenson, Wong & Co. (read): <https://www.sw-hk.com/the-stock-exchange-of-hong-kongs-consultation-paper-on-listing-framework-competitiveness-review-phase-2-key-takeaways/>

**[A36]** GDS 2025 results, SEC Form 6-K: <https://www.sec.gov/Archives/edgar/data/1526125/000110465926029094/tm269058d1_ex99-1.htm>

**[A37]** Hong Kong Government Bonds, interest rates (extracts): <https://www.hkgb.gov.hk/en/infrastructurebond/infra_silver_Rates.html> ; <https://www.hkgb.gov.hk/en/infrastructurebond/infra_retail_Rates.html>

**[A38]** The Standard, SFC and PwC agreement, April 2026 (extract): <https://www.thestandard.com.hk/finance/article/330113/HK-securities-watchdog-reaches-a-deal-with-PwC-for-1-bln-compensation-over-China-Evergrande-audits>

**[A39]** S&P, Business Risk/Financial Risk Matrix Expanded, 2009, financial risk table (extract, filed with the Kentucky PSC). An older version of S&P's method: <https://psc.ky.gov/pscecf/2025-00114/kyle.j.smith124.civ%40army.mil/09232025013307/MPG_Copyright_Protected_WP_19.pdf>

**[A40]** HKMA, Countercyclical macroprudential measures, 16 October 2024 (extract): <https://www.hkma.gov.hk/eng/news-and-media/press-releases/2024/10/20241016-4/>

**[A41]** S&P rating report on Becle, 2023, liquidity test of 1.2x (extract): <https://cuervo.com.mx/documents/ratings/2023/BECLE_S-P_SEP.06.2023.pdf>

**[A42]** HKFRS 8 Operating Segments, major customers (extract): <https://hkicpa.org.hk/-/media/HKICPA-Website/Members-Handbook/volumeII/hkfrs8.pdf> ; the 10% test as explained by Deloitte for the matching US rule (extract): <https://dart.deloitte.com/USDART/home/codification/presentation/asc280-10/roadmap-segment-reporting/chapter-5-entity-wide-disclosures/5-7-information-about-major-customers>

**[A43]** S&P Global Ratings, interest cover research (extract): <https://spglobal.com/_assets/documents/ratings/research/101588287.pdf>

**[A44]** AnalystPrep and Princeton Review, CFA study notes on accounting warning signs (extracts): <https://analystprep.com/cfa-level-1-exam/?p=3980> ; <https://origin-www2.princetonreview.com/cms-content/12_FSA_accounting_warning_signs.pdf>

**[A45]** TechCrunch, How much runway, April 2022 (extract): <https://techcrunch.com/2022/04/08/does-your-startup-have-enough-runway-5-factors-to-consider/amp/>

**[A46]** Rework, summary of David Sacks's burn multiple post (extract): <https://resources.rework.com/libraries/startup-terms/burn-multiple>

**[A47]** Andreessen Horowitz, LTV:CAC (extract): <https://a16z.com/why-do-investors-care-so-much-about-ltvcac/>

**[A48]** Joe Knowles, SaaS metrics (extract): <https://medium.com/@joeknowlesuk/saas-metrics-what-am-i-aiming-for-ba82bc23382d>

**[A49]** S&P Global Ratings, This Month in Credit, 2024 (extract): <https://www.spglobal.com/ratings/en/research/articles/240429-this-month-in-credit-2024-data-companion-13015488>

**[A50]** Morningstar Australia, ETF closure risk (extract): <https://www.morningstar.com.au/etfs/young-invested-is-your-etf-risk-failure>

**[A51]** Norton Rose Fulbright, September 2025 (extract): <https://www.nortonrosefulbright.com/content/dam/nrf-eds/media-library/files/client-alert-ipo-price-discovery-and-open-market-20250922-and-30-exe-typesetted.pdf> ; Lexology (extract): <https://www.lexology.com/library/detail.aspx?g=bfd31cf6-3c77-429a-a860-80f24f64279a> ; Law.asia (extract): <https://law.asia/hkex-listing-rule-changes/>

**[A52]** Latham & Watkins, on the proposal later adopted (extract): <https://www.lw.com/admin/upload/SiteAttachments/Hong-Kong-Stock-Exchange-Publishes-Conclusions-on-IPO-Price-Discovery-and-Open-Market-Reforms.pdf> ; Stephenson Harwood, final rules (extract): <https://www.shlegal.com/media/2xxe3dez/stephenson-harwood-hkex-unveils-new-ongoing-public-float-requirements.pdf>

**[A53]** YYC Legal (extract): <https://www.yyc-ec.com/new-open-market-requirements-and-ipo-offering-mechanisms-in-hong-kong> ; JML, January 2026 (extract): <https://www.jmaklegal.com/wp-content/uploads/2026/01/FS_Regulatory_Update_JML-20260130.pdf>

**[A54]** Charltons, audit disclaimers and suspension (extract): <https://www.charltonslaw.com/hkex-to-suspend-listed-issuers-for-audit-disclaimers-and-adverse-opinions/> ; Deacons (extract): <https://www.deacons.com/news-and-insights/publications/hkex-introduces-suspension-requirement-for-listed-issuers-with-disclaimer-adverse-audit-opinions.html> ; Stevenson, Wong & Co. (extract): <https://www.sw-hk.com/corporate-law/>

**[A55]** HKICPA, change of auditors of a listed issuer (extract): <https://www.hkicpa.org.hk/professionaltechnical/whatsnew/docs/1_207A.pdf>

**[A56]** Hengxin Technology circular, 2014, table of Hong Kong rules (extract): <https://links.sgx.com/FileOpen/Hengxin%20Circular%202014.ashx?App=Prospectus&FileID=22005>

**[A57]** Lexology, compliance guide for listed companies (extract): <https://www.lexology.com/library/detail.aspx?g=30ac0e4d-94eb-459a-8510-95142516470a> ; Squadron Capital, a lender (extract): <https://squadroncapital.com/resources/guides/hkex-controlling-shareholder-share-pledges>

**[A58]** Skadden, 2017 (extract): <https://www.skadden.com/-/media/files/publications/2017/06/hong_kong_ipo.pdf> ; BDO Hong Kong, August 2024 (extract): <https://www.bdo.com.hk/getattachment/89af09d8-ace4-4ec1-a736-b6ce75331ac6/(FINAL)-Gateway-to-Hong-Kong-Listings.pdf> ; HKSI Paper 1 notes (extract): <https://hksiprep.hk/notes/p1-accessing-public-capital>

**[A59]** Hong Kong Stock Loans, directors' Model Code (extract): <https://hkstockloans.com/insights/directors-model-code-pledging-hkex-shares>

**[A60]** S&P Global Ratings, Request for Comment: General Corporate Methodology, 1 December 2026. A draft: the January 2024 version stays in force until it is final: <https://www.taiwanratings.com/portal/front/customArticle/12e7b19b-0c39-405c-955f-b868c45862b5>

**[A61]** AnalystPrep, CFA Level II return concepts (extract): <https://analystprep.com/study-notes/cfa-level-2/return-concepts/>

**[A62]** Morgan Stanley Investment Management, Underestimating the Red Queen (extract): <https://www.morganstanley.com/im/publication/insights/articles/article_underestimatingtheredqueen.pdf>

**[A63]** HKMA, countercyclical capital buffer, 0.5% (extract): <https://www.hkma.gov.hk/eng/key-functions/banking/banking-legislation-policies-and-standards-implementation/countercyclical-capital-buffer-ccyb/> ; Timothy Loh, HKMA capital rules, December 2025 (extract): <https://www.timothyloh.com/insights/latest-news/ca-g-1-overview-of-capital-adequacy-regime-for-locally-incorporated-authorized-institutions-20251219> ; HKMA, systemically important banks, December 2025 (extract): <https://www.hkma.gov.hk/eng/news-and-media/press-releases/2025/12/20251231-8/>

**[A64]** HKMA, Half-Yearly Report, September 2026, chapter 5 (extract): <https://www.hkma.gov.hk/media/eng/publication-and-research/bulletin/202609/Chapter5.pdf>

**[A65]** KPMG, Hong Kong Banking Report 2026 (extract): <https://kpmg.com/cn/en/insights/2026/06/hong-kong-banking-report-2026/overview-of-financial-results.html>

**[A66]** HKMA Bulletin, June 2026, liquidity minimum (extract): <https://www.hkma.gov.hk/media/eng/publication-and-research/bulletin/202606/ra1.pdf> ; Open Exam Prep, CFA study guide on financial institutions (extract): <https://open-exam-prep.com/study-guides/cfa-level2/financial-statement-analysis/financial-institutions-analysis>

**[A67]** Insurance Authority, risk-based capital regime (extract): <https://ia.org.hk/en/supervision/reg_insurers_lloyd/an_overview_of_the_risk_based_capital_regime.html> ; Skadden, July 2026 (extract): <https://www.skadden.com/insights/publications/2026/07/chapter-15-the-prudential-solvency-regimes>

**[A68]** Insurance Journal, combined ratio (extract): <https://www.insurancejournal.com/news/national/2001/03/19/13856.htm> ; also the study guide in [A66]

**[A69]** Deloitte, Hong Kong disclosure checklist, 2008, Rule 13.16 (extract). Old, so check it in the rulebook: <https://s.iasplus.deloitte.com/content/4a0d3b1b-a56a-4962-99b6-d1561e081e73>

**[A70]** HKICPA, HKFRS 7, currency sensitivity (extract): <https://www.hkicpa.org.hk/ebook/HKSA_Members_Handbook_Master/volumeII/hkfrs7.pdf>

**[A71]** Andreessen Horowitz, 13 Metrics for Marketplace Companies, 2020 (extract): <https://a16z.com/13-metrics-for-marketplace-companies/>

**[A72]** Charltons, ongoing public float rules, January 2026 (read): <https://www.charltonslaw.com/legal/newsletters/702/new-ongoing-public-float-requirements-for-hkex-listed-companies-from-1-january-2026.pdf>

**[A73]** HKMA, Liquidity (read): <https://www.hkma.gov.hk/eng/key-functions/banking/banking-legislation-policies-and-standards-implementation/liquidity/>

**[A74]** Hong Kong Chartered Governance Institute, Guidance Note on Connected Transactions (extract): <https://www.hkcgi.org.hk/media/publication/attachment/PUBLICATION_A_2377_Guidance_Note_on_Connected_Transactions_-_A_Practical_Guide_to_Good_Governance_(English).pdf>

**[A75]** July 2026 listing reforms: Howse Williams (extract): <https://www.howsewilliams.com/en/consultation-conclusions-on-competitiveness-review-of-listing-framework/> ; O'Melveny (extract): <https://www.omm.com/media/13fbdsfo/hkex-listing-framework-competitiveness-review-key-takeaways-ev.pdf>

**[A76]** BOC Hong Kong (Holdings), 2025 results (extract): <https://www.bochk.com/dam/bochk/an/2026/20260330a_en.pdf> ; results call, CET1 ratio (extract): <https://stockanalysis.com/quote/hkg/2388/transcripts/380123-h2-2025/>

**[A77]** AIA Group, 2025 results (extract): <https://www.aia.com/content/dam/group-wise/en/docs/investor-relations/2026/AIA%20Group%202025%20Annual%20Results%20Ann%20(Eng).pdf> ; capital amounts (extract): <https://www.sureligence.com/companies/aia-group/>

**[A78]** Investor and Financial Education Council, professional investors (extract): <https://ifec.org.hk/web/en/financial-products/investment/market-intermediaries/financial-market/professional-investors/qualification-of-prof-investors.html> ; Baker McKenzie, December 2025 (extract): <https://insightplus.bakermckenzie.com/bm/banking-finance_1/hong-kong-importance-and-pitfalls-of-professional-investor-classification>

**[A79]** S&P Global Ratings, Liquidity Descriptors for Global Corporate Issuers (sections on "adequate", sources and uses read): <https://maalot.co.il/Publications/MT20170309124234.pdf>

**[A80]** CLP Group, note on liability or equity, explaining 50% equity credit (extract): <https://www.clpgroup.com/content/dam/clp-group/channels/investor/document/3-3-financial-reports/ams/CLP%20Liability%20or%20Equity%20E_1119.pdf.coredownload.pdf>

**[A81]** New World Development, results for the year to 30 June 2024 (most pages read): <http://pdf.nwd.com.hk/lib/NWD_FY24%20AR_ENG.pdf> ; capital spending, results call summary (extract): <https://www.gurufocus.com/news/2536213/new-world-development-co-ltd-nwwdf-q4-2024-earnings-call-transcript-highlights-key-financial-metrics-and-strategic-insights> ; covenant waivers, Reuters brief (extract): <https://itiger.com/news/2514341625>

**[A82]** CLP Holdings, 2024 annual report: financial review (extract): <https://www.clpgroup.com/content/dam/clp-group/channels/investor/document/3-3-financial-reports/2024/e_2024E108.pdf.coredownload.pdf> ; financial statements (extract): <https://www.clpgroup.com/content/dam/clp-group/channels/investor/document/3-3-financial-reports/2024/e_2024E113.pdf.coredownload.pdf>

**[A83]** Japan Credit Rating Agency, New World Development (extract): <https://jcr.co.jp/en/ratinglist/corp/13160/release>

**[A84]** Li Ning annual reports, cash flow statements read: 2020 (page 129) <https://doc.irasia.com/listco/hk/lining/annual/ar245717-e02331.pdf> ; 2021 (pages 144 and 145) <https://doc.irasia.com/listco/hk/lining/annual/ar262806-e02331.pdf> ; 2022 (pages 142, 143, 148, 149 and 216) <https://doc.irasia.com/listco/hk/lining/annual/ar280739-e02331.pdf> . Li Ning's own investor site links to these copies. They were opened with Hans's approval, as an exception to the rule on mirror sites ; revenue (extract): <https://sgbonline.com/li-ning-posts-double-digit-sales-growth-in-2022-despite-sporadic-covid-shutdowns/> ; price, SCMP (extract): <https://scmp.com/business/china-business/article/3213914/li-ning-shares-lose-10-cent-chinese-sportswear-brand-reports-weaker-expected-2022-profits> ; 2023 fall, RTHK (extract): <https://news.rthk.hk/rthk/en/component/k2/1745481-20240320.htm>

**[A85]** Tencent: own results documents, 2021 first quarter (extract): <https://static.www.tencent.com/uploads/2021/05/20/46c908329b03d6d2e3cf9879d1fc2ea0.pdf> , second quarter (read): <https://static.www.tencent.com/uploads/2021/08/18/56f0153d6360435934c7d66aede5e161.pdf> , third quarter (extract): <https://static.www.tencent.com/uploads/2021/11/10/57d32da50c1d7abe221d7f9ca9ec3dcb.pdf> , full year 2021 (read): <https://static.www.tencent.com/uploads/2022/03/23/08030c33af5d5ae19d4978a0c4cb2c25.PDF> , full year 2023 with diluted shares (read): <https://static.www.tencent.com/uploads/2024/03/20/24a000d9b92e5f16ce75c7df13a3aee4.pdf> ; 2023 results release (read): <https://www.prnewswire.com/apac/news-releases/tencent-announces-2023-annual-and-fourth-quarter-results-302094552.html> ; free cash flow, results slides (extract): <https://investgame.net/news/pdf/tencent-fy2023-earnings-release/> ; 2022 free cash flow and its 18% fall, results slides (read): <https://investgame.net/news/pdf/tencent-fy2022-earnings-release/> ; 2023 report summary (extract): <https://gameindustrylibrary.com/documents/2023-annual-report-pdf> ; 2024 results (extract): <https://manilatimes.net/2025/03/19/tmt-newswire/pr-newswire/tencent-announces-2024-annual-and-fourth-quarter-results/2075971> ; 2024 price (extract): <https://tyr-jour.hkbu.edu.hk/2024/03/21/investors-bullish-about-tencents-stock-after-annual-results-released/> ; 2025 price (extract): <https://yicaiglobal.com/news/chinas-tencent-drops-despite-annual-profit-soaring-68-on-more-income-from-ai-advertising>

**[A86]** Credit Suisse, fourth quarter 2022 results (extract): <https://Credit-suisse.com/media/assets/corporate/docs/about-us/investor-relations/financial-disclosures/results/csg-earningsrelease-4q22.pdf> ; Fitch comment (extract): <https://Credit-suisse.com/media/assets/about-us/docs/investor-relations/debt-investors/ratings-credit-reports/csg-fitch-ratings-earnings-commentary-20230210.pdf>

**[A87]** HSBC, 2024 results release (read): <https://www.hsbc.com/-/files/hsbc/investors/hsbc-results/2024/annual/pdfs/hsbc-holdings-plc/250219-annual-results-2024-media-release.pdf> ; key metrics (extract): <https://quantisnow.com/insight/sec-form-6k-filed-by-hsbc-holdings-plc-5895736> ; loans by stage, SEC (extract): <https://www.sec.gov/Archives/edgar/data/1089113/000108911325000040/R58.htm>

**[A88]** ZhongAn, 2020 results (extract): <https://en.prnasia.com/releases/apac/zhongan-online-announces-2020-annual-results-312412.shtml> ; ROE and first half 2021 (extract): <https://www.businesswirechina.com/en/news/48673.html>

**[A89]** WeWork, Form S-1 (part read): <https://www.sec.gov/Archives/edgar/data/1533523/000119312519220499/d781982ds1.htm> ; lease commitments (extract): <https://www.calcalistech.com/articles/0,7340,L-3768375,00.html> ; founder leases (extract): <https://www.fox5ny.com/news/wework-reveals-rapid-growth-and-massive-losses-ahead-of-ipo>

**[A90]** Klook, filing announcement (extract): <https://www.klook.com/newsroom/Form-F-1-public> ; PhocusWire (extract): <https://www.phocuswire.com/klook-first-public-step-us-ipo>

**[A91]** New World bonds, iFAST prices (extract): <https://www.ifastgm.com.sg/igm/article/view/rcms342882/bond-update-new-world-development-announced-exchange-offer-for-usd-bonds> ; coupon deferral (extract): <https://sg.news.yahoo.com/world-distress-worsens-shock-delay-213000418.html>

**[A92]** Tracker Fund of Hong Kong factsheet at 30 November 2026, including the largest holding (read): <https://www.trahk.com.hk/content/dam/hsvm/trahk/fund_docs/offering/TraHK_Factsheet-English.pdf>

**[A93]** StashAway, Hong Kong deposit rates, December 2026 (extract): <https://www.stashaway.hk/r/best-hkd-time-deposit-interest-rates-and-offers>

**[A94]** Bank of China (Hong Kong), precious metal prices (extract): <https://www.bochk.com/whk/rates/preciousMetal/preciousMetalTradingPrices-enquiry.action?lang=en> ; tael weight (extract): <https://www.bullionstar.com/charts/gold-price-today>

**[A95]** CalPERS, private equity fund performance (extract): <https://www.calpers.ca.gov/a/investments/about-investment-office/investment-organization/pep-fund-performance-print>

**[A96]** Erb and Harvey, The Golden Dilemma, NBER working paper 18706 (extract): <https://www.nber.org/system/files/working_papers/w18706/w18706.pdf>

**[A97]** Gold price history (matches the World Bank's monthly figures): <https://github.com/datasets/gold-prices> ; World Bank commodity prices: <https://www.worldbank.org/en/research/commodity-markets> ; US consumer price index: <https://github.com/datasets/cpi-us>

**[A98]** Cerulli Associates on US ETF closures, reported by 401k Specialist (extract): <https://401kspecialistmag.com/etf-launches-outpace-terminations-in-2025/> ; second report (extract): <https://finance.yahoo.com/markets/stocks/articles/cerulli-active-strategies-dominated-etf-195650525.html>

**[A99]** Basel Committee, reference three-year default rates by rating (CRI 20, Table 2): <https://www.bis.org/committees/bcbs/basel-consolidated-guidelines/module/cri/20>

**[A100]** Basel Committee, loss rates of 40%, 45% and 75% (CRE 32.6 and 32.7): <https://www.bis.org/committees/bcbs/basel-framework/standard/cre?allChapters=true>

**[A101]** Prenetics, Form F-1/A, 2022, revenue by segment (extract): <https://www.sec.gov/Archives/edgar/data/1876431/000110465922075217/tm2212435-12_f1a.htm>

**[A102]** Federal Reserve, Evolution of Silicon Valley Bank, April 2023 (extract): <https://www.federalreserve.gov/publications/2023-april-svb-evolution-of-silicon-valley-bank.htm>

**[A103]** SFC, Code on Real Estate Investment Trusts, borrowing limit (extract): <https://www.sfc.hk/-/media/EN/assets/components/codes/files-current/web/codes/code-on-real-estate-investment-trusts/REIT-CodeEng-Clean1-Nov-2026.pdf>

**[A104]** Trade and Industry Department, What are SMEs: <https://www.success.tid.gov.hk/english/aboutus/what_are_sme.html>

**[A105]** SME loans without collateral: HSBC: <https://www.business.hsbc.com.hk/en-gb/products/business-instalment-loan> ; Hang Seng: <https://www.hangseng.com/en-hk/business/scale-your-business/lending-business-loan/> ; BOCHK: <https://www.bochk.com/en/loan/loan/unsecured.html>

**[A106]** BOCHK, machinery and equipment loan: <https://www.bochk.com/en/smeinone/loan/machinery.html>

**[A107]** SME Financing Guarantee Scheme terms, as shown by HSBC: <https://www.business.hsbc.com.hk/en-gb/products/sme-financing-guarantee-scheme> ; closing date and listed company rule: <https://www.business.hsbc.com.hk/en-gb/products/business-instalment-loan> ; Shanghai Commercial Bank: <https://www.shacombank.com.hk/eng/commercial/finance/sfgs/sfgs.jsp>

**[A108]** Federal Reserve, Examination Manual for US Branches and Agencies of Foreign Banking Organizations, lending sections: <https://www.federalreserve.gov/publications/files/usb_p3.pdf>

**[A109]** HKMA, mortgages: <https://www.hkma.gov.hk/eng/smart-consumers/mortgages/> ; letter of 14 September 2012: <https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20120914-1-EN/20120914-1-EN.pdf>

**[A110]** Business property loans: HSBC: <https://www.business.hsbc.com.hk/en-gb/products/business-property-financing> ; Shanghai Commercial Bank: <https://www.shacombank.com.hk/eng/personal/loan/mortgage/non-residential.jsp>

**[A111]** HSBC Innovation Banking UK, venture debt: <https://www.hsbcinnovationbanking.com/en-gb/details/venture-debt>

**[A112]** Three-year loans: Fortune REIT: <https://www.fortunereit.com/wp-content/uploads/2026/06/FR_HK3.8-billion-SSL-2026_EN_Final.pdf> ; GP Industries: <https://gp.industries/wp-content/uploads/2025/09/20250916-e-GPI_sustainability-linked-loan.pdf>

**[A113]** Hong Kong Association of Banks, Commercial Credit Reference Agency leaflet, 2017: <https://www.hkab.org.hk/files/page/smart-consumer/1/CCRA_III_Leaflet(2017)Eng-1675915730.pdf>

**[A114]** Hang Seng Bank, SME Business Loan application form, July 2025: <https://www.hangseng.com/content/dam/hase/en_hk/business/lending/PDF/buzloan_appform.pdf>

**[A115]** HKTDC and HSBC, outline of a bilateral loan agreement: <https://beltandroad.hktdc.com/sites/default/files/common/Business%20Guides/BeltandRoadBilateralLoanAgtFinal.pdf> ; Clifford Chance Hong Kong, Loan Mechanics, September 2024: <https://financialmarketstoolkit.cliffordchance.com/content/micro-facm/en/Training-and-Presentations/apac-fundamentals-of-financial-markets/fundamentals-of-financial-markets--HG-/Loan-Mechanics--Structure-of-a-Loan-Transaction/_jcr_content/parsys/download/file.res/Fundamentals%20of%20Financial%20Markets%20-%20Loan%20Mechanics%20-%20HK%20Sep%202024.pdf>

**[A116]** HKMA, CR-S-2, Syndicated Lending: <https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20010629-7-EN/CR-S-2.pdf>

**[A117]** HKMA, IC-7, sharing commercial credit data: <https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20221116-2-EN/20221116-2-EN.pdf>

**[A118]** Companies Registry, annual return questions: <https://www.cr.gov.hk/en/faq/local-company/annual-return.htm>

**[A119]** HKMA, proposed amendments to the Banking (Capital) Rules, **consultation text**, May 2023: <https://brdr.hkma.gov.hk/chi/doc-ldg/docId/getPdf/20230531-3-TC/20230531-3-TC.pdf>

**[A120]** HKICPA, questions and answers on Hong Kong Interpretation 5, term loans with a repayment on demand clause (read): <https://www.hkicpa.org.hk/en/Tools/FAQ/Standards/HKFRS/2024-Hong-Kong-Interpretation-5>

**[A121]** S&P Global Ratings, CreditWatch means at least a one-in-two chance of a rating change within 90 days (extract): <https://spglobal.com/ratings/en/research/articles/210202-credit-trends-downgrade-risk-among-nonfinancial-corporates-remains-elevated-in-2021-11813217>

**[A122]** Banking (Capital) (Amendment) Rules 2023, L.N. 167 of 2023, definition of "small business", pages B4565 and B4567 (read): <https://www.legco.gov.hk/yr2023/english/subleg/negative/2023ln167-e.pdf>

**[A123]** HKSAR Government, commencement of Parts 3 and 5 on 1 January 2025 (extract): <https://www.info.gov.hk/gia/general/202410/10/P2024101000354.htm>

**[A124]** Tencent, 2023 annual report, note 45(a), changes in working capital (read): <https://static.www.tencent.com/uploads/2024/04/08/e95c902973fc282be3b3e285c6245281.pdf>

**[A125]** ICBC, third quarter report 2026, in Chinese (pages 17 and 18 read: CET1 ratio, buffers, and CET1 left after the minimum): <https://v.icbc.com.cn/userfiles/resources/icbcltd/download/2026/Announce20261030_5.pdf>

**[A126]** Bloomberg Law on a Moody's report about distressed exchanges (summary read, the full article needs a subscription). About half don't prevent another restructuring or bankruptcy, and the historical average time to the next default was 3.5 years: <https://news.bloomberglaw.com/bankruptcy-law/distress-exchange-leads-to-re-default-half-the-time-moodys>

**[A127]** International Standard on Auditing (UK) 320, Materiality, application guidance: 5% of profit before tax for a profit-oriented company, and 1% of total revenue for others, as examples (read as a search extract): <https://www.frc.org.uk/getattachment/163782e0-f168-4992-9cd3-c22dee7ce22f/ISA-(UK)-320_Revised-June-2016_Updated-May-2022.pdf>

**[A128]** Ended loan waivers, annual reports (Form 10-K) of Penn National Gaming, Howmet Aerospace, Stoneridge, EPR Properties, Cheesecake Factory and Audacy, filed 2022 and 2023, found with the SEC's own search: <https://efts.sec.gov/LATEST/search-index?q=%22covenant%20relief%20period%22&forms=10-K> . Las Vegas Sands, Form 10-K for 2023 and Form 10-Q for the first quarter of 2024

---

# C. Pre-check record and sign-off sheet

**What was done on 29 December 2026.** An AI assistant checked each warning level against outside benchmarks and each Listing Rule against law firm and professional sources. **This isn't a review by a qualified person.** The sign-off columns are blank on purpose.

## C1. Warning levels changed by the pre-check

| ID | Before | Now | Why |
|---|---|---|---|
| **L10** | High above 80% | High above **70%** | Hong Kong's mortgage cap is 70% [A40] |
| **S2** | Healthy up to 1.5x | Healthy up to **2.0x** | Matches the published scale [A46] |
| **F5** | High below HK$100m | High below **HK$400m** | Over 85% of US ETFs that closed since 2021 were below US$50m [A98] |
| **E1** | Healthy from 0.8x | Healthy from **1.0x** | A ratio that stays below 1 is the usual warning sign [A44] |
| **B5** | Price only | **Spread** first | S&P defines distress by spread [A49] |
| **L13** | Not included | **Added** | S&P uses EBITDA interest cover [A43] |
| **L14, L15** | Not included | **Added** | Currency mismatch and hidden debt were not covered [A60] [A69] |
| **K1 to K7, N1 to N3** | Listed without levels | **Levels added** | Banks and insurers had none |
| **M1 to M4** | Not included | **Added** | Subscription ratios don't fit marketplaces [A71] |
| **L3, L4, L13, long contracts** | L3 4.5x and 6.5x, L4 6.0x and 8.0x | **4.0x and 7.0x** for both, L13 2.75x and 1.75x | S&P's draft table replaces our own guess [A60] |
| **L8** | Perpetual securities counted as equity | Counted as **debt** | They hid leverage at New World Development (A13.7) |
| **L16, L17** | Not included | **Added** | L1 and L5 couldn't separate a strained company from a strong one (A13.7) [A79] |
| **K7, S6, A5** | Not included | **Added** | Bank losses, start-up commitments and loss-making funds were missed (A13.8) |
| **N2** | High after three years above 100% | **Warning** if it improved each year | It punished a company that was recovering (A13.8) |
| **B2** | No level for unrated bonds | **Warning** | New World's bonds are unrated (A13.8) |

**Rules changed in the same check**

| Rule | Before | Now |
|---|---|---|
| **Counting problems** | Every ratio counted | One finding per family |
| **Asterisk levels** | Two Warnings could become a High | Can never help create a High |
| **Lender core test** | L1 alone below 1.00x stopped the loan. Then L1 **and** L5 did | L16 **and** L17 below 1.00x stop it. One of them adds conditions |
| **Low L1** | Always High below 1.00x | A Warning if L16 is 1.00x or more and L17 is 1.2x or more |
| **Property developers** | Lead with L5, L8, L9 | Lead with L16, L17, L8 |
| **Undrawn bank lines** | No rule if the report is silent | Show both results and ask for proof |
| **High findings** | Two or more families needed to add conditions | Any High adds conditions |
| **News** | No rule | News check (A2.5) |
| **Start-up burn and founder deals** | Not defined, not covered | Burn includes capital spending. Founder deals are High |
| **Equity DCF** | No default inputs | Default recipe (A4.7) |
| **DCF recipe** | Silent on net cash, leases, interest and trading costs | All four are stated (A4.7) |
| **"Unusual" cash flow** | Not defined | A rise or fall of more than 50% in one year (A4.7) |
| **Second valuation method** | Required in A4.7, but missing from the decision table | Row added in A2.4 |
| **High news, not confirmed** | Hold in A2.5, but missing from A2.4 | Added to A2.4 |
| **Core test can't be calculated** | No rule for later instruments | Hold (A2.6) |
| **Deferred coupons** | Treated as Critical in one test, with no written rule | High if the terms allow it, Critical if not (A7.5) |
| **Later instruments** | No decision table | Section A2.6 |
| **K7, falling deposits** | No level for a fall of more than 10% in a quarter | High |
| **Gold above target weight** | More than 10 points above meant "avoid" | "Progress only with conditions": buy less. The limit has no benchmark, so it shouldn't stop a purchase |
| **Gold price level** | No check on whether the price is high | **G3** added. High at 2.0x means Hold at best |
| **Equity core test** | One hopeful method was enough to pass | Weighted return must beat the required return |
| **Critical questions** | Not defined | Listed for each goal |
| **Trend, maintenance capex** | No rule | Trend flag, and a depreciation estimate |

**Version 2: changes after round 1 (approved by Hans on 29 December 2026)**

| Fix | What changed | Where |
|---|---|---|
| **1** | High in two or more families gives the bad decision. Not for cash or gold | A2.2, A2.4, A2.6 |
| **2** | K8 added: hidden bond losses. Uninsured deposits must be shown | A4.9 |
| **3** | K4 above 4% is High. K5 is capped at Warning and uses reported figures | A4.9 |
| **4** | G1 above 6%, F4 above 0.5 points and A2 above 25% are High | A8, A9, A10 |
| **5** | Clients' money left out of S1. M4 for retailers. S7 added: one-off revenue | A5 |
| **6** | Basel default and loss rates for B1. No B1 for government bonds. Lowest rating counts. Holding period is asked | A2.6, A7 |
| **7** | Leveraged and inverse products are Sell beyond one day. F6 added for active funds. F3 leaves out government bonds and cash funds | A2.6, A8 |
| **8** | Full protection is asked. Above the limit means conditions. C3 added: poor rate. Money market funds are tested as funds | A2.6, A6 |
| **9** | TVPI below 1.0x after year 6 fails the core test. Closed funds, listed funds and bitcoin have their own rules | A2.6, A10 |
| **10** | Five rules for lender figures, and the strong borrower exception | A2.2, A3.2, A3.5 |
| **11** | Cash flow before working capital. One source for beta and rates. Peer multiples are one method. Short sellers' claims are Medium. Collapsed peers are left out. Bear case below 0% fails | A2.4, A2.5, A4.4 to A4.7 |
| **12** | Fair price-to-book for banks and insurers. Unpublished N1 or N2 is an open question | A4.9 |

**Details chosen while writing, which Hans has not seen in this exact form:** the strong borrower exception, a peer's profit falling by more than half as "collapsed", *g* of 3% and three-year average ROE in fair price-to-book, zero EBITDA after a shutdown if no figure exists, and "Don't invest for now" for closed funds.

**Version 3: changes after round 2 (approved by Hans on 29 December 2026)**

| Fix | What changed | Where |
|---|---|---|
| **1** | "Two High families" no longer means No lend for ordinary borrowers | A2.2, A2.4 |
| **2** | An auditor's going concern uncertainty is High | A2.5, A3.6 |
| **3** | EBITDA leaves out interest income | A3.2 |
| **4** | A failed core test comes before open questions and unconfirmed news | A2.4, A2.6 |
| **5** | The DCF discount rate and required return are never below 8% | A4.7 |
| **6** | After a big sales change, the value at 0% growth is also shown | A4.7 |
| **7** | A confirmed boycott in a main market is High | A2.5 |
| **8** | For lenders, K6 is High only if ROE is negative | A4.9 |
| **9** | K9 added: uninsured deposits | A2.2, A4.9 |
| **10** | At a public offer, the listed equity test also runs | A5.4 |
| **11** | Customers' prepaid money is taken off cash in S1 | A5.2 |
| **12** | S8 added: shrinking business. M4 below zero fails the core test. Regulator action against the main business means "Don't invest for now" at best | A2.2, A2.4, A5.2 |
| **13** | Government-backed issuers are judged on B1. Money already raised counts as cash | A2.6, A3.2 |
| **14** | A spread above 10 points is Sell | A2.6 |
| **15** | REITs have their own borrowing test | A10.2 |
| **16** | F1 can be High | A2.2, A8.2 |

**Details chosen while writing version 3, which Hans has not seen in this exact form:** a failed core test also comes before unconfirmed news, the 8% floor also applies to the required return, the Warning column of S8 and of K9 is capped, money raised later is also added to debt, and a distressed debt specialist gets Hold at best.

**Version 4: loan periods (approved by Hans on 29 December 2026)**

| Addition | What it does | Where |
|---|---|---|
| **Borrower types** | Defines SME, start-up, new business and large company | A3.10 |
| **Longest periods** | One table by borrower and purpose | A3.10 |
| **T1 to T4** | Check the period, asset life, cash in every year and the final payment | A2.4, A3.10 |

**Details chosen while writing version 4, which Hans has not seen in this exact form:** the definition of a start-up, cash already held counting in T3 but leading to conditions, repayments to other lenders left out when an A2.2 exception applies, No lend for a loan type that isn't offered, and skipping T1 to T4 when there is no loan amount or purpose.

**Why T3 counts cash already held.** Without it, every borrower with L16 below 1.00x would fail T3. That would cancel version 3's fix 1, and no loss-making start-up could ever borrow.

**Version 5: SME and corporate applications, and two rule gaps (approved by Hans on 29 December 2026)**

| Addition | What it does | Where |
|---|---|---|
| **Application type** | SME or corporate, picked at the start | A3.1, A3.11 |
| **Group sales line** | An unlisted company whose group sells more than HK$500 million a year is corporate | A3.10 |
| **Two document lists** | Each application has its own | A3.11 |
| **Guarantee, consent and negative pledge** | Can add conditions. Never fix a failed test | A2.4, A3.11 |
| **SME without accounts** | Bank statements are used, with conditions at best | A2.4, A3.11 |
| **Rules and governance family** | High findings from rules count as one family | A2.2 |
| **N3 for lenders** | High only if ROE is negative, the same as K6 | A4.9 |

**Details chosen while writing version 5, which Hans has not seen in this exact form:** the bank statement formula, consent to the credit check as a condition, the waiver for a negative pledge, normal signing papers not counting as conditions, "No lend for now" with neither accounts nor statements, one fact counting only once, and Medium rule findings not counting as Warnings.

**Version 6: five fixes from round 3 (approved by Dixon and confirmed by Hans on 30 December 2026)**

| Fix | What changed | Where |
|---|---|---|
| **63** | K7: a loss in the latest quarter is a Warning. With a dividend cut of half or more, it is High. One-off gains are left out of K6 and K7 | A2.2, A4.9 |
| **64** | A review for downgrade at the lowest investment grade is a High news event | A2.5 |
| **65** | L18 added: operating cash before interest, in the Working capital family | A2.2, A3.3 |
| **66** | Loans the bank can call back at any time are counted on their agreed schedule | A3.3 |
| **67** | A fund that never closes gives its net yearly return since launch, not DPI and TVPI | A2.6, A10.2 |

**Details chosen while writing version 6, which nobody has approved in this exact form:** L18 sits in the Working capital family, L5 also uses the agreed schedule, the full loan counts after a missed payment or if there is no schedule, only one year of cash flow can't make L18 High, one-off losses stay in K6 and K7, and a bank that reports every six months is tested on its latest half-year.

**Version 7: ten fixes from the version 6 rerun and round 4 (approved by Dixon and Hans, as Dixon told us on 30 December 2026)**

| Fix | What changed | Where |
|---|---|---|
| **68** | The stress test makes a loss bigger, not smaller | A3.5 |
| **69** | Money owed to owners with no repayment date is tested both ways. A signed agreement can be the condition | A2.4, A3.3 |
| **70** | N3 leaves out one-off gains, like K6 | A4.9 |
| **71** | A fund that never closes fails the core test if its return since launch is negative after three years or more | A2.6, A10.2 |
| **72** | T3 counts only interest on trade and gold loans, within limits, and lets strong borrowers refinance with conditions | A2.4, A3.10 |
| **73** | K9's Warning counts towards three Warnings | A2.2 |
| **74** | L19 added: sales to related companies | A2.2, A3.3 |
| **75** | The owner's guarantee is asked from any unlisted company run by its owner | A3.11 |
| **76** | Fair price-to-book uses a cost of equity of at least 8% | A4.7, A4.9 |
| **77** | S9 added: a fall in the latest quarter's sales is a Warning | A2.2, A5.2 |

**Version 7: 17 choices from the draft review (approved by Dixon and Hans, as Dixon told us on 30 December 2026)**

| # | What changed | Where |
|---|---|---|
| **78** | A ratio with an asterisk in its High column never counts towards three Warnings | A2.2 |
| **79** | Three Warnings make one High that counts as its own family | A2.2 |
| **80** | The owner also agrees not to be repaid before our loan is | A3.3 |
| **81** | How stock and invoices behind trade loans are valued, and which T3 rule comes first | A3.10 |
| **82** | Which loan lengths T3 tests. A changed length is a condition | A2.4, A3.10 |
| **83** | Lease payments count in L1 and T3 | A3.10 |
| **84** | "Run by its owner": more than 50% and a director | A3.11 |
| **85** | Which companies are related in L19 | A3.3 |
| **86** | For lending, figures without one-offs decide | A2.1 |
| **87** | The sector level decides if a document supports it | A3.4 |
| **88, 89** | Fair price-to-book: yearly return, bear case, and no one-off gains | A4.9 |
| **90** | A core test that can't be calculated means hold for information | A2.4, A4.9 |
| **91** | Smaller banks are tested on their own liquidity minimums | A2.4, A4.9 |
| **92** | An issuer's High ratios count as one High for its bond | A7.5 |
| **93** | A larger rating cut that stays investment grade is Medium | A2.5 |
| **94** | L3, L4 and L8 are High when there is debt and nothing to divide by | A3.3 |

**An AI review of the draft found 39 places where the text was unclear or didn't say what was approved.** They were corrected before the freeze. The corrections write down what the tests already did, and add no new level.

**Details chosen while writing version 7, which nobody has approved in this exact form:** the numbers L19 and S9 and their families, no Warning level for L19, an owner's loan that doesn't change the core test is only listed as a risk, and ROE in K6, N3 and fair price-to-book leaves out payments to holders of other equity instruments. Those instruments are also left out of equity and of book value per share.

**Version 8: 24 changes and 16 wording corrections (approved by Hans on 30 December 2026, who said that Dixon approves too)**

On the same day Hans confirmed the version 6 fixes, the version 7 changes and the small details listed with both.

| # | What changed | Where |
|---|---|---|
| **56** | Beta at a public offer: Damodaran's industry average, adjusted for the company's debt | A4.5 |
| **59** | A new company in an established group: test the parent if it signs a full guarantee | A3.10 |
| **95** | One bank loss counts once for lenders | A4.9 |
| **96** | What a trade loan is, and what to do if the type isn't known | A3.10 |
| **97** | When the question on total debt is answered | A2.3 |
| **98** | A new holding company takes the age of its business | A3.10 |
| **99** | Closed fines, merger reviews and routine inspections are Medium. **Added:** the cost of a fine still counts in the ratios | A2.4, A2.5 |
| **100** | A routine renewal isn't a rescue. A waiver counts for 12 months after it ends | A2.5 |
| **101** | Preferred shares that convert at a public offer count as ordinary shares | A4.3 |
| **102** | Unlisted REITs can be funds that never close | A10.2 |
| **103** | Leases alone don't make L3 and L4 High. **Added:** list large leases as a risk | A3.3 |
| **104** | "Debt due" has one meaning, and rent is counted once | A3.3 |
| **105** | Cash tax is tax paid. The full charge is tested too | A3.2 |
| **106** | Owner-side sales in L19, and T3 without income that may not last | A3.3, A3.10 |
| **107** | Buyers' deposits in a developer's cash | A3.2 |
| **108** | Money drawn from bank lines costs interest | A3.10 |
| **109** | Impairments of fixed assets, land use rights and goodwill come out of EBITDA | A2.1 |
| **110** | Beta for unlisted banks and companies listed elsewhere. **Added:** a beta of 1.0 in K6 is for information only | A4.5, A4.9 |
| **111** | T3 tests only lengths that T1 and T2 both allow | A3.10 |
| **112** | 12-month target price for listed shares | A2.7, A4.7 |
| **113** | Banks: use the latest report | A4.9 |
| **114, 115** | Banks: show a requirement that will rise, and shares sold after the last report | A4.9 |
| **116** | "Covers the borrower only" when there is no loan request | A2.7 |
| **117** | New standard for passing a round, and at most three more rounds | C5 |
| **118** | Two AI reviews, labelled as such, and a disclosure note on every report | A2.7, C2 |

**Wording corrections:** the 16 listed in the test log after round 5, with the 5% minimum for mainland banks now shown at a source [A125].

**The two AI reviews found 11 unclear spots in the draft,** which were corrected before the freeze: the legal minimum for mainland banks in K1, listed REITs in A10.2, K5 and K6 against the last 12 months, the middle case of the target, two peer multiples, currency, the order of the parent rule and T1, N3 without a beta, checks that don't apply, the wording of the result, and fines already provided for.

**Details chosen while writing version 8, not in the approved list:** quartiles for the peer cases of the target price, an ROE 3 points higher for the bull case of fair price-to-book, dividends of the last 12 months, no target price at a public offer or during a suspension, K5 and K6 on the last full year, which Damodaran table to use, and the crucial checks for insurers, cash, bonds, funds, gold and alternatives (C5).

**Version 9: 3 changes (approved by Hans on 30 December 2026, who said that Dixon approves too)**

| # | Change | Where |
|---|---|---|
| **119** | A year when the authorities closed the business: show the average with and without it. Different decisions mean Hold | A4.7 |
| **120** | A method counts as above the price only after trading costs | A4.7 |
| **123** | Risk-free rate for currencies other than HKD, USD and RMB | A4.5 |

**Tested before writing.** 119 reaches 10 of 38 travel, leisure and casino companies in a rough screen, from six kinds of business. It changes the decision only for Galaxy, from Sell to Hold, and makes no other decision worse. **Details chosen while writing, not in the approved wording:** an audited report also counts as proof of the closure, only one closed year can be left out, and a negative average counts as Hold.

**Version 10: 7 changes (31 December 2026). Dixon gave a general go-ahead before seeing the wording. Hans approved them on 31 December 2026, before round 10**

| # | Change | Where | Can it loosen a decision? |
|---|---|---|---|
| **124** | Groups that earn through associates and joint ventures: a failed core test or T3 is run again with the cash dividends they received | A2.4, A2.6, A3.2 | Yes. Loans: from No lend to Lend with conditions, never to Lend. Bonds: from Sell to Hold, never to Buy |
| **125** | Life insurers as shares: before a Sell, fair price-to-book is run again on the operating return the insurer publishes | A4.9 | Yes, from Sell to Hold, never to Buy |
| **126** | L9 leaves out customers' advances, as the source of its 70% line does | A3.3 | Yes. It can take a High away |
| **127** | F3 adds together all shares and bonds of one company | A8.2 | No |
| **128** | F6 needs an index named by the fund. Without one, Hold at best | A8.2 | No |
| **129** | Former managers under investigation: High if they left 12 months or less before it was announced, or if the company itself is affected. Otherwise Medium | A2.5 | It settles an open question. Either way is possible |
| **130** | A finished distressed exchange is Critical for 12 months, then High until three years | A7.5 | Yes, after 12 months |

**Tested before writing** (lists in [test_records/version_10/screens.md](test_records/version_10/screens.md)):
- **124** on 253 company-years of 64 groups, a rough screen with Yahoo Finance figures. The core test failed in 57 of them. Adding the dividends changes 14, at eight groups: CK Infrastructure, Beijing Enterprises, Shenzhen International, Henderson Land, Keppel, Exor, Brilliance China and China Resources Building Materials. We know of no default at any of them. Every troubled developer in the list still fails: Road King, Sino-Ocean, Country Garden, Shimao and CIFI. The screen didn't leave out special dividends.
- **125** on 19 insurers at 30 April 2025. Four gave a return below 0%. Three (AIA, MetLife, Legal & General) move to Hold. Great Eastern stays, because no published operating figure was found. **Weak point:** no troubled life insurer in the list had a result below 0%, so the fix isn't proven on one.
- **126** on 63 companies. The level changes in at least one year for eight, mostly software and education companies that are paid in advance. **Weak point:** it also moves Vanke from High to Warning in 2022 and 2023, before its trouble became clear. The other checks have to catch such a case.
**Two AI reviews of the draft found 17 points.** All were corrected before the freeze, for example: money paid into joint ventures, dividends that have been stopped, a founder who left but still controls the company, and Critical events that must still give Sell for a life insurer.

- **127 to 130** follow from cases in the test log. 129 and 130 use a 12-month line of our own, the same as for waivers. The three years in 130 is our own too, set just below the 3.5 years in [A126].

**Version 11: 6 changes (31 December 2026). Dixon gave a general go-ahead before seeing the wording. Hans approved them on 31 December 2026, before round 10**

| # | Change | Where | Companies that showed the problem | Can it loosen a decision? |
|---|---|---|---|---|
| **131** | One loss counts once, within limits | A2.2 | Klaviyo, Reddit, Phoenix | Yes, from the bad decision to Hold or "with conditions" |
| **132** | A small fine is Medium | A2.5 | WH Group, China Shenhua, China Minsheng Bank | Yes, from Hold to Buy |
| **133** | The operating profit for life insurers must be after tax, borrowing costs and minority interests | A4.9 | Swiss Life | No |
| **134** | A value must beat the price by more than 5% to support a Buy | A4.7 | AXA, BYD Electronic, Bank of Communications | No |
| **135** | An owner's undrawn loan isn't a bank line | A2.1 | Chinese Estates | No |
| **136** | Peers alone can't fail the core test. This writes down what the tests already did | A4.7 | Geely, Phoenix | Only where a reader did it differently |

**Tested before writing** (lists in [test_records/version_11/screens.md](test_records/version_11/screens.md)). Weak points: 131 also loosens Casper, Lyft and Uber if they had no loans, and their shares later fell a lot. 132 rests on a size limit meant for auditors, not for lenders, and among the logged cases it changes only WH Group's decision. 133 to 135 rest on one to three companies each, but they only make decisions more careful.

**An AI review of the draft found ten problems.** All were dealt with before the freeze. Two parts were withdrawn: a size test for investigations, because it rested on China Mobile alone, and a softer second look for life insurers, because it rested on Swiss Life alone and used profit before borrowing costs.

**Not changed, because only one company shows the problem:** Swiss Life (the 8% floor in a currency with very low interest rates), Direct Line (a loss and a sudden CEO exit give No lend for an insurer), DFI (shop leases in L8 and L9), and the iQIYI investigation at Baidu.

**Version 12: 4 changes (31 December 2026). Dixon gave a general go-ahead before seeing the wording. Hans approved them on 31 December 2026, before round 10**

| # | Change | Where | Companies that showed the problem | Can it loosen a decision? |
|---|---|---|---|---|
| **137** | A second look for companies that are still building | A4.7 | Hang Lung, WuXi Biologics. The rough screen changes 9 companies | Yes, from Sell to Hold, never to Buy |
| **138** | F4 compares an index fund with the cheapest fund on the same index, and says which funds count | A8.2 | ChinaAMC CSI 300, CSOP Hang Seng TECH | Only with fewer than three similar funds. For index funds it is stricter |
| **139** | A waiver that has ended is Medium if the old limit is met again | A2.5 | Las Vegas Sands, Howmet [A128] | Yes, from Sell or Hold upwards |
| **140** | The renewal note covers listed REITs. This says how to read the older rule | A2.5 | Regal REIT | No |

**Tested before writing** (lists in [test_records/version_12/screens.md](test_records/version_12/screens.md)). Weak points: 137 would **not** have changed the round 9 case of WuXi Biologics, or the round 8 case of Hang Lung, which has two other High findings and builds investment property. The later share prices don't prove it right either, so it rests on logic. 139 was compared with the old limits for two companies only. 140 rests on one REIT, and it doesn't test a REIT that hasn't asked for a renewal yet. Many Hong Kong REITs trade far below net assets, so it may give Don't invest often.

**An AI review of the draft found eight problems.** All were corrected before the freeze. The main one: 137 gave a shrinking company more growth than the main result. After the correction it changes 9 companies in the screen, not 13.

**Not changed, because only one company shows the problem:** CK Asset (stakes left out of the DCF, and E1 and E9 for property groups), and Studio City (T3 ignores planned building). They stay known limits.

**Version 13: 7 changes (1 January 2027). Approved by Hans on 1 January 2027, from a summary, and by Dixon, as Hans told us the same day**

| # | Change | Where | Companies that showed the problem | Can it loosen a decision? |
|---|---|---|---|---|
| **141** | The trend flag compares the same kinds of debt in each year | A2.2 | Tencent | No. The trend flag never counts towards a decision |
| **142** | First-quarter and nine-month results are used only if complete. If not, they are shown beside the ratios | A2.1 | Tencent, Hinge Health, New Oriental | No change found in the test log, but New Oriental wasn't recalculated. It can move a ratio if someone used partial quarterly figures before |
| **143** | How to use a share price entered by the user | A1.2 | Tencent | No, for the same price |
| **144** | Crucial documents that pause the run | A1.4 | Tencent | No. Pausing never changes a result |
| **145** | Ask an SME for two earlier years of accounts, if they exist | A3.11 | None. Found while comparing with the planned report | No |
| **146** | GDS example: L5 is 3.92x, L17 is 2.13x, and 1.94x in the Downside case | A13.1, A13.7 | GDS | No. Every level stays the same |
| **147** | A table of what the return means after 1, 2 and 3 years | A4.7 | None. Asked for by Hans | No. Display only |

## C2. Finance reviewer sign-off

Decide each group: approve, change or remove. **The [review pack](finance_review_pack.md) has a recommendation, the evidence and the weak points for each group.** **Hans and Dixon approve the rules as the project team.** That isn't a signature by a qualified finance professional.

**Two reviews were done by an AI assistant,** at the team's request: review 1 as a lender, and review 2 as an investor who tried to prove review 1 wrong. The same AI wrote version 8, so the reviews aren't independent of it. It isn't a qualified person, so its decisions are recommendations and don't fill a signature line below. Review 1 was first done on version 6 and checked again on version 8. Neither review covers versions 9 to 12.

| Group | IDs | Pre-check result | AI review 1, lender view | AI review 2, investor view |
|---|---|---|---|---|
| Benchmark found | L1 to L5, L8 to L10, L13 to L15, L17 | Ready to review | Approve. L10, L14 and L15 have no real test | Approve. Reviewed when L9 still counted prepayments as debt. Version 10 takes them out |
| Benchmark found | E1, E6, S1 to S3 | Ready to review | Approve. S3 has no test with real customer data | Approve |
| Benchmark found | C2, B1 (PD and LGD), B2, B3 (as L5), B5, F3, F5, A1, A3 | Ready to review | Approve. B1 can't be used for unrated bonds | Approve. B1 uses long-run default rates, not today's |
| Benchmark found | K1 to K3, K5, N1, N2 | Ready to review. Warning ranges are ours | Approve. The Warning ranges are ours | Approve. N1 compares only within one country's regime |
| Follows from the arithmetic | L16, E4, E5, E9, B1, K6, K7 (loss for the year), N3, M4, A5 | Ready to review | Approve | Approve. K6 matters more for shares than for loans |
| **No benchmark** | L18, L19, and K7 (quarterly loss with a dividend cut) | High by exception (A2.2). Approved by the team for testing | Approve for testing. L19 rests on one company | Approve for testing only. Few companies have triggered them |
| **No benchmark** | K7 (deposit levels) | Above 10% is High by exception. Approved by the team for testing | Approve. Deposits can leave after the last report | Approve |
| **No benchmark** | L6, L7, L11, L12, trend flag | Capped at Warning. Approved by the team for testing | Approve the cap. L12 has no recorded test | Approve the cap. L12 can jump from a tiny base |
| **No benchmark** | K4, K8, K9, S7, S8, F1, F4, F6, G1, G3, A2 | High by exception (A2.2). K9's Warning also counts towards the three families. Approved by the team for testing | Approve. S7 and S8 rest on one company each | Approve for testing. G3 has never been above Healthy in a test |
| **No benchmark** | E2, E3, E7, E8, S4 to S6, S9 | Capped at Warning. Approved by the team for testing | Approve the cap. E8 has never been found | Approve the cap |
| **No benchmark** | C1, C3, B4, F2, G2, A4, and the 40% line in A3 for REITs | Capped at Warning. Approved by the team for testing | Approve the cap | Approve the cap |
| Our own rules | Our own rules in A2.1, sections A2.2 to A2.6, A3.2, the notes in A3.3, A3.4, A3.5, A3.10, A3.11, A4.4 peer rules, A4.7 recipe, A4.9 fair price-to-book and smaller banks, A5.4, A7.5 (how an issuer's High ratios count), and A10.2 for funds that never close | No outside source. Approved by the team for testing | Approve for testing. T3 is still the least proven rule. A2.1, smaller banks and A7.5 were added to this row after the AI review | Approve for testing. **Weakest parts:** T3 for lending, and the DCF recipe and target price for shares. The recipe has often been too cautious, and fair price-to-book gives high values for mainland banks |

**Not signed. Needed before real use.**

Name, qualification and date, qualified reviewer 1: ______________________

Name, qualification and date, qualified reviewer 2: ______________________

## C3. Rulebook sign-off

Open each rule in the official HKEX rulebook by hand and compare it with section A11. "Sources" counts the professional sources read, not official ones.

| Rule | Sources that agree | Check first? | Checked by and date |
|---|---|---|---|
| 13.49 results deadlines | 3 [A15] [A17] [A54] | | |
| 13.46, 13.48 report deadlines | 2 [A15] [A17] | | |
| 13.50 late results | 2 [A29] [A54] | | |
| 13.50A audit opinion | 3 [A54] | **Yes**, may change. Corrected in this check | |
| 13.51(4) auditor change | 2 [A15] [A55] | | |
| 13.09, inside information | 2 [A15] [A17] | | |
| 13.13, 13.14 advances | 2 [A15] [A56] | | |
| 13.16 help to affiliated companies | 2 [A15] [A69] | | |
| 13.17 share pledge | 3 [A16] [A57] | | |
| 13.18 loan conditions on the controlling holder | 2 [A15] [A16] | | |
| 13.19 loan breach | 2 [A15] [A56] | | |
| 13.24 enough operations | 1 [A29] | **Yes** | |
| 13.24A quarterly updates | 1 company announcement [A34] | **Yes** | |
| 13.25 winding-up | 2 [A15] [A56] | | |
| 6.01A delisting after 18 months | 2 [A29] [A58] | | |
| Public float after listing | 5 or more [A31] [A52] [A53] [A72] | | |
| Public and free float at listing | 3 or more [A30] [A31] | | |
| Chapter 14 classes | 2 [A17] [A20] | Recheck after reform | |
| Chapter 14A exemptions | 3 [A17] [A21] [A74] | Recheck after reform | |
| 13.36, 7.19A, 7.27B new shares | 2 [A33] | | |
| 10.07 controlling holder lock-up | 3 [A58]. Corrected in this check | | |
| IPO Mechanisms A and B | 4 [A30] [A51] | | |
| Appendix C3 directors' dealings | 2 [A17] [A59] | | |

## C4. Accuracy check, 29 December 2026

The GDS, Evergrande, bond and AIA test values were recalculated, and every formula was reread. The highest-risk rules were compared with their sources again.

**Not rechecked this time:** HKMA CR-G-2 and loan classification, connected lending limits, expected credit loss, trading costs, takeover and ownership rules, SFC AI circulars, and most of the rules for funds, gold and alternatives. They rest on the earlier reading listed in section A15.

**Rechecked at the source on 30 December 2026.** All of these still hold:

| Topic | Source read |
|---|---|
| CR-G-2, paragraphs 2.3.1, 2.6.1, 2.7.1 and 2.7.4 | [A2] |
| Loan classes: over 3 and over 6 months late | [A7] |
| Connected lending: 15%, 5% and HK$10 million | [A5] |
| One counterparty: 25% of Tier 1 capital | [A4] |
| Base Rate 4.5% and how it is set | [A27] |
| Deposit protection HK$800,000 | [A9] |
| Bank liquidity minimums | [A73] |
| CR-G-2 consultation closes on 11 January 2027 | [A3] |
| High-risk AI use, and the duty to notify the SFC | [A22] [A23] |

Trading costs were checked again too, but only in search extracts of pages from the Inland Revenue Department, the SFC and the Investor and Financial Education Council.

**Still not rechecked:** expected credit loss, takeover and ownership rules, and most of the rules for funds, gold and alternatives.

**Errors found and corrected**

| Where | What was wrong | Now |
|---|---|---|
| **A4.5** | Value per share left out preferred shares and associates, so it didn't match the EV formula | Both included |
| **A4.7** | A multi-year return was compared with a yearly required return | Turned into a yearly return first |
| **A13.1** | GDS debt left out operating leases, against our own rule | L3 5.90x is now 6.15x. L4 8.55x is now 8.80x |
| **A13.1** | L1 ignored tax | 0.37x is now 0.28x |
| **A13.1** | The RMB 2,364.1 million gain was only presumed | Confirmed in the filing |
| **A3.3, A13.4** | The loan's interest cover looked comparable with ours | Marked as a different definition |
| **A11.4** | The float rule for mainland companies was missing | Added |
| **A4.8** | The A+H float, free float and July 2026 reforms were missing | Added |
| **A11.6** | The conditions for the exemptions were missing | Added |

None of these changed the GDS result at that time. Version 2 made it No lend, and version 3 returned it to "with conditions" (A13.7).

**Then a real test found design faults, not wrong facts.** New World Development and CLP Holdings got the same suggested step, although one was strained and the other is rated A. The lender rules were changed the same day (section C1, results in A13.7). Rounds 1 and 2 have since tested them on other companies.

**A second real test covered the investing side** (A13.8). It led to nine more changes, listed in section C1. Rounds 1 and 2 have since tested them on other companies too.

**Then a read-through compared the written rules with the test results.** It found five gaps where a program would get stuck or give a different answer from the tests. All five are fixed:

1. **A2.4:** a share valued with fewer than two methods is now "watch". Before, the table would have let Tencent progress on the figures used at the time.
2. **A2.4:** a High news event that isn't confirmed now means "hold", as A2.5 already said.
3. **A2.6:** if the core test can't be calculated, the step is "hold".
4. **A4.7:** the DCF recipe now covers net cash, leases, interest and trading costs. Li Ning and Tencent were recalculated. Neither step changed.
5. **A7.5:** a coupon deferral is High if the terms allow it, and Critical if they don't.

**After that, "unusual" cash flow was defined as a change of more than 50% in one year.** It applies to both equity test cases. Both were recalculated on 3-year averages, and neither step changed (A13.8).

The earlier Li Ning test used 2022 cash flow of RMB 2.083 billion, which was before lease payments and left out part of capital spending. Li Ning was then checked against its 2020 to 2022 annual reports, and the step stayed the same.

**How far each part can be trusted**

| Status | What it covers | How the agent should use it |
|---|---|---|
| **Confirmed at an official source** | Base Rate, deposit protection, bank and insurer minimums, the 25% lending limit, Silver Bond terms, GDS figures and loan terms. **Earlier reading only:** the items listed as not rechecked above | Use, with the date |
| **Confirmed by two or more professional sources** | Most Listing Rules in A11 | Use, labelled "professional source" |
| **One source only** | Rules 13.24 and 13.24A | Show as "to confirm" |
| **May change soon** | Rule 13.50A going-concern exception, Chapters 14 and 14A, CR-G-2, S&P's draft levels | Use, and recheck on the dates in A14 |
| **Our own judgement** | Levels marked with an asterisk, and the trend flag | Warning at most, apart from the exceptions in A2.2 |
| **Our own judgement, already in use** | The six exceptions in A2.2, stress cases, families, decision tables, loan periods, SME and corporate rules and the DCF recipe | Use as written. Hans approved the rules up to version 5 for testing. Both have since approved versions 6 to 8 for testing (C1). No qualified person has signed any of them |
| **No real test yet** | Formulas in A13.6, and the SME document lists and bank statement method in A3.11. Its other steps were tested on nine real SMEs | Test before use in a report |

**What this check can't do.** It was done by an AI, mostly from search extracts and professional summaries. It doesn't replace the finance reviewers (C2) or the rulebook check (C3).

## C5. Rule freeze

**Version 8 was reviewed twice by AI on 30 December 2026 and frozen before round 6 (30 cases).** That round did not pass: one rule gave a wrong Sell (Galaxy Entertainment), only 21 of 30 cases were full tests instead of 25, and two checks agreed on 22 of 30 at most instead of 27. Version 9 followed, with three changes, for round 7 (30 cases). **Round 7 did not pass either.** It had 26 full tests, and two separate AI checks agreed on 29 of 30. But a rule caused a wrong No lend (CK Infrastructure) and probably a wrong Sell (AIA), and two cases with a missing crucial figure didn't end in Hold or "for now". Testing was meant to stop there. Version 10 changed that, as explained below. Version 7 was frozen the same day for round 5 (30 cases). Version 6 was frozen the same day for round 4 (29 cases). Version 5 was frozen for round 3 (12 cases). Version 1 was frozen for round 1 (38 cases) and version 2 for round 2 (33 cases). Version 3 was used only to rerun earlier cases, and version 4 only for trial loans. The fixes are listed in C1.

**Version 10 and more rounds (31 December 2026).** Until then, C5 said that testing stops after round 8. After round 7 failed, Dixon asked for testing to go on until at least 27 of 30 cases pass. **So the stopping rule was changed after a failed round,** and readers should know that. More rounds give more chances to pass by luck, so every round is reported, also the failed ones. No failed round is dropped or renamed.

**Frozen:** every formula, warning level, severity rule and decision table in sections A2 to A11, including the default DCF recipe.

**Approved by Hans on 29 December 2026:** S6 at 1.0x and 3.0x, A5 at 1.0x and 1.3x, 3 years for the price to reach its value, the K7 change and the gold change. G3 was approved later that day. Li Ning and Tencent get the same step if the 3 years is changed to 1 or 5.

**During the retest**

1. Choose the companies before looking at any ratio.
2. Don't change a rule because a result looks wrong. Write the problem down and finish the test first.
3. Use only documents and news published before each test date.
4. Record every result, including the ones that look bad.

**Still allowed:** fixing typing errors and wrong source links, and updating official figures such as the Base Rate. List each one below.

**Testing runs in rounds.** Rules stay frozen within a round. Fixes happen only between rounds. Each fix is then tested on new companies, and the earlier cases are run again.

**When a round passes (approved by Hans in version 8, except the part of point 1 marked version 10).** All four must be true. For a round that isn't 30 cases, use the same shares.

1. **Crucial figures:** every full test has all its crucial checks. If one is missing, the case must end in Hold or "for now". **Version 10 adds:** or in the bad decision, if the figures that were found already lead to it under A2.4 or A2.6, because missing information can't rescue a result that already fails.
2. **Coverage:** at least **25 of 30** cases are full tests.
3. **Decisions:** no wrong decision was caused by a rule. "Wrong" means that the evidence available on the test date doesn't support it. A later price or loss alone doesn't make it wrong.
4. **Same answer:** two separate checks reach the same decision in at least **27 of 30** cases.

| Type | Crucial checks |
|---|---|
| **Company loans** | L1, L16, L17, T3, total debt, audit opinion |
| **Bank loans** | K1 to K4, K7, audit opinion |
| **Insurer loans** | N1, N3, audit opinion |
| **Shares** | Two valuation methods, bear case, audit opinion, High findings |
| **Start-ups** | Cash left, key claims, ownership, legal cases |
| **Bonds** | Who must repay, rating, B1 or B5, the payer's core test |
| **Funds** | Authorisation, F1 or F6, F4 |
| **Cash** | Protection limit, term, C1 |
| **Gold** | Target weight, G1, G3 |
| **Alternatives** | Who can buy, the core test, A1 to A3 where they apply |

**How many cases pass (version 10).** A case passes if all three are true: both checks give the same decision, the evidence available on the test date supports that decision, and the rule on crucial figures (point 1) is met. The target is **27 of 30, or 90%**. This count is reported beside the four points and doesn't replace them. A case isn't supported if one check says that the evidence doesn't support it, or if both call it doubtful (fixed during round 8, before the second check was read). Counted by the first three points only, round 7 had 27 of 30: CK Infrastructure, AIA and Schroder didn't pass. Under the older wording of point 1, Co-operative Bank didn't pass either, which gives 26. **This doesn't mean that round 7 met the target.** The count and the new part of point 1 were both written after round 7, so only a later round can meet it. Round 7 still did not pass.

A smaller bank's own liquidity ratios take the place of K2 and K3. A check that a rule says doesn't apply isn't missing, such as B1 for a government bond. **A wording problem that changes no decision is logged, but doesn't fail the round.** Testing stops after two passed rounds, or when the team decides. What is left then becomes a written known limit. Rounds 1 to 5 were judged by the older standard, a round with no rule change, and none passed it.

**When a rule passes (agreed with Hans)**

- It gives a sensible result on several different companies, both healthy and troubled where possible. One company is never enough.
- Most rules must hold for each instrument. A rule that couldn't be tested is listed as untested, not counted as passed.
- A rule is never changed to suit a single company.
- **Every fix must work for all entities it can touch (Hans, 30 December 2026).** Before it is proposed, test it on the earlier cases and on other companies in different sectors, healthy and troubled. List every decision that changes. If only one company supports a fix, record a known limit instead.

| Date | Change made during the freeze | Reason |
|---|---|---|
| 29 December 2026 | [A25]: dead Allen & Overy link removed | The page no longer exists. Cleary Gottlieb supports both levels |
| 29 December 2026 | A13.8, Tracker Fund: largest holding 8.17% is now 7.19%, and the Yahoo source is removed | The fund's own factsheet shows 7.19% at 30 November 2026. The result is still Healthy |
| 29 December 2026 | A11.10: 25% stays for financial help and investment deals | The proposal's exception was missing |
| 29 December 2026 | A2.7 added: one decision for every instrument. A1.1, A4.7, A7, A9 and A13 now use it | Requested by Hans. It names the existing steps and changes no test or level |
| 29 December 2026 | **New rule:** G3 added to A9, with effects in A2.2, A2.6 and A2.7 | Approved by Hans. A9 had no check on the gold price. Made before the instrument tests began, so round 1 tests it |
| 29 December 2026 | [A18], [A35], [A87]: better sources added | The old pages were blocked, or didn't show the figure |
| 29 December 2026 | S4: "Above 24" now has an asterisk, so it counts only as a Warning | The only source is one practitioner article |
| 29 December 2026 | F5: basis is now Cerulli's closure figures [A98] | [A50] supported it weakly. The level is unchanged |
| 29 December 2026 | A4.8: lower free float test for A+H companies added | It was missing |
| 29 December 2026 | A13.8, Tencent: diluted shares 9.693 billion is now 9.610 billion, and 2021 free cash flow is confirmed at RMB 108.1 billion. Value HK$264 is now HK$266 | Taken from Tencent's own documents. The decision is still Hold |
| 29 December 2026 | Full reread after version 4. A4.7: Sell now names High findings in two or more families | It left out a rule that A2.2 and A2.4 already had |
| 29 December 2026 | A2.2: the "benchmark only" line now mentions the four exceptions. C4 now matches it | They contradicted each other |
| 29 December 2026 | A2.3: questions about a loan request are left out when there is none | Read literally, every such case would be "No lend for now". The tests already worked this way |
| 29 December 2026 | **Version 5:** A3.11, the Rules and governance family and the lender rule for N3 | Approved by Hans. Made between rounds. No earlier decision changes |
| 29 December 2026 | A0: T added to the ID table. A13.6, A14 and C4 brought up to date | They described the position before rounds 1 and 2 |
| 30 December 2026 | **Version 6:** the five fixes from round 3 | Approved by Dixon, made between rounds. Hans still has to confirm |
| 30 December 2026 | A3.10: the HK$500 million line now rests on the final law, not the consultation. The line is unchanged | [A122] [A123] |
| 30 December 2026 | A13.8, Tencent: recalculated before working capital, as version 2 requires. Value HK$266 is now HK$326. The decision is still Hold | Tencent's 2023 annual report [A124] |
| 30 December 2026 | A13.6, A14, C2 and C4 brought up to date after round 4. Ten proposals listed, none applied | They described the position before round 4 |
| 30 December 2026 | **Version 7:** ten fixes, 68 to 77, and 17 choices from the draft review, 78 to 94 | Approved by Dixon and Hans, as Dixon told us. Made between rounds |
| 30 December 2026 | Opening status, A13.6, A13.7, A14 and C2 brought up to date after round 5. Seventeen proposals listed, 95 to 111, none applied | They described the position before round 5 |
| 30 December 2026 | A4.9: the note on K2 and K3 now matches change 91. A13.1: the expected L2 for GDS follows rule 8. C1 and C2: missing sections added | Found while proofreading version 7. No level or decision changes |
| 30 December 2026 | **Version 8:** changes 56, 59 and 95 to 118, and 16 wording corrections | Approved by Hans, who said that Dixon approves too. Made between rounds |
| 30 December 2026 | Versions 6 and 7 and their small details | Confirmed by Hans |
| 30 December 2026 | **Version 9:** changes 119, 120 and 123 | Approved by Hans, who said that Dixon approves too. Made between rounds |
| 31 December 2026 | **Version 10:** changes 124 to 130, the wording of point 1, the count of cases that pass, and no fixed last round | Dixon's general go-ahead. Hans approved on 31 December 2026, before round 10. Made between rounds |
| 31 December 2026 | **Version 11:** changes 131 to 136 | Dixon's general go-ahead. Hans approved on 31 December 2026, before round 10. Made between rounds, after round 8 |
| 31 December 2026 | **Version 12:** changes 137 to 140 | Dixon's general go-ahead. Hans approved on 31 December 2026, before round 10. Made between rounds, after round 9 |
| 31 December 2026 | **Version 12 is final for the submission on 3 January 2027.** No rule changes | Chosen by Hans after round 10, which did not pass |
| 1 January 2027 | **Version 13:** changes 141 to 147, added to this file before the submission | Approved by Hans, from a summary, and by Dixon, as Hans told us. Not tested in a round |
