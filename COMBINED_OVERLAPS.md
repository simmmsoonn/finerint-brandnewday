# Overlaps between our fixes and Yohanes's fixes

2 January 2027. For Hans, Dixon and Yohanes to check. Local branch `combine/fixes-and-yohanes`. Nothing is pushed.

It holds `fix/structured-data` (024cde8), `main` (867ef30) and `fix/yohanes-y1-y15` (a84c25d). None of those three has changed.

## 1. Where both sides changed the same thing

| # | What | Our side | Yohanes's side | What is kept |
|---|---|---|---|---|
| 1 | Capital spending | Adds up every payment row, takes refunds off | Same idea, and the company's own measure is saved apart | Both. Code's total goes first |
| 2 | Depreciation | Reads it from the notes, and checks it | Reads it from the expense notes | Both. The reading that adds up to a printed total goes first |
| 3 | Leases | Kept apart from borrowings | Reads lease debt from the notes | Both. Not counted twice |
| 4 | Money that customers paid in advance | Current and non-current added up, `customer_advances` | Saved as `customer_prepayments` | One amount under both names |
| 5 | Number of shares | Reads "in thousands" correctly | Compares it with the average number, refuses shares that aren't issued | Both |
| 6 | Similar companies | Needs a stated reason (`peer_business`) and a multiple under a year old | Past earnings only, and a reason (`peer_reason`) | All conditions count. Either name works for the reason |
| 7 | Founder deals | Exception for deals that were approved independently | A customer or investor isn't the founder | Both |
| 8 | Business shutdown | Words that the source must have | One contract that ends isn't a shutdown | Yohanes's rule, with our list of what to look for |
| 9 | Dividends to minorities | Stricter wording check | Same check, simpler | Ours |
| 10 | Wrong unit (thousand or million) | Reads the unit of the table | Reads the unit of the page | Both. Ours answers first |
| 11 | Which of two figures counts | Checked figures go before unchecked ones | Total from the cash flow statement goes first | Both, in that order: Yohanes's, then ours |
| 12 | Company website and annual report | Checks that the site and report belong to the company | Wikidata, `ir.` addresses, the report of the year before | Ours as the base, Yohanes's extra sources added |
| 13 | What the cross-checker sees | Status of each figure | All facts, in a shorter list | Yohanes's list, with our status. A figure that doesn't agree never stands under "figures that agree" |
| 14 | A section that the writer can't finish | The report goes on, with a note | The run stops | Ours |
| 15 | "Not found" in the report | Shows the value at the unchecked rate | Names the exact figure that is missing | Both |
| 16 | Agent prompts | New layout for every agent | New lines in the old layout | Our layout, with Yohanes's new points in it |

## 2. Faults that only the combination had

Git didn't show these. The tests and a careful read did, and all are fixed.

- A start-up's advances from customers got lost, because our reader needed a heading that a short balance sheet doesn't have.
- A figure that we mark as wrong could land in Yohanes's list of figures that agree.
- Two functions with the same name (`_added_up`) replaced each other.

## 3. What changes in the numbers

Seven stored runs, recalculated without AI, our version against the combined one. **No decision changes.**

| Run | Difference |
|---|---|
| Lenovo loan (3 runs) | None in the ratios. L1 0.78x, L13 4.15x, L16 1.24x, "Lend with conditions" |
| Nameson loan | None |
| Crystal shares | L7 is now found: 1.72x |
| Xtep shares | L7 is now found: 2.06x. Share growth is now found: 4.6% (2,806.1m against 2,683.7m) |
| Techtronic shares | L7 is now found: 0.91x. Value per share HK$171.60, was HK$173.59. Value at the unchecked rate HK$93.41, was HK$94.47. Still "Hold" |

Why Techtronic moves: the combined code finds the change in working capital of both half-years. It can use the last 12 months (-US$195.7m) instead of the year 2025 (-US$216.9m).

## 4. Tests

- Backend: all 1,769 pass. All tests of both sides are kept. Yohanes replaced one of them (`test_the_long_note_is_gone`) with a stricter one.
- Web app: 104 pass, and the types are clean.
- Login: tested with the real packages `limits` 5.8.0 and `zxcvbn` 4.5.0. Everybody who runs the backend has to install the requirements again, or it won't start.
- **Not tested:** a new run with AI. The stored runs only test the reading and the calculation.

## 5. To decide together

1. **The note about the project.** Yohanes switched it off in every report (`show_disclosure: false`). Rule A2.7 asks for it. I kept Yohanes's setting.
2. **Cost and speed.** Yohanes set most agents to think harder, with more steps and twice as many calls at once. A run can cost more. I kept this.
3. **Rule changes from Yohanes** that Hans and Dixon haven't reviewed here: a share is never worth less than zero, dividend cover never compares two different years, the US rent rule needs a clear statement, a start-up's runway includes its capital spending.

## 6. Four mistakes from the first real run, fixed on 2 January 2027

One real run with AI (Lenovo, loan) on the combined code gave "Lend with conditions" and showed four mistakes. The fixes are general, with no company names in the rules.

| Mistake | Now |
|---|---|
| A loan of HK$10,000,000 was saved as 10,000,000 million | Code refuses a loan amount, collateral value or round size "in millions" or "in thousands" if the page doesn't say so, and tells the agent what to do |
| The main risks named a bond that was already converted, and notes due after our loan ends | A debt is left out only if the text says that this very debt has ended as a whole, or if its full date is after our loan. In doubt it stays. Amounts such as "HK$500M" and "US$2bn" are now understood too |
| The size of the world's server market was set against the company's sales as a contradiction | Only the company's own claims and uploaded papers are compared with its accounts, and a market size never is |
| Lease debt of March was used although the interim report has September | The note of an interim report, with two dates in one year, is now read |

Stored runs, before and after: only the Lenovo run above moves (L3 0.00x, was 0.01x. L4 1.92x, was 1.93x. L8 0.1%, was 0.6%). **No decision changes.** Backend tests: all 1,803 pass. The fixes haven't been tried in a new run with AI.
