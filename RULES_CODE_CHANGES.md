# Code changes for finance rule version 10

**For Yohanes · 31 December 2026 · Compared with the backend on `main` at commit `75b1829`**

This list says what the backend must change to go from rule version 6 to version 10. Numbers in brackets are the change numbers in C1 of the [finance reference](due_diligence_agent_finance_reference_1.md). If this list and the rules disagree, the rules are right.

**This list comes from reading the code. Nothing was run, and no code was changed.**

**Before you start**

| Sections | Rule version | Approved by |
|---|---|---|
| **1 to 7** | 7, 8 and 9 | Hans and Dixon. Dixon confirmed on 31 December 2026 |
| **8** | 10 | Dixon, on 31 December 2026. **Hans hasn't approved it yet** |

- **Start with sections 1 to 7.** They don't depend on Hans's answer about version 10.
- **Build section 8 last, and make it easy to switch off,** for example with one setting. If Hans says no, the app can then stay on version 9.
- **Change `rule_version` last.** Use 9 when sections 1 to 7 are done, and 10 when section 8 is done and Hans has approved it. If there isn't time before the submission, leave it at 6, so the app doesn't claim rules that it doesn't follow.
- **Version 10 didn't pass its test.** In round 8, 21 of 30 cases passed, and the target was 27 ([test log](test_log.md)). A version 11 may follow. Wait for this list to be updated before you build any of it.

## 1. Loans: these can change a decision

| # | File | Now | Version 9 |
|---|---|---|---|
| **1** | `settings.yaml`, `losses_grow` | `false` | `true` (68) |
| **2** | `loans.py`, `_check_cover` | Tests the requested period, even if T1 or T2 doesn't allow it. If that fails, it tries only the longest period | Test every whole number of years that T1 and T2 allow, shorter ones too, and the longest period that both allow. If only another period passes: Lend with conditions. If none passes: No lend (82, 111) |
| **3** | `loans.py`, `_check_cover` | Leaves out other repayments only for the two A2.2 exceptions | Add a third case: L17 below 1.00x, L16 1.50x or more in the Downside case, and L8 Healthy. Best decision: Lend with conditions, with a refinancing plan (72) |
| **4** | `loans.py`, `_check_cover` | Trade and gold loans count in full | Only their interest counts, up to the book value of the stock and invoices behind them, if L16 is 1.00x or more. Anything above that is due in year 1. Not used when an exception or change 3 applies (72, 81) |
| **5** | `loans.py`, `_check_cover` | No test of the loan type | A loan counts as a trade loan only if a document links it to stock, invoices, imports or gold. If the type isn't known and the borrower trades goods, show T3 both ways. Passing only as trade loans gives Lend with conditions, with a loan list as proof (96) |
| **6** | `lender.py` L1, `loans.py` T3 | Lease payments are left out | Add lease payments due in the year, principal and interest, unless rent is already taken off EBITDA (83) |
| **7** | `lender.py`, `clean_base` | Under US rules, rent is added back to EBITDA for every ratio. L5 and L17 also count those leases as debt due | For L1, L5, L17 and T3, don't add the rent back, and leave those leases out of the debt due. Keep adding it back for L3 and L4, so this needs two EBITDA figures (104) |
| **8** | `engine.py`, `_lender_tests` | Owner's loans aren't separated | If money is owed to owners or directors with no repayment date, run T3, L5 and L17 with it and without it. Passing only without it gives Lend with conditions: a signed agreement that ranks it behind our loan and stops it being repaid first (69, 80). If the owner won't sign, it counts in full |
| **9** | `lender.py`, `clean_base` | One-off gains stay in EBITDA, unless adjusted EBITDA is published | For lending, the figure without one-offs decides. Take a one-off loss out only if it used no cash and a source shows that it won't repeat (86) |
| **10** | `lender.py`, `clean_base` | Unadjusted EBITDA still has impairments in it | Add back impairments of fixed assets, land use rights and goodwill, and list them. Inventory write-downs stay in (109) |
| **11** | `lender.py`, `clean_base` | Uses cash tax, or the tax expense if it isn't found | If the current tax charge is higher than the tax paid, run the core test and T3 again with the charge. If either then fails: Lend with conditions, with proof that the tax is paid or has a payment plan (105) |
| **12** | `lender.py`, `strain` | The rate rise uses floating-rate debt first | Use all borrowings except leases, fixed or floating |
| **13** | `lender.py`, L16 with no interest to pay, and `engine.py`, `_core` | Always Healthy, so it passes | If EBITDA less tax and maintenance spending is negative: High, and L16 and L1 count as below 1.00x. If EBIT or EBITDA is negative, L2 and L13 are High too |
| **14** | `lender.py`, `leverage` | With debt and EBITDA of zero or less, L3 is Healthy if there is net cash. L4 is High even if leases are the only debt | L3 and L4 are High if there are loans or bonds, also with net cash (94). Leases alone don't trigger this: show no level, and list large leases as a risk (103) |
| **15** | `lender.py`, `_hidden_debt` | L15 is High only if the guarantees move L3 or L4 into High | L15 is High if L3 or L4 is High once the guarantees are added, also if it was High before |
| **16** | `lender.py`, unrestricted cash | No figure for buyers' deposits | For a developer, take out pre-sale money that sits inside cash. If the accounts don't say, take out all pre-sale deposits owed, never more than the cash held, as an estimate (107) |
| **17** | `loans.py`, `_check_cover` | Drawing on a bank line costs nothing | Add interest on the part drawn, at the borrower's average rate. Count a line only in the years it is open. If its end date isn't given, proof of that date is part of the condition (108) |
| **18** | `loans.py`, `_check_cover` | All income is assumed to last | If a document shows that income was one-time, or that its contract ends before the loan, show T3 again without it and without the sales in L19. If every allowed schedule then fails: Lend with conditions (106) |
| **19** | New ratio **L19** | Missing | Sales to related companies / revenue. Healthy at 50% or less, High above 50%, no Warning. High by exception. Family: Customer reliance (74, 85). Sales to the owner, directors and close family count too (106) |
| **20** | `loans.py`, `application_conditions` | Owner's guarantee for SMEs and start-ups only | Also for any unlisted company where one person or close family holds more than 50% and one of them is a director. If another company is the owner, ask for its guarantee (75, 84) |
| **21** | `engine.py`, business under 1 year old | Always No lend | If its parent is an established group and signs a full guarantee, test the parent with every lender check. Best decision: Lend with conditions (59) |
| **22** | `loans.py`, `classify` | Uses `years_trading` as given | A new holding company above an existing business takes that business's age. A new business doesn't take its parent's age (98) |

**Why change 2 matters.** If someone asks for 7 years and T1 allows 5, the code tests T3 on 7 years. If 7 years passes, it asks for a shorter loan but never checks that 5 years passes. Yearly payments are higher on a shorter loan, so the right answer could be No lend.

## 2. Banks and insurers

| # | File | Now | Version 9 |
|---|---|---|---|
| **23** | `settings.yaml`, K9 | Its Warnings don't count | `warnings_count: true` (73) |
| **24** | `financials.py`, `_roe_gap` | N3 uses reported profit | Leave one-off gains out, as K6 does (70) |
| **25** | `financials.py`, smaller banks | `liquidity_maintenance_minimum` and `core_funding_minimum` are in the settings, but no rule reads them | They take the place of K2 and K3. Below 25% or 75% is High and fails the core test (91) |
| **26** | `settings.yaml`, `bank_minimums`, and the K1 finding in `engine.py` | 4.5% for every bank | 4.5% in Hong Kong, 5% for mainland banks, and elsewhere the minimum of the bank's own regulator. `cet1_minimum` already holds this figure |
| **27** | `engine.py` or `findings.py` | A loss can count twice, in K6 and K7 | For lenders, if K7 is High only because of a loss, show the negative ROE in K6 but don't count it (95) |

## 3. Shares

| # | File | Now | Version 9 |
|---|---|---|---|
| **28** | `equity.py`, `fair_price_to_book` | No floor, reported ROE, no bear case | Cost of equity never below 8%. Take one-off gains and payments on other equity instruments out of ROE. Show the value on reported ROE beside it. Bear case: ROE 3 points lower. If that ROE is 3% or less, the bear case fails (76, 88, 89) |
| **29** | `equity.py`, `peer_method` | Uses the average of the P/E and EV/EBITDA values | If both point the same way, use the lower value |
| **30** | `equity.py`, `value_shares` and `peer_method` | A method is "above the price" if its value is more than the price | Compare value x 0.99783 with the price (120) |
| **31** | `equity.py`, `starting_cash` | The 3-year average can include the last 12 months | Average the last three full financial years, and show the last 12 months beside it |
| **32** | `equity.py`, `starting_cash` | No rule for a year when the authorities closed the business | If all three points in A4.7 are true, also work out the average without that year. If the two decisions differ, or one average is negative: Hold (119) |

## 4. Start-ups

| # | File | Now | Version 9 |
|---|---|---|---|
| **33** | `engine.py`, `_offer_limit` | Uses only the valuation | Run the listed share ratios too, and count their High findings. If they alone give Sell: Don't invest |
| **34** | New ratio **S9** | Missing | Latest quarter's sales against the same quarter last year. Below 0% is a Warning, never High. Family: Growth (77) |
| **35** | `equity.py`, E6 and E9 | Preferred shares always count separately | At a public offer, preferred shares that convert count as ordinary shares, in both years for E6 and as equity in E9 (101) |
| **36** | `equity.py`, `cost_of_equity` | Uses a stored beta only | At a public offer, use Damodaran's industry beta, adjusted for the company's own debt. Label it an estimate (56) |

## 5. Events and sector levels

| # | File | Now | Version 9 |
|---|---|---|---|
| **37** | `events.yaml`, `investigation` | "Regulator or criminal investigation", always High | High if it is open and about suspected wrongdoing. A merger review, or a tax or local inspection with no charge or claim, is Medium (99) |
| **38** | `events.yaml`, fines | No event of their own | A fine, order or settlement is High. It is Medium if an official source says that the fault is fixed and no limit on the business remains. A part that isn't paid or provided for still counts as a cash use in L17 (99) |
| **39** | `events.yaml`, `waiver_request` | Any extension is High | High only if the borrower can't repay on time, or needs a waiver or a restructuring. A routine renewal is only listed: agreed before the due date, L17 at 1.00x or more, no waiver in the last 12 months. A waiver counts for 12 months after it ends (100) |
| **40** | `events.yaml`, `rating_cut` | "One-notch rating cut" | A cut of any size that stays at BBB- or Baa3 or above (93) |
| **41** | `events.yaml`, `founder_deal` | Start-ups and shares only | Also for borrowers, such as leases and licences. Money owed to owners follows change 8 |
| **42** | `events.yaml`, `regulator_action_main_business` | Any confirmed action | The action must still be open, or still limit the main business. An audit or inquiry isn't confirmed action |
| **43** | `levels.py`, `make_ratio` | The sector level is only shown, and the Decision agent may use it | If a document shows that the sector case applies, the sector level decides (87). The sector in the intake isn't proof |

## 6. What the report must show

| # | File | Change |
|---|---|---|
| **44** | `verdict.py`, `headline` | Write "Model result:" before the decision. "Covers the borrower only" is already built (116) |
| **45** | Report and `export` | Add the disclosure note from A2.7 close to the decision. Lending has its own wording (118) |
| **46** | `equity.py` and the report | Show a 12-month target price with bear, middle and bull cases, a range, or the reason why there is none. It never changes the decision (112) |
| **47** | `verdict.py`, conditions | "With conditions" needs at least one condition that can be checked. If no rule names one, give a figure and a date, and label it our own choice |
| **48** | `settings.yaml`, `awaiting_confirmation` | Remove the notes on K7 and L18. The version 9 file says that Hans confirmed the version 6 fixes |

## 7. Smaller fixes

| # | File | Change |
|---|---|---|
| **49** | `lender.py`, `cash_cover` | With bank statements only, leave capital spending out of L17's uses, even if a figure exists. The payments already include it |
| **50** | `lender.py`, `clean_base` | Money raised after the balance sheet date: add it to debt only if it was borrowed. Then add its interest and repayments to T3. A confirmed repayment comes off both cash and debt |
| **51** | `lender.py`, `clean_base` | After a shutdown, use current trading if there is a figure. The code always uses zero |
| **52** | `lender.py` | Show L3, L4 and L8 again with our loan added. If one moves into High, list it as a risk |
| **53** | `lender.py` | Show EBITDA again with the cash dividends from associates and joint ventures |
| **54** | `lender.py`, L2 and L13 | With a loss, show the negative number instead of "not meaningful". The level stays High. The GDS test then expects L2 of -0.03x |
| **55** | `loans.py`, `classify` | If the known figure is already over its limit, don't add the note that the company is treated as an SME |
| **56** | `startup.py`, S3, S4 and S6 | Gross margin of zero or less: S4 "not meaningful", S3 High. No free cash left but commitments remain: treat S6 as above 3.0x |
| **57** | `startup.py`, `preference_payout` | Never more than the money left after debt and senior preferences |
| **58** | `financials.py`, K1 | If a requirement that will rise gives K1 a worse level, list it as a risk. The figure is already shown (114) |
| **59** | `figures.yaml`, `beta` | Allow the main index of the company's home market. For an unlisted bank, use the median beta of listed local banks. Label both as estimates (110) |
| **60** | `settings.yaml`, `cost_of_equity_estimate` | It has rates for RMB and HKD only. USD uses the US 10-year yield. Any other currency uses its own 10-year government yield, and the euro uses Germany's (123) |
| **61** | Cross-checker | The question on total debt is answered when the company's own papers show total debt and the amount due in 12 months. A figure found only on a data site leaves it open (97) |

## 8. Version 10: build last

**Hans hasn't approved these yet.**

| # | File | Now | Version 10 |
|---|---|---|---|
| **62** | `engine.py`, `lender.py` and `loans.py` | A failed core test or T3 stands, also for a group that earns through associates and joint ventures | If the core test or T3 fails, work out L1, L16, L17 and T3 again with the cash dividends from associates and joint ventures added to EBITDA. If L16 and L17 are then not both below 1.00x, and T3 passes where it applies: Lend with conditions at best. A3.2 has the four limits on which dividends count. Show both sets of figures (124) |
| **63** | `equity.py`, `fair_price_to_book` | A return below 0% gives Sell | For a life insurer, first work it out again with the three-year average of its operating return on equity. If that gives 0% or more: Hold at best, with Medium confidence at best. It can never give a Buy. A confirmed Critical event, or High findings in two families, still gives Sell (125) |
| **64** | `lender.py`, L9 | Total liabilities / total assets | Take customers' advances off both. If the advances are as large as total assets or larger, L9 is High. Show the plain ratio beside it (126) |
| **65** | `events.yaml`, `investigation` | No rule for former managers | Medium if the person left more than 12 months before it was announced, and has no post or control any more. High if an official source or the company says that the company itself is affected. If only news says so, it is a High event that isn't confirmed (129) |

**Change 53 comes before change 62,** because both need the dividends received. Change 62 needs them for each of the last three years, and the money paid into the same companies.

Changes 127, 128 and 130 are about funds and bonds, which aren't in version 1 of the product.

## 9. What helps to build and test it

**Already right in the code**

- Asterisk ratios don't count towards three Warnings (78), and three Warnings add one High (79).
- A core test that can't be calculated gives "hold for information" (90).
- K1 to K4 use the newest date, and K5 and K6 use full years (113).
- K1 is shown with a requirement that will rise, and with shares sold since (114, 115).
- K6 and N3 with a beta of 1 are for information only (110).
- K1 at exactly 2 points, S2 with no growth, S8 when both figures fall, and N2 when it improves.

**New figure names needed.** These are suggestions. None is in `figures.yaml` yet.

| Name | Used in changes |
|---|---|
| `related_party_sales` | 18, 19 |
| `owner_loans` | 8 |
| `trade_loans`, `pledged_stock_and_invoices` | 4, 5 |
| `lease_interest` | 6. `lease_payments` already exists |
| `current_tax_charge` | 11 |
| `pre_sale_deposits`, `pre_sale_cash_included` | 16 |
| `income_that_may_not_last` | 18 |
| `funds_raised_as_shares`, `debt_repaid_after_year_end` | 50 |
| `associate_dividends_received` | 53, 62 |
| `paid_into_associates` | 62 |
| `insurer_operating_profit_after_tax` | 63 |
| `customer_advances` | 64 |
| `fines_unpaid` | 38 |
| `liquidity_maintenance_ratio`, `core_funding_ratio` | 25 |
| `other_equity_payments`, `other_equity_instruments` | 28 |
| `quarter_revenue`, `quarter_revenue_prior_year` | 34 |
| `industry_unlevered_beta` | 36 |

**Tests to add**

| Case | Expected | Change |
|---|---|---|
| EBITDA of -10 in the Downside case | -12, not -8 | 1 |
| Loan of HK$5 million at 6%, HK$1.0 million a year for debt, nothing else owed | T3 is 0.86x over 5 years and 1.50x over 10 | 2 |
| A loan longer than T1 allows, where T3 passes only at the longer period | No lend | 2 |
| Swire Properties: L17 0.79x, Downside L16 2.03x, L8 16% | Lend with conditions, with a refinancing plan | 3 |
| Advance JV: T3 0.55x with the owner's loan, 1.24x without | Lend with conditions | 8 |
| No debt and negative EBITDA | L16 High, and it counts as below 1.00x | 13 |
| PacWest and Western Alliance: Warnings in Capital, Funding and Profitability | Lend with conditions | 23 |
| Mainland bank with a CET1 ratio of 4.8% | Critical | 26 |
| Galaxy Entertainment: -18.9% a year with 2022, 24.7% without it | Hold, not Sell | 32 |
| Price HK$10.00, value HK$12.60, required return 9%, dividend HK$0.40 | Target price HK$11.36 | 46 |
| CK Infrastructure, 2024: L16 0.74x and L17 0.71x, or 6.47x and 1.19x with the dividends | Lend with conditions, not No lend | 62 |
| Road King, 2022: L16 0.03x and L17 0.66x, or 0.40x and 0.71x with the dividends | Still No lend | 62 |
| AIA on 30 April 2025: -1.5% a year on reported ROE | Hold, not Sell | 63 |

The company figures come from the finance team's test log. Those for changes 62 and 63 come from a [rough screen](test_records/version_10/screens.md) with Yahoo Finance figures, so check them against the reports first. The other rows are invented examples or simple arithmetic.

**For Dixon and Hans to settle**

- **GDS in A13.1 and change 7.** The rule now leaves US operating leases out of the debt due, but the expected L5 and L17 for GDS still include them. Without them, L5 is 3.92x instead of 3.81x, and L17 is 2.13x instead of 2.10x. No level changes. Say which figures the test should expect.

**Not in version 1 of the product:** changes 71 and 102 (funds that never close) and 92 (issuer ratios on bonds). Change 117 is about test rounds, not code.
