# Code changes for finance rule version 7

**For Yohanes · 30 December 2026 · Compared with `main` at commit `784e5cf`**

The [finance reference](due_diligence_agent_finance_reference_1.md) decides if this list and the rules disagree. Numbers in brackets are the change numbers in C1. This list comes from reading the code. Nothing was run or changed.

**Round 5 is done, and version 8 is likely.** The [review pack](finance_review_pack.md) lists 17 proposed changes, 95 to 111. Don't build them until Dixon and Hans approve them. If they do, this list will be updated for version 8.

## Do these first: they change decisions

| # | File | Now | Version 7 |
|---|---|---|---|
| **1** | `settings.yaml` | `rule_version: 6` | `7`. Also update the comments about items 68 to 77 |
| **2** | `settings.yaml`, `losses_grow` | `false` | `true` (68) |
| **3** | `loans.py`, `_check_cover` | Leaves out other repayments only for the two A2.2 exceptions | Add the third case: L17 below 1.00x, L16 1.50x or more in the Downside case, and L8 Healthy. Best decision: Lend with conditions, with a refinancing plan (72) |
| **4** | `loans.py`, `_check_cover` | Trade and gold loans count in full | Only their interest counts, up to the book value of the stock and invoices behind them, if L16 is 1.00x or more. Anything above that is due in year 1. Not used when an exception or change 3 applies (72, 81) |
| **5** | `loans.py`, `_check_cover` | Tries only the longest period | Try every whole number of years, shorter ones too. If only another period passes: Lend with conditions (82) |
| **6** | `loans.py` T3 and `lender.py` L1 | Leases are left out | Add lease payments due in the year, principal and interest, unless rent is already taken off EBITDA (83) |
| **7** | `engine.py`, `_lender_tests` | Owner's loans aren't separated | If money is owed to owners or directors with no repayment date, run T3, L5 and L17 with and without it. Passing only without it gives Lend with conditions: a signed agreement that ranks it behind our loan and stops it being repaid first (69, 80). If the owner won't sign, it counts in full |
| **8** | `lender.py`, `clean_base` | One-off gains stay in EBITDA, unless adjusted EBITDA is published | For lending, the figure without one-offs decides. Take a one-off loss out only if it used no cash and a source shows that it won't repeat (86) |
| **9** | `lender.py`, `strain` | The rate rise uses floating-rate debt first | Use all borrowings except leases, fixed or floating |
| **10** | `lender.py`, L16 with no interest to pay | Always Healthy, so it passes | If EBITDA less tax and maintenance spending is negative: High, and it counts as below 1.00x. The same for L1, L2 and L13 |
| **11** | `settings.yaml`, K9 | Its Warnings don't count | `warnings_count: true` (73) |
| **12** | New ratio **L19** | Missing | Sales to related companies / revenue. Healthy at 50% or less, High above 50%, no Warning. High by exception. Family: Customer reliance (74, 85) |
| **13** | New ratio **S9** | Missing | Latest quarter's sales against the same quarter last year. Below 0% is a Warning, never High. Family: Growth (77) |
| **14** | `loans.py`, `application_conditions` | Owner's guarantee for SMEs and start-ups only | Also for any unlisted company where one person or close family holds more than 50% and one of them is a director. If another company is the owner, ask for its guarantee (75, 84) |
| **15** | `equity.py`, `fair_price_to_book` | No floor, reported ROE, no bear case | Cost of equity never below 8%. Take one-off gains and payments on other equity instruments out of ROE. Bear case: ROE 3 points lower. If that ROE is 3% or less, the bear case fails (76, 88, 89) |
| **16** | `engine.py`, `_offer_limit` | Uses only the valuation | Also count High findings from the listed ratios. If they alone give Sell: Don't invest |
| **17** | `financials.py`, `_roe_gap` | N3 uses reported profit | Leave one-off gains out, as K6 does (70) |
| **18** | `financials.py`, smaller banks | `liquidity_maintenance_minimum` and `core_funding_minimum` are in the settings, but no rule reads them | They take the place of K2 and K3. Below 25% or 75% is High and fails the core test (91) |
| **19** | `levels.py`, `make_ratio` | The sector level is only shown, and the Decision agent may use it | If a document shows that the sector case applies, the sector level decides (87) |

## Smaller fixes

| # | File | Change |
|---|---|---|
| **20** | `lender.py`, `cash_cover` | With bank statements only, leave capital spending out of L17's uses, even if a figure exists. The payments already include it |
| **21** | `lender.py`, `clean_base` | Money raised after the balance sheet date: add it to debt only if it was borrowed. Count it in T3 too |
| **22** | `lender.py` | Show L3, L4 and L8 again with our loan added. If one moves into High, list it as a risk |
| **23** | `lender.py`, `leverage` | If the company has debt and EBITDA is zero or negative, L3 is High even with net cash. Now it is Healthy (94) |
| **24** | `startup.py`, S4 and S6 | Gross margin of zero or less: S4 "not meaningful", S3 High. No free cash left but commitments remain: treat S6 as above 3.0x |
| **25** | `startup.py`, `preference_payout` | Never more than the money left after debt and senior preferences |
| **26** | `events.yaml`, `rating_cut` | Medium now covers a cut of any size that stays at BBB- or Baa3 or above (93) |
| **27** | `loans.py`, `classify` | If the known figure is already over its limit, don't add the note that the company is treated as an SME |
| **28** | `lender.py`, L2 and L13 | With a loss, show the negative number instead of "not meaningful". The level stays High. The GDS test then expects L2 of -0.03x |

## Already right in the code

- Asterisk ratios don't count towards three Warnings (78), and three Warnings add one High (79).
- A core test that can't be calculated gives "hold for information" (90).
- K1 at exactly 2 points, S2 with no growth, S8 when both figures fall, and N2 when it improves.

## New figure names needed

| Name | Used in |
|---|---|
| `related_party_sales` | L19 |
| `quarter_revenue`, `quarter_revenue_prior_year` | S9 |
| `owner_loans` | Owner's loan test |
| `trade_loans`, `pledged_stock_and_invoices` | T3 |
| `lease_interest` | L1 and T3. `lease_payments` already exists |
| `funds_raised_as_shares` | Change 21 |
| `other_equity_payments`, `other_equity_instruments` | ROE of banks and insurers |
| `liquidity_maintenance_ratio`, `core_funding_ratio` | Smaller banks |

## Tests to add

| Case | Expected |
|---|---|
| EBITDA of -10 in the Downside case | -12, not -8 |
| Advance JV: T3 0.55x with the owner's loan, 1.24x without | Lend with conditions |
| Swire Properties: L17 below 1.00x, Downside L16 above 1.50x, L8 Healthy | Lend with conditions, with a refinancing plan |
| PacWest and Western Alliance: Warnings in Capital, Funding and Profitability | Lend with conditions |
| No debt and negative EBITDA | L16 High, and it counts as below 1.00x |

**Not in version 1 of the product:** changes 71 (funds that never close) and 92 (issuer ratios on bonds).
