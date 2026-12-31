# Round 10, second check

AI check of rule version 12. Written before the two checks were compared. Known errors are listed in the test log, not corrected here.

## 1. CTF Services (0659)

**Lend with conditions.** Any High finding: send with conditions

- **Figures:** L16 2.80x, Downside 1.63x. L17 about 2.1x. L1 0.98x under the refinancing exception. L3 3.2x to 4.5x, L4 6.7x, L8 49.6% (67.5% without insurer cash), L9 74.5%. T3 about 2.1x. Debt HK$34,696m, HK$2,331m due in 12 months. Audit unmodified. Literal L16 with all interest income removed is 0.69x.
- **High:** Debt load (L4, L9); Rules and governance (public float about 24%, below 25%)
- **Warnings:** Repayment (L1), Interest cover (L2), Hidden debt (L15)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Strong cash cover and long debt dates support lending. High liabilities, large special dividends and the float shortfall justify conditions.
- **Rule problems:** A3.2 on interest income breaks for a group that owns a life insurer, because read literally L16 is 0.69x. The decision stays the same. L4 and L9 mix insurance liabilities with ordinary debt. A11.4 isn't in the kit.

## 2. Hang Lung Group (0010)

**Lend with conditions.** Any High finding: send with conditions

- **Figures:** L16 2.18x, Downside 1.25x. L17 1.77x with lines, 0.87x without, 1.52x with the HK$10bn loan signed in January 2025. L1 0.40x under the refinancing exception. L3 7.5x, L4 9.2x, L8 31%. T3 1.95x. Debt HK$57,794m, HK$9,340m due in 12 months. Audit unmodified.
- **High:** Debt load (L3, L4)
- **Warnings:** Repayment (L1), Interest cover (L2, L13)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Rental cash covers interest twice and gearing is low, but debt is over seven times EBITDA and interest cover has fallen for two years.
- **Rule problems:** None that change the decision. L3 and L4 are harsh for an investment property owner with 31% gearing.

## 3. Mandarin Oriental International

**Lend with conditions.** Core test is borderline: only L16 is below 1.00x. T3 passes only on a shorter schedule and with cash and lines

- **Figures:** EBITDA minus US$61.6m. L16 minus 8.1x. L17 about 1.7x, using cash 164.6m and committed lines 423m. L8 19%. T3 passes for 1 and 2 years, fails for 3, 4 and 5. Debt US$671m, US$64m due in 2021 and US$605m in years 3 to 4. Audit unmodified, no going concern paragraph.
- **High:** Interest cover, Debt load, Repayment
- **Warnings:** Working capital (L18)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. The pandemic loss can't pay interest, but liquidity is strong, gearing is low and there are no cash flow covenants. A two year loan with conditions fits.
- **Rule problems:** T3 ignores the US$708m building plan. A3.2 on shutdowns doesn't say if one quarter can be annualised. Neither changes the decision.

## 4. Junee Limited

**Lend with conditions.** T3 needs cash already held, and the owner's guarantee isn't signed

- **Figures:** EBITDA US$94,848 with a related company's management fee, minus US$88,825 without it. L16 5.8x, or 2.0x with the tax charge. L17 2.0x. L1 0.51x under the refinancing exception. T3 0.84x without cash and at least 1.66x with it. Debt US$388,869, US$151,544 due in 12 months. Audit unmodified.
- **High:** None
- **Warnings:** Repayment (L1), Debt load (L4), Customer reliance (L11, asterisk)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. The design business loses money. Repayment rests on one related company's fee and on cash that fell 44% in a year. Revenue fell 36%. Without the fee the core test and T3 fail.
- **Rule problems:** A3.2 doesn't say if a recurring fee below loss from operations counts in EBITDA. This decides between Lend with conditions and No lend. L19 covers only sales, so it misses the fee.

## 5. Neo-Concept International

**No lend.** Core test fails: L16 and L17 are both below 1.00x, also without the owner's debt, and T3 fails on every period

- **Figures:** EBITDA about HK$3.1m against interest HK$7.4m. L16 0.4x. L17 about 0.05x. L9 113%, equity minus HK$12.1m. T3 0.36x before any principal. Bank debt HK$44.0m, all due in 12 months, and HK$28.6m owed to the owner's company. Audit unmodified with a going concern paragraph.
- **High:** Repayment, Interest cover, Debt load, Short-term cash, Rules and governance (going concern)
- **Warnings:** Working capital (L18), Customer reliance (L11, asterisk)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Negative equity, falling sales, cash outflow, one main customer and the auditor's going concern warning all point the same way.
- **Rule problems:** None that change the decision. The 12 month rule matters, because 2022 alone would pass L16 at 3.1x.

## 6. Top Wealth Group

**Lend with conditions.** Unlisted company run by its owner without a signed guarantee (A3.11), and one High finding (L5)

- **Figures:** EBITDA US$3.23m. No interest, so L16 is Healthy. L17 4.3x, 3.6x with the tax charge. L1 4.2x. L5 0.24x. L9 33%. T3 at least 3.1x. Operating cash minus US$0.73m in 12 months. Borrowings US$595,000 and director's loan US$163,000. Audit unmodified for 2022.
- **High:** Short-term cash (L5)
- **Warnings:** Working capital (L12, L18, asterisk), Customer reliance (L11, asterisk)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. Reported profit of about US$3m has produced almost no cash, no tax was ever paid, and one firm is customer, landlord and logistics provider. Conditions help, but the profit isn't proven by cash.
- **Rule problems:** EBITDA drives L16, L17 and T3, so profit held in stock and receivables passes easily. L18 is only a capped Warning after one bad year.

## 7. Chiyu Banking Corporation

**Lend with conditions.** Any High finding: send with conditions

- **Figures:** CET1 14.72%, LCR 231.61%, NSFR 136.19% (Mar 2025). Classified loans 4.45% (2.31% a year before). Cost to income 44.74%. ROE about 2.0%. Deposits down 6.8% in the second half of 2024. Hidden bond loss 0.2% of CET1. Deloitte unmodified.
- **High:** Loan quality (K4 above 4%)
- **Warnings:** Profitability (K6, ROE below cost of equity). Stability (K7, deposits) with an asterisk, doesn't count.
- **Crucial figures missing:** None. K9 uninsured deposits not found, not on the crucial list. Full test: yes
- **Does the evidence support it?** Yes. Capital and liquidity are strong and the bank is profitable, but bad loans doubled and profit is thin. Conditions fit that picture.
- **Rule problems:** None that changes the decision. K9 is hardly ever published in Hong Kong. A half-year deposit fall is judged with the quarterly 5% line.

## 8. Republic First Bancorp

**No lend.** High findings in two or more families: do not progress

- **Figures:** CET1 9.03% (June 2022, requirement 7%). Hidden losses on held-to-maturity bonds US$200.0m, 65.8% of CET1. Non-performing loans 0.53%. Q2 2022 profit US$3.9m. Deposits down 1.8% in the quarter. Accounts opinion unqualified, internal control opinion adverse.
- **High:** Capital (K8). Rules and governance (late annual and quarterly reports, control failures). Recent events (CEO and CFO resigned).
- **Warnings:** Profitability (K5 cost to income 76%)
- **Crucial figures missing:** None that applies. K2 and K3 don't apply to a US bank this size. K9 not found. Full test: yes
- **Does the evidence support it?** Yes. Large hidden losses, seven months late accounts, Nasdaq notices, three control weaknesses and a management fight were all official facts by the test date.
- **Rule problems:** A3.6 doesn't say if an adverse opinion on internal control only is Critical. K8 doesn't say if US available-for-sale losses left out of CET1 count. No change to the decision.

## 9. Chubb Limited

**Lend.** None of the above: send to approver

- **Figures:** N1 129%: statutory capital US$57.2bn over minimum US$44.4bn, our division. Combined ratio 86.6%. ROE 15.0%, cost of equity 7.6%. Financial debt 19.1% of capital. PwC unqualified.
- **High:** None
- **Warnings:** Solvency (N1 between 100% and 150%)
- **Crucial figures missing:** None if N1 may be calculated. Chubb publishes no group ratio itself. Full test: yes
- **Does the evidence support it?** Yes. Record profit, underwriting profit in all three years, low debt and a clean audit report. The wildfire cost of US$1.5bn is about 13% of yearly pre-tax profit.
- **Rule problems:** A4.9 doesn't say if N1 may be calculated from two published totals. If not, the core test can't be calculated and the result is No lend for now. This wording can change the decision for US groups.

## 10. Sunny Optical (2382)

**Hold.** Fewer than two valuation methods, or the methods disagree (A4.7): watch

- **Figures:** Price HK$60.40. DCF HK$78.7, return 18.7% a year, bear 12.6%, cost of equity 8.76%. Peers: P/E HK$45.5, EV/EBITDA HK$48.0. Net cash RMB 17.4bn. L16 5.3x, L17 6.7x, E9 gap positive.
- **High:** none
- **Warnings:** Currency (L14): about 84% of debt in US dollars. Risks: large note payables, holder's share collar.
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Profit has recovered and there is net cash, but the share costs 22 times profit against 17 for peers. The DCF turns negative (-2.8% a year) if growth stops. Waiting is reasonable.
- **Rule problems:** Not clear if financial products at fair value count as cash. Discounted bills inside note payables aren't counted as debt. Neither changes the decision.

## 11. Haidilao (6862)

**Hold.** Core test is borderline: expected return is above 0% but below the required return: watch

- **Figures:** Price HK$17.62. DCF HK$16.7, return 7.6% a year against 9.58% required, bear 0.9%. Peers: P/E HK$16.7, EV/EBITDA HK$16.4. L16 20x, L17 1.9x. E4 1.05x.
- **High:** none
- **Warnings:** Dividends (E4 1.05x), Currency (L14, US dollar bonds).
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Sales grew only 3%, almost all profit is paid out, and both methods give a value slightly below the price. Cash and margins are strong, so Sell wouldn't fit.
- **Rule problems:** None that change the decision. E5 doesn't say if lease payments are taken off.

## 12. New Oriental (9901)

**Buy.** None of the above: progress to full research

- **Figures:** Price HK$38.30. DCF HK$46.0, return 17.3% a year against 10.42%, bear 13.2%. Peers: P/E HK$48.2, EV/EBITDA HK$58.7. Net cash US$4.67bn. The price needs 9.4% growth.
- **High:** none
- **Warnings:** none that count. Risk: US$1.75bn of fees paid in advance sit behind the net cash.
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Doubtful. Cheap against peers and rich in cash, but the DCF uses 18.7% growth. Latest quarter sales fell 2.0% in total, and guidance is 10% to 13% without East Buy. With 10% growth the value is only HK$38.7, which would be Hold.
- **Rule problems:** A4.7 growth rule: last year's growth is used even when the latest quarter and the company's guidance are much lower. Also unclear if it means the last full year or the last 12 months.

## 13. Trip.com (9961)

**Hold.** Fewer than two valuation methods, or the methods disagree (A4.7): watch

- **Figures:** Price HK$468. DCF about HK$912, return 35.6% a year against 8.68%, bear 27.3%. Peers: P/E HK$756, EV/EBITDA HK$388 to HK$461. Net cash RMB 37bn to 48bn. L16 6.8x, L17 4.1x.
- **High:** none
- **Warnings:** Use of capital (goodwill 43% of equity). Currency probable, exact share not found.
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Hold is cautious but fits. The DCF needs almost no growth to justify the price, yet the value falls to about HK$430 if growth stops, and EV/EBITDA isn't cheap against peers.
- **Rule problems:** A4.4: unclear which of the RMB 47bn investments count as associates. The peer range runs from 6 to 71 times EBITDA, so a weak median blocks a strong DCF.

## 14. NetEase (9999)

**Hold.** Fewer than two valuation methods, or the methods disagree (A4.7): watch

- **Figures:** Price HK$167. DCF HK$234, return 20.8% a year against 8%, bear 13.6%. Peers: P/E HK$207, EV/EBITDA HK$137. Net cash RMB 128bn. L16 50x, L17 6.0x.
- **High:** Recent events (criminal case against former senior staff, company notice of November 2024)
- **Warnings:** none that count
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Yes. Very strong cash and profit, but sales grew only 1.8%, studios were closed, several senior people left, and a corruption case is open. Peers don't agree on the value. Hold is cautious but reasonable.
- **Rule problems:** A2.5 counts a criminal case against managers as High even when the company is the victim and reported it. It didn't decide this case, because the methods disagree anyway.

## 15. JD.com (9618)

**Buy.** None of the above: progress to full research

- **Figures:** Price HK$127.90. DCF HK$145, return 15.2% a year against 10.55%, bear 10.3%. Without long-term deposits HK$125 and 9.7%. Peers: P/E HK$306, EV/EBITDA HK$209. L16 7.6x, L17 about 7x.
- **High:** none
- **Warnings:** Currency (L14, US dollar notes). E2 at 19 points, asterisk, doesn't count.
- **Crucial figures missing:** none Full test: yes
- **Does the evidence support it?** Doubtful. At 8.9 times profit with large net cash it looks cheap. But the Buy depends on counting RMB 56bn of long-term deposits as cash. Without them, or with staff share costs taken off, it is Hold. The new RMB 10bn food delivery subsidy isn't in the figures.
- **Rule problems:** A4.7 doesn't say if deposits and wealth products longer than one year count as net cash. That alone flips Buy to Hold here. The recipe also ignores announced spending plans.

## 16. KB Financial Group

**Hold.** Valuation methods disagree: watch. Any High finding gives the same step.

- **Figures:** CET1 13.67%, LCR 103.89%, NSFR 118.48% (press), bad loans 0.76%, ROE 9.34%. Price KRW 90,200. Fair price-to-book value about 166,000, return about 32% a year, bear case +4.4%. Peer value about 57,200.
- **High:** Recent events (open Fair Trade Commission case, plus product sales and improper loan findings)
- **Warnings:** Funding (K2 103.89%, K9 78.7%)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Cheap against its own returns, but all Korean banks trade at a discount, and three conduct matters were open with unknown cost.
- **Rule problems:** Five of six peers share the Korean discount, so peer price-to-book can hardly ever support a Buy for a Korean bank.

## 17. Primerica

**Hold.** Valuation methods disagree: watch

- **Figures:** Risk-based capital about 430%. ROE 19.4% in 2024, three-year average 26.5%. Cost of equity 8.2%. Price US$262.07. Fair price-to-book value US$306, return 13.8% a year, bear case +8.8%. Peer value US$100 (median 1.48 times book).
- **High:** None
- **Warnings:** None that counts. Trend flag on falling ROE.
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Strong company with no High finding, but at 3.9 times book the price needs an average ROE above 23% to hold.
- **Rule problems:** Peer price-to-book against capital-heavy insurers always says too expensive for a company that earns a third of profit from selling funds. The 2022 ROE is lifted by an accounting change.

## 18. Travelers

**Hold.** Valuation methods don't agree: watch. The failed bear case gives the same step.

- **Figures:** Combined ratio 92.5%. ROE 18.9% in 2024, average 14.06% without a one-off tax gain. Price US$264.13. Fair price-to-book value US$272, return 9.0% a year, only 2.7% above the price after costs. Bear case -1.9%. Peer value US$301.
- **High:** None
- **Warnings:** None that counts
- **Crucial figures missing:** None on the crucial list for shares. N1 isn't published, so critical question 3 is open. Full test: yes
- **Does the evidence support it?** Yes. Good business at about a fair price. If ROE falls back to the 2022 to 2023 level, the return is negative.
- **Rule problems:** With reported ROE the first method would be 5.5% above the price instead of 2.7%, so the 5% line is a close call. The bear case fails either way, so Hold is firm.

## 19. Hinge Health (offer at US$32)

**Invest with conditions.** Any High finding: progress only if conditions are met. A5.4 rule 6 also applies

- **Figures:** Revenue US$390.4m, up 33%. Last 12 months EBIT 12.7m, net profit 31.7m. No cash burn, cash after the offer 385m, no loans. Value at offer US$2.58bn. Peers at about 30x EV/EBITDA give about US$11 a share against 32. DCF can't be used. Audit by Deloitte unmodified.
- **High:** Dilution and control (E6, new shares up about 25%)
- **Warnings:** Cost of winning customers, payback about 25 months (S4, asterisk)
- **Crucial figures missing:** None. A second valuation method is missing Full test: yes
- **Does the evidence support it?** Yes. Growing, profitable and well funded, but the price is far above the only usable valuation, so conditions fit.
- **Rule problems:** E6 counts new shares sold in the offer itself, so nearly every public offer gets a High finding.

## 20. CoreWeave (offer price)

**Don't invest.** High findings in two or more families: pass

- **Figures:** Burn US$496m a month. Free cash 1,252m is less than prepaid customer money. L2 0.6x, L16 0.6x, L17 about 0.6x, L4 5.9x, L8 above 190%. Microsoft 62% of sales. Audit by Deloitte unmodified.
- **High:** Cash; Interest cover; Debt load; Short-term cash; Use of capital
- **Warnings:** Customer concentration (S5, asterisk), lease commitments (S6, asterisk)
- **Crucial figures missing:** None. Only one valuation method usable Full test: yes
- **Does the evidence support it?** Yes. It depends on new outside money all the time, and its operating profit doesn't cover interest.
- **Rule problems:** S1 and L17 are High for fast expansion even if spending is tied to signed contracts and could be slowed.

## 21. StubHub (offer at US$23.50)

**Don't invest.** High findings in two or more families: pass

- **Figures:** Last 12 months EBIT US$137m against about 177m interest, 0.8x. Debt 1,834m, 11.4x EBITDA. ROIC about 3% against WACC 8.4%. Second quarter 2025 sales down 2.9%. DCF US$18.3 against 23.50. Audit by PwC unmodified.
- **High:** Interest cover; Debt load; Use of capital; Recent events
- **Warnings:** S9 and E7 (both asterisk)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. Weak interest cover, heavy debt, falling sales, open legal action by an attorney general and a price above both valuations.
- **Rule problems:** The rules don't say how to treat cash flow that includes money owed to users.

## 22. Boeing 6.528% US dollar senior bond due 2034

**Sell.** High findings in two or more families: avoid

- **Figures:** Spread about 1.9 points, B1 about 14x. Rating BBB- and Baa3. EBITDA US$1.1bn against interest US$2.4bn. L16 minus 0.3x. L17 about 5x to 6x with the new notes and lines. Equity minus US$17.0bn. B5 shows no distress. Audit unmodified.
- **High:** Credit (payer's ratios); Recent events (open FAA and other government investigations)
- **Warnings:** None in the bond's families. Risks: Moody's cut to Baa3 and negative outlooks
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. Weak earnings and negative equity support caution. But the bond is investment grade, cash cover is about 5x and the spread is 14 times the expected loss. Hold fits better for a holder to maturity.
- **Rule problems:** A2.2, two High families, gives Sell although B1, L17 and rating are Healthy. A2.6 row order would give Hold if the reported Justice Department criminal case counts as High and not confirmed, because that row comes first.

## 23. Carvana 10.250% US dollar senior bond due 2030

**Sell.** Core test fails: the payer fails both L16 and L17

- **Figures:** EBITDA minus US$380m, interest US$210m. L16 minus 2.4x. L17 about 0.6x with ADESA money left out, about 1.0x to 1.1x if counted. Spread about 7.2 points, so B5 isn't High. Moody's Caa2 on the notes. Equity US$52m. Debt US$9.2bn after the deal. Audit unmodified.
- **High:** Credit (B2 and payer's ratios); Recent events (rating cut)
- **Warnings:** None
- **Crucial figures missing:** B1 not found, because the rules give no default rate for CCC and below. B5 and the core test are found and already give the bad decision Full test: yes
- **Does the evidence support it?** Yes. The company burns cash, equity is almost gone, debt due in 12 months exceeds free cash, and the notes are rated deep below investment grade.
- **Rule problems:** L17 doesn't say how to treat a signed acquisition paid with the new money, and this decides whether L17 passes. B1 has no figure for the riskiest ratings.

## 24. iShares Core Hang Seng Index ETF (3115)

**Buy.** None of the above: progress

- **Figures:** F1 -0.09 pts over 1 year. F2 0.0% on 29 December 2026. F3 7.17%. F4 0.09% against 0.06% for the cheapest similar fund. F5 HK$2,340m. All Healthy.
- **High:** None
- **Warnings:** None
- **Crucial figures missing:** None. The auditor's report wasn't in the documents Full test: yes
- **Does the evidence support it?** Yes. It follows the index closely at almost the lowest cost and is authorised by the SFC.
- **Rule problems:** A2.5 doesn't say if legal action against the manager's parent counts. If the US states' lawsuit against BlackRock Inc. did, the result would be Hold.

## 25. JPMorgan Pacific Technology Fund

**Hold.** Crucial figure F6 not found: Hold at best (A8.2, C5)

- **Figures:** F6 not found: 5-year fund return 23.9%, but the index has existed for the fund only since January 2022. Over those 59 months the fund is about 9.5 pts ahead. F3 6.9%. F4 1.63% against a median of 1.80%. F5 US$1,582m.
- **High:** None
- **Warnings:** None
- **Crucial figures missing:** F6, five-year return against the index Full test: yes
- **Does the evidence support it?** Doubtful. The fund beat its index over 1 year, 3 years and 59 of 60 months. Hold comes only from one missing month.
- **Rule problems:** A8.2 (F6) has no answer for a benchmark younger than five years.

## 26. Franklin Technology Fund

**Hold.** Any High finding: progress only with conditions

- **Figures:** F6: +34.34% against +93.27% over five years, about -59 pts, High. F3 8.51%. F4 1.80%, equal to the median. F5 US$13.71bn. Audit by PwC unmodified.
- **High:** Performance (F6)
- **Warnings:** None
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Yes. It trailed its indices over 1, 3 and 5 years, so new money isn't justified.
- **Rule problems:** Hold is mild for a 59-point gap. A2.5 doesn't say if a sister company's SEC settlement counts. If it did, the result would be Sell.

## 27. China Construction Bank (Asia), 3-month deposit

**Deposit with conditions.** Deposit above the protection limit: progress only with conditions

- **Figures:** HK$1,000,000, of which HK$200,000 (20%) is above the HK$800,000 limit. Rate 3.00% against a median of about 3.0%. Interest about HK$7,400. CET1 21.31% in March 2026.
- **High:** None
- **Warnings:** Protection (C2)
- **Crucial figures missing:** None. The rate comes from a comparison site, not from the bank Full test: yes
- **Does the evidence support it?** Yes. Normal rate and strong capital. Splitting the deposit removes the uncovered part.
- **Rule problems:** The rules don't say what to do when a bank doesn't publish its own rate.

## 28. ChinaAMC Digital Gold ETF (3418)

**Buy.** None of the above: progress

- **Figures:** G1 about 0.1% on 31 December 2026, estimated NAV. G2 0 pts, 5% target. G3 1.45x at US$3,572. Yearly charge 0.65% against about 0.40% for larger gold ETFs. Size US$15.76m, and it can be closed below US$10m.
- **High:** None
- **Warnings:** None in the gold table. G3 is just below its 1.5x Warning line
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. Gold at a 5% weight is supported, but this product is tiny, close to its closing level and dearer than larger gold ETFs.
- **Rule problems:** A2.6 and A9 don't say if fund checks apply to a gold ETF. With them F5 would be High and the result Hold.

## 29. Apollo Debt Solutions BDC

**Don't invest.** High findings in two or more families: avoid

- **Figures:** Net return since launch 7.95% a year, Class I. A1 three months or less. A3 89% of NAV in November 2026, 97% in September. Holders asked to sell 13.3% of shares, the fund paid 5%. Loans not paying 0.5% at fair value. Audit by Deloitte unmodified.
- **High:** Borrowing (A3); Recent events (limits on withdrawals)
- **Warnings:** None
- **Crucial figures missing:** None. The Hong Kong licence was seen only in an unofficial directory Full test: yes
- **Does the evidence support it?** Doubtful. The withdrawal queue is a real reason to wait. Returns are positive, few loans have failed and this borrowing is normal for the fund type.
- **Rule problems:** A3 applies the SFC's 30% line for listed funds to US private credit funds, so nearly all are High. Withdrawal limits set in the terms count like an emergency stop.

## 30. Spring REIT (1426)

**Invest with conditions.** Any High finding: progress only with conditions

- **Figures:** A2 discount 74.5% (HK$1.04 against 4.08), High. A3 39.4%. A1 six months, Warning. L16 about 1.6x, L17 about 1.5x. First-half distribution down 47% on a year before. Main loans due September 2028. Audit by PwC unmodified.
- **High:** Valuation (A2)
- **Warnings:** Valuation (A1)
- **Crucial figures missing:** None Full test: yes
- **Does the evidence support it?** Doubtful. Debt is covered and due in 2028. But payouts, rents and values are falling, and a 32% one-day fall on 2 November 2026 has no explanation.
- **Rule problems:** No rule covers falling distributions, a property yield below the loan cost, or a sudden unexplained price fall.
