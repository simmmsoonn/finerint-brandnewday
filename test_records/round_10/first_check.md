# Round 10, first check

AI check of rule version 12. Written before the two checks were compared. Known errors are listed in the test log, not corrected here.

## 1. CTF Services

**Lend with conditions.** Any High finding, or the downside case fails

- **Figures:** Consolidated: L1 1.04x, L16 2.80x (Downside 1.63x), L17 2.64x (1.73x without lines), L4 6.7x, L15 12.3%, T3 2.10x. Without the insurer: L16 1.70x (Downside 0.93x), L17 2.00x, L4 9.5x, T3 1.28x.
- **High:** Debt load; Hidden debt; Rules and governance (public float 23.83%)
- **Warnings:** Interest cover; Repayment
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Large liquidity, unmodified audit opinion and investment grade ratings support lending. High leverage, guarantees to affiliates and the low public float justify conditions.
- **Rule problems:** No rule says how to treat a borrower that owns an insurer. It moves L16 Downside from 1.63x to 0.93x but not the decision.

## 2. Hang Lung Group

**Lend with conditions.** Any High finding, or the downside case fails

- **Figures:** L1 0.41x, L16 2.19x (Downside 1.26x), L17 1.77x (0.87x without lines), L3 7.5x, L4 9.2x, L8 31%, T3 1.97x (1.56x with cautious capex).
- **High:** Debt load
- **Warnings:** Interest cover; Repayment
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Rents cover interest about twice and gearing is modest, but debt is over nine times EBITDA and repayment relies on refinancing.
- **Rule problems:** Depreciation as maintenance capex is almost zero for a landlord that carries property at fair value, so L16 and T3 look better than they are.

## 3. Mandarin Oriental

**Lend with conditions.** Core test is borderline: only L16 is below 1.00x

- **Figures:** 2020 EBITDA US$-61.6m, L16 -8.1x, L17 2.64x (0.74x without lines), L8 19%, L9 23%. T3 fails at 3 to 5 years and passes at 1 and 2 years with cash and lines.
- **High:** Repayment; Interest cover; Debt load
- **Warnings:** Working capital (L18)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. The loss came from hotel closures. Gearing is low, new lines are signed and the auditor found no material uncertainty. A short term and conditions fit.
- **Rule problems:** A3.10 step 5 keeps a shutdown year flat for five years, so a temporary loss fails every longer term.

## 4. Junee

**Lend with conditions.** Any High finding, or the downside case fails, because T3 needs cash already held

- **Figures:** EBITDA US$94.8k, including a related company fee of 183.7k. L1 0.42x, L16 5.8x (Downside 3.6x), L17 1.80x, L4 4.5x, T3 0.82x from business cash and passes with cash held.
- **High:** None
- **Warnings:** Repayment; Debt load
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. The core business lost money in both years, sales fell 36% and repayment rests on one related company's fee.
- **Rule problems:** A3.10 step 5 doesn't react to a related party fee that has no stated end date. Without that fee EBITDA is negative.

## 5. Neo-Concept

**No lend.** Core test fails

- **Figures:** EBITDA HK$3.1m, interest HK$7.4m, bank debt HK$44.0m, cash HK$2.6m. L16 0.39x, L17 0.03x, L3 19x, L4 30x, negative equity. T3 fails on every schedule.
- **High:** Repayment; Interest cover; Debt load; Short-term cash; Rules and governance (going concern doubt)
- **Warnings:** None
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Interest isn't covered, almost all debt is due within a year, cash is minimal and the accounts report going concern doubt.
- **Rule problems:** It is unclear if a newer debt figure without matching cash or profit may replace the balance sheet date. L17 stays about 0.2x with it.

## 6. Top Wealth Group

**Lend with conditions.** Any High finding, or the downside case fails

- **Figures:** EBITDA US$3.23m, no interest paid, debt due US$0.76m, cash US$0.18m. L1 4.2x, L17 4.3x (Downside 3.5x), L5 0.24x, L18 US$-0.73m, T3 3.8x in year 1, or 1.7x after tax owed.
- **High:** Short-term cash (L5)
- **Warnings:** Customer reliance; Working capital
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. Profit isn't becoming cash: stock doubled to US$4.0m. There is one supplier, three customers make 90% of sales, and real trading is under two years old.
- **Rule problems:** T3 and L17 ignore working capital, so a business that turns its profit into stock passes easily. L18 is only a Warning in the first bad year.

## 7. Chiyu Banking Corporation

**Lend with conditions.** Any High finding (one family: Loan quality)

- **Figures:** K1 14.72% against 7.31% needed; K2 231.61%; K3 136.19% (March 2025). K4 4.45%. K5 44.74%. ROE 2.0%, gap about -5 pts. Profit HK$460m. Deposits -6.8% in H2 2024. K8 0.2%.
- **High:** Loan quality (K4 above 4%)
- **Warnings:** Profitability (K6); Stability (K7, deposits, asterisk). Moody's cut to Baa2 in July 2024 is Medium.
- **Crucial figures missing:** None. K9 not found, but it isn't on the crucial list. Full test: yes
- **Does the evidence support it?** Yes. Capital and liquidity are strong, but bad loans nearly doubled in a year and stage 3 provisions cover only 8% of them. Conditions fit that mix.
- **Rule problems:** A2.2 and A4.9 don't say if bond sale gains (HK$433m of HK$498m pre-tax profit) are one-offs. If they were, K6 and K7 could turn High and the answer would be No lend. K7 applies quarterly limits to a half-year.

## 8. Republic First Bancorp

**No lend.** High findings in two or more families (banks and insurers)

- **Figures:** CET1 9.03% (company), 10.24% (bank), June 2022. K4 0.53%. Cost to income 76%. ROE 7.92% in 2021. Deposits -1.8% in Q2 2022. K8 about 113%: bond losses of USD 343m against CET1 of USD 303.8m.
- **High:** Capital (K8); Rules and governance (late reports, investigation, adverse opinion on internal control); Recent events (CEO and CFO left, delisting notices)
- **Warnings:** Cost to income (K5, Profitability)
- **Crucial figures missing:** None that apply. K2 and K3 don't apply to a US bank this size. K9 not found. Full test: yes
- **Does the evidence support it?** Yes. Bond losses are larger than CET1, reports were months late, controls failed and both top managers left. All of it was in filings before the test date.
- **Rule problems:** None that changes the decision. K1 looks Healthy because the bank may leave bond losses out of CET1, but K8 catches this. The rules don't rate an adverse opinion on internal control; I treated it as High, not Critical.

## 9. Chubb Limited

**Lend.** None of the above (no High finding)

- **Figures:** N1 128.9%: statutory capital USD 57.2bn against a legal minimum of USD 44.4bn, own division of two published totals. N2 86.6%. ROE 15.0%, cost of equity 7.6%, gap +7.4 pts.
- **High:** None
- **Warnings:** Solvency (N1, 100% to 150%). California wildfire loss of USD 1.5bn is Medium.
- **Crucial figures missing:** No published group N1 ratio. It was worked out from note 22 of the 10-K. Full test: yes
- **Does the evidence support it?** Yes. Record profit, low combined ratio, moderate debt and a clean audit support lending. The solvency figure is less certain because it adds different regimes.
- **Rule problems:** A4.9 doesn't say if N1 worked out from two published totals counts as published. If it doesn't, the row for a core test that can't be calculated gives No lend for now. This one point decides the case.

## 10. Sunny Optical (2382)

**Hold.** A2.4: the methods disagree (A4.7): watch

- **Figures:** DCF HK$72.4 against price 60.4: 15.4% a year, bear 8.9%, required 8.75%. 0% growth: -7.8%. Peers: P/E value 45.5, EV/EBITDA value 41.2. FCF 3-year average RMB1,651m. L16 4.9x, L17 2.6x.
- **High:** none
- **Warnings:** none that counts
- **Crucial figures missing:** none. The exact bond yield for the day is missing, but the 8% floor and the peers make it unimportant Full test: yes
- **Does the evidence support it?** Yes. The DCF needs 15% growth to justify the price, while the shares cost more than most peers. Profit has recovered but is still far below 2021. Hold fits mixed evidence.
- **Rule problems:** The rules don't say if supplier bills financed by banks are debt. Counting them changes the value by HK$6 a share, not the decision. With 0% growth the result is a Sell, so confidence is Medium.

## 11. Haidilao (6862)

**Hold.** A2.4: core test borderline, return above 0% but below the required return: watch

- **Figures:** DCF HK$16.5 against price 17.62: 7.1% a year, bear 0.3%, required 9.58%. Peers: P/E value 16.7, EV/EBITDA value 15.5 to 16.3. FCF RMB4,741m. L16 20x, L17 1.8x, E4 1.03x, E5 1.04x.
- **High:** none
- **Warnings:** Dividends (E4 about 1.03x). Currency (L14: US dollar bonds are about 95% of loans and bonds, earnings are mostly in RMB)
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Both methods put the value 5% to 12% below the price. Sales grew only 3%, but cash flow is strong, there is net cash and no High finding. A Buy or a Sell would be hard to defend.
- **Rule problems:** The bear case is almost zero (0.3%). With all 5,574m issued shares it is -0.6%, but the decision stays Hold. US peers need a lease adjustment; both ways of doing it give the same answer.

## 12. New Oriental (9901)

**Buy.** A2.4: none of the above: progress to full research

- **Figures:** DCF HK$59.9 against price 38.30: 25.3% a year, bear 19.9%, required 8%. 0% growth: 8.3%. Peers: P/E value 48.5, EV/EBITDA value 59.1. FCF US$205m, net cash US$4.7bn, prepaid fees US$1.75bn.
- **High:** none
- **Warnings:** none
- **Crucial figures missing:** none. Confidence is Medium Full test: yes
- **Does the evidence support it?** Yes. Core sales grew 21%, net cash is over half of the market value, and most cautious versions still beat the required return. But prepaid fees, falling margins and heavy share pay in 2024 make it a Buy of medium strength.
- **Rule problems:** A2.1 (last 12 months) and A4.7 (last year's growth) can be read differently: 18.7% or 43.9%. Peer profit on the full year 2024 gives Hold instead of Buy. The rules don't take prepaid student fees off net cash for shares.

## 13. Trip.com (9961)

**Hold.** A2.4: the methods disagree (A4.7): watch

- **Figures:** DCF HK$895 against price 468: 34.8% a year, bear 26.4%, required 8.68%. 0% growth: 5.5%. Peers: P/E value 756, EV/EBITDA value 461. FCF RMB14.9bn. L16 6.8x, goodwill 43% of equity.
- **High:** none
- **Warnings:** Use of capital* (E7 goodwill 43% of equity, no benchmark). Currency (L14: US dollar notes and loans above 15% of debt, few hedges)
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. The DCF and P/E say cheap, but EV/EBITDA says fairly priced and zero growth gives only 5.5%. Hold is defensible, though it rests on a small gap in one multiple.
- **Rule problems:** The decision depends on a 1.4% gap in one peer multiple. A4.4 says P/E and EV/EBITDA in opposite directions means the methods disagree. MakeMyTrip and TripAdvisor are weak peers. Another data source could easily give Buy.

## 14. NetEase (9999)

**Hold.** A2.4: the methods disagree (A4.7): watch. The High news event would also cap it at Hold

- **Figures:** DCF HK$234 against price 167: 20.8% a year, bear 13.6%, required 8%. Peers: P/E value 207, EV/EBITDA value 139. FCF RMB29.7bn, net cash RMB128bn, sales growth 1.8%.
- **High:** Recent events (criminal investigation of managers for bribery)
- **Warnings:** none
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Cash flow and P/E make the shares look cheap, even with no growth. But sales grew 1.8%, EV/EBITDA is above most peers, and a bribery case among game managers was open. Hold is cautious but reasonable.
- **Rule problems:** A2.5 makes a bribery case High even when the company is the victim and reported it itself. Here it doesn't change the decision. If the peers agreed, this rule alone would turn a Buy into Hold.

## 15. JD.com (9618)

**Buy.** A2.4: none of the above: progress to full research

- **Figures:** DCF HK$153.7 against price 127.9: 17.5% a year, bear 11.3%, required 10.56%. Peers: P/E value 309, EV/EBITDA value 232. FCF 3-year average RMB21.7bn, net cash RMB170bn. Share pay off: 9.7%.
- **High:** none
- **Warnings:** Earnings quality* (E2: receivables grew 19 pts faster than sales, no benchmark). Currency (L14: US dollar notes are about 39% of debt, but large dollar deposits stand against them)
- **Crucial figures missing:** none. Confidence is Medium Full test: yes
- **Does the evidence support it?** Yes. Price is 8.9 times profit, net cash is large and even the cautious three-year average passes. Weak points: cash comes partly from unpaid suppliers, and food delivery spending has just started.
- **Rule problems:** Share pay taken off turns Buy into Hold. A2.5 doesn't say if a money laundering fine at an associate controlled by the founder counts as High. A4.7 isn't clear if payments for asset acquisitions are capital spending.

## 16. KB Financial Group

**Hold.** Fewer than two valuation methods, or the methods disagree

- **Figures:** Price KRW 90,200. Fair price-to-book about 166,700, return 32% a year, bear case +4.5%. Peer median P/B 0.41 gives about 57,300. CET1 13.53% against 9.0%. K4 0.55%. K8 1.2%. ROE 9.3%.
- **High:** Recent events (open Fair Trade Commission case on loan-to-value data)
- **Warnings:** Funding (K2 103.89%, K9 78.7%)
- **Crucial figures missing:** None on the crucial list. K3 and quarterly deposits not found. Full test: yes
- **Does the evidence support it?** Yes. An open competition case, a pending sanction on index-linked products and thin liquidity cover all argue against buying more yet, while capital and profit are sound.
- **Rule problems:** The peer median gives no credit for a higher ROE than peers, so a better bank usually fails the agreement test. An open competition case is High with no size test (A2.5).

## 17. Primerica

**Hold.** Fewer than two valuation methods, or the methods disagree

- **Figures:** Price USD 262.07. Fair price-to-book 308, return 14.2% a year, bear case +9.1%. Peer median P/B 1.48 gives 100. ROE 20.0% without a one-off gain, cost of equity 8.2%. N1 about 430%.
- **High:** None
- **Warnings:** None. Short seller report of April 2024 is Medium.
- **Crucial figures missing:** None. N1 comes from the results release, read in a search summary. Full test: yes
- **Does the evidence support it?** Yes. Hold is reasonable at 3.9 times book after a large loss on a closed business, but the peer value that causes it is weak evidence.
- **Rule problems:** Peer P/B (A4.6) compares a sales network with low capital needs to balance sheet insurers. It can hardly ever agree with fair price-to-book at such an ROE, so Buy is out of reach.

## 18. Travelers

**Hold.** Fewer than two valuation methods, or the methods disagree; the bear case below 0% also gives Hold

- **Figures:** Price USD 264.13. Fair price-to-book 275, return 9.4% a year, only 1.039 times the price after costs. Bear case -1.6%. Peer median P/B 2.45 gives 304. N2 92.5%. ROE 18.9%.
- **High:** None
- **Warnings:** None. Q1 2025 combined ratio of 102.5% and wildfire losses are Medium.
- **Crucial figures missing:** None on the crucial list for shares. N1 isn't published, so critical question 3 is open. Full test: yes
- **Does the evidence support it?** Yes. The price is close to fair value and a lower ROE gives a loss. Two separate rows lead to the same decision.
- **Rule problems:** A2.4 gives no step for a share when N1 isn't published. US groups rarely publish it. This changed no decision.

## 19. Hinge Health (offer price US$32.00, May 2025)

**Invest with conditions.** Any High finding; valuation can't be completed

- **Figures:** No cash burn in 2024 (operating cash +US$49.0m). Cash after offer US$385.1m, no loans found. Largest customer 17.1%. Q1 2025 sales up about 50%. 2024 operating loss US$31.9m on sales of US$390.4m; Q1 2025 operating profit US$13.1m. No usable valuation method.
- **High:** Interest cover and use of capital, counted as one High (operating loss, no loans, loss shrinking)
- **Warnings:** S4 payback about 21 months (my estimate)
- **Crucial figures missing:** None. Valuation not completed Full test: yes
- **Does the evidence support it?** Yes. Growing fast, cash coming in, no debt and a profitable latest quarter. Price is the open question, so a completed valuation is the main condition.
- **Rule problems:** E6 doesn't say if shares issued at the offer count. If they do, shares grow about 25%, a second High family appears and the decision becomes Don't invest. The rule that one loss counts once also decides the case.

## 20. CoreWeave (offer price US$40.00, March 2025)

**Don't invest.** High findings in two or more families

- **Figures:** Runway 2.5 months (burn US$496m a month). Burn multiple 3.5x. Operating profit 0.90x interest. Liabilities 93% of assets. Debt 6.7x EBITDA. Microsoft 62% of sales. Leases not yet started US$15.0bn.
- **High:** Cash; Interest cover; Debt load; Short-term cash
- **Warnings:** S5 largest customer 62%; S6 commitments about 12x free cash. Also material weaknesses in controls (risk)
- **Crucial figures missing:** None. Valuation not run, not needed for this row Full test: yes
- **Does the evidence support it?** Yes. It depends on new borrowing to pay for spending and debt due within a year, with one customer at 62% of sales. Caution: most spending is tied to signed contracts and US$3.8bn of loans was undrawn.
- **Rule problems:** S1 ignores committed loans for signed contracts, so contract-backed building looks like burn. The data centre exception covers L3, L4 and L13 but not L2, L9 or L17. S2 is written for subscriptions.

## 21. StubHub (offer price US$23.50, September 2025)

**Don't invest.** High findings in two or more families

- **Figures:** Operating profit 0.77x interest. EBITDA 0.90x interest. Debt 14.3x EBITDA, about 11.3x after the offer. Q2 2025 sales down 2.9%. Margin per sale 15.9% of ticket value, so the core test passes. Take rate 20.4%, then 18.9%.
- **High:** Interest cover; Debt load; Recent events (District of Columbia lawsuit over fees)
- **Warnings:** S9 falling quarterly sales; E7 goodwill 140% of equity. Also material weaknesses and restated accounts (risk)
- **Crucial figures missing:** None. Valuation not run, not needed for this row Full test: yes
- **Does the evidence support it?** Yes. It doesn't earn its interest, sales fell just before the offer, marketing costs are rising and regulators challenge its fees. Most offer money goes to lenders and tax.
- **Rule problems:** S1 doesn't say how to treat sellers' money inside operating cash flow. The rules don't say if EBITDA should add back pay in shares; here debt is High either way.

## 22. Boeing bond due 2034

**Sell.** High findings in two or more families

- **Figures:** Spread 1.90 points, B1 14x, ratings Baa3 and BBB-. Payer: L16 -0.28x, L17 3.2x (1.8x without lines), L3 36x, negative equity, cash flow before interest about US$5.3bn.
- **High:** Credit (payer ratios count as one); Recent events (open investigations)
- **Warnings:** None
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. The credit weakness and investigations are real, but the spread is 14 times expected loss and near-term cash is strong. Hold fits a buyer to maturity better.
- **Rule problems:** A2.6: one open investigation plus one weak payer ratio gives Sell, whatever the spread or liquidity. An unconfirmed event would give Hold. EBITDA ignores customer advances, so L16 looks worse than cash flow.

## 23. Carvana bond due 2030

**Sell.** Core test fails

- **Figures:** EBITDA US$-380m, interest US$210m, or 546m with the new bond. L16 -2.4x, L17 0.17x, or 0.66x with new money. Rating Caa2, spread 7.1 points, equity US$52m.
- **High:** Credit; Recent events (rating cut)
- **Warnings:** None
- **Crucial figures missing:** B1 not found (rating is CCC level). The figures found already give the bad decision Full test: yes
- **Does the evidence support it?** Yes. The company burns cash, relies on new money and has almost no equity, while adding US$336m of yearly interest for a debt-funded purchase.
- **Rule problems:** B1 has no answer for CCC and below. L17 has no rule on whether money raised by the tested bond counts, so both views are shown.

## 24. iShares Core Hang Seng Index ETF (3115)

**Buy.** None of the above (progress)

- **Figures:** F1 one year to 30 Nov 2026: -8.74% against -8.65%, gap -0.09. F2 premium 0.01% on 29 Dec 2026. F3 largest holding 7.17%. F4 0.09% against 0.06% for the Tracker Fund, gap 0.03. F5 HK$2,382m.
- **High:** None
- **Warnings:** None
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Large, cheap fund that follows its index closely and trades at its net asset value. The decision says the fund is sound, not that the market will rise.
- **Rule problems:** The Tracker Fund (2800) follows the price index and 3115 the net total return index. I treated them as the same index for F4. No audited report was in the kit.

## 25. JPMorgan Pacific Technology Fund, (acc) USD

**Hold.** Hold for information (F6 not published for five full years)

- **Figures:** Five years: fund +23.9%, index not shown. Three years: +89.8% against +68.4%. One year: +23.5% against +5.5%. Largest holding TSMC 6.9%. Charge 1.63% against a median of about 1.8%. Size US$1,581.7m.
- **High:** None
- **Warnings:** None
- **Crucial figures missing:** F6 five-year index result. The index has only been used since 1 January 2022 Full test: no
- **Does the evidence support it?** Doubtful. Everything measurable favours the fund. Only one month of index data (December 2021) blocks a Buy. My own chain from January 2022 has the fund about 9.5 points ahead, for information only.
- **Rule problems:** F6 (A8.2) covers a fund that names no index at all, but not an index named for less than five years. That gap caused the Hold.

## 26. Franklin Technology Fund, A (acc) USD

**Hold.** Any High finding (progress only with conditions)

- **Figures:** F6 five years to 30 Nov 2026: fund +34.34% against +93.27%, gap about -59 points. Largest holding Alphabet 8.51%. Charge 1.80% against a median of about 1.81%. Size US$13.71bn.
- **High:** Performance (F6)
- **Warnings:** None
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. A 59 point gap over five years is a clear reason not to buy. Hold is arguably too kind for someone who already owns it.
- **Rule problems:** A2.5 doesn't say if a fine on a sister company counts (Western Asset, US$100m, June 2026). If it did, two High families would give Sell. F6 has no size limit, so a gap of 59 points counts the same as 1 point.

## 27. China Construction Bank (Asia), time deposit

**Deposit with conditions.** Deposit above the protection limit

- **Figures:** Protection limit HK$800,000. HK$200,000 is above it, 20% of the deposit. Rate 3.00% (seen 2 Nov 2026) against a median of 3.05%. Interest about HK$7,480. Condition: move HK$200,000 to another bank.
- **High:** None that changes the row. The fine on the parent bank would be High if it counts, with the same decision
- **Warnings:** C2 share above the limit, 20%
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. The bank is sound and the rate is close to the market. The only real problem is the part above the limit, and splitting the deposit fixes it.
- **Rule problems:** Unclear if a fine on the parent bank counts (about RMB43.5m, February 2026), and if an unconfirmed High news event would lead to Don't deposit for now.

## 28. ChinaAMC Digital Gold ETF (3418)

**Hold.** Any High finding (progress only with conditions)

- **Figures:** G3 real gold price 1.62x its 10-year average. G2 0 points from the 5% target. Price about equal to net asset value on 23 Dec 2026. Charge 0.65% against a median of 0.40%. Fund size US$15.76m, about HK$123m. Gap to gold since launch -0.24 points.
- **High:** Fund size (F5). Gold has no families
- **Warnings:** G3 1.62x; F4 0.25 points above similar funds
- **Crucial figures missing:** None. No 12-month F1 or audited report yet (listed 29 May 2026) Full test: yes
- **Does the evidence support it?** Yes. The gold itself passes. The fund is tiny and costs more than larger gold funds such as 2840 and 3081, which would do the same job.
- **Rule problems:** "The only problem is size" (Buy less) could be misread as fund size. One word, Hold, mixes a pass for gold with a fail for this fund. Gold futures were used in place of a licensed London price.

## 29. Apollo Debt Solutions BDC

**Don't invest.** High findings in two or more families

- **Figures:** Net return since launch +7.95% a year (Class I, 7 Jan 2022 to 30 Nov 2026), so the core test passes. Borrowing 98% of net assets at 30 Sept 2026. Requests to leave: 13.3% of shares against a 5% limit in the fourth quarter. Third quarter paid about 34% of requests.
- **High:** Borrowing (A3); Recent events (withdrawals limited)
- **Warnings:** None
- **Crucial figures missing:** None. Hong Kong seller's licence not found Full test: yes
- **Does the evidence support it?** Yes. A new buyer joins a queue to get out, and debt rose while investors left. Returns are still positive and most loans pay, so the problem is access and debt, not proven losses.
- **Rule problems:** The 30% line in A3 comes from Hong Kong listed alternative funds. US funds of this type may borrow up to twice their net assets, so nearly all would be High.

## 30. Spring REIT (1426)

**Invest with conditions.** Any High finding (progress only with conditions)

- **Figures:** Price HK$1.04 against net asset value HK$4.08, a discount of 74.5%. Borrowing 39.4% of total assets. Valuation 6 months old. Conditions: written reason for the discount and the 32% one-day fall; December 2026 valuation with borrowing at 40% or less.
- **High:** Valuation (A2)
- **Warnings:** A1 valuation age, 6 months
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Clean audit and loan terms met, but the discount is extreme and the fall on 2 November 2026 has no known reason. The conditions deal with both.
- **Rule problems:** A2.2 lists share pledges as High but E8 caps them at Warning. 72% of the Mercuria group's units are pledged, and counting that as High gives Don't invest. A1 moves from Warning to High in one day.
