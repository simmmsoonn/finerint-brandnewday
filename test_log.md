# Test log: finance rules

## Round 1, part A: sources (29 December 2026)

**Method.** All 146 links in A15 were opened. The key numbers and rule limits were then searched for in the source text. This confirms the main claims. It isn't a full read of every source. Blocked pages were checked through another professional source or a search extract.

**Links:** 98 opened with readable text, 48 didn't on the first try. One was dead (404).

### Results by topic

| Topic | Result | How it was checked |
|---|---|---|
| Bank lending rules (CR-G-2, loan classes, 25% limit, connected lending) | Holds | HKMA documents |
| Base Rate 4.5%, deposit protection HK$800,000, bank averages | Holds, current | HKMA and Deposit Protection Board pages |
| Bank liquidity and capital minimums | Holds | HKMA pages, law firm summary |
| Insurer minimums (100%, and 50% lower floor) | Holds | Law firm pages. The regulator's page is blocked |
| Trading costs, takeover 30% and 2%, 5% disclosure in 3 business days | Holds | SFC documents, broker fee page |
| Fund, virtual asset and AI rules | Holds | SFC documents |
| Listing Rules | Holds, except the items below | Law firm and professional pages. Charltons' pages didn't open, so some checks are search extracts |
| S&P levels, including the draft and its 15 January 2027 deadline | Holds | S&P draft read. Deadline from a search extract |
| ECB 4.0x and 6.0x | Holds | Cleary Gottlieb summary |
| Test case figures (GDS, New World, CLP, HSBC, Credit Suisse, ZhongAn, AIA, BOC, Evergrande, Yucaipa) | Main figures match | Company filings, or search extracts for Credit Suisse and Evergrande |

### Corrected in the finance reference

| Where | Problem | Now |
|---|---|---|
| A25 | Dead link | Removed. The other source supports both levels |
| A13.8, Tracker Fund | Largest holding was 8.17% | 7.19% from the fund's factsheet. Still Healthy |
| A11.10 | Reform proposal left out an exception | 25% stays for financial help and investment deals |
| A18, A35, A87 | Source blocked, or without the figure | Better source added |

### Not confirmed, or weakly supported

| Item | Issue | Effect |
|---|---|---|
| Rule 13.24A [A34] | Still one company announcement | Keep "to confirm" |
| S4, CAC payback [A48] | The source is a blog, and the other sources found are mostly vendor blogs giving 8 to 36 months | Judgement, not a standard |
| F5, US$50m fund size [A50] | The article says "$50 million" without naming the currency. Search extracts on US funds give the same figure | Better source needed |
| S&P interest cover [A43], S&P 2009 table [A39], Morgan Stanley [A62] | Pages blocked or unreadable. S&P's draft supports the outer limits of L3 and L13 | Read by hand, or drop |
| New World bond yield 12.6% [A91] | iFAST page is empty. A search extract supports the 75.5 price, and others give yields of 11% to 15% | Test value stays unconfirmed |
| WeWork cash use and founder leases [A89] | Not found in the part of the S-1 that was read | Recheck before using in a demo |
| Gold price [A94] | Changes daily, so 28 December can't be reproduced | Save a copy of prices in future tests |

### Closed on 29 December 2026, before the instrument tests

- S4 now has an asterisk. F5 has a better source [A98]. A4.8 has the lower A+H free float test.
- Tencent: diluted shares corrected to 9.610 billion, 2021 free cash flow confirmed at RMB 108.1 billion. Value HK$266, decision still Hold.
- Frozen copy: `finance_reference_FROZEN_final_2026-12-29.md`, SHA-256 `65b5e3b0a541ac907cd9d78ce8da7f78b20aa44174c591dd376caa954d1c9bd6`.

## Round 1, part B: instrument tests

Round 1 finished on 29 December 2026: 38 entities, all with one decision. The rules were then changed (version 2), and all 38 cases were run again at the end of this file. Order: lender, equity, banks and insurers, start-ups, bonds, funds, cash, gold, alternatives.

**Every test must end with one decision from A2.7.** A test without one counts as a failed test.

| Entity | Test date | Key ratios | News | Step (A2.4 or A2.6) | Decision (A2.7) | What would change it | What happened next |
|---|---|---|---|---|---|---|---|
| **Country Garden** | 14 Apr 2023 | L16 -0.49x, L17 0.69x, L1 -0.08x, L9 82% | Moody's cut it below investment grade in June 2022 and again to Ba3 in November 2022: High, confirmed | Core test fails: do not progress | **No lend** | Operating cash that covers interest, and enough free cash for 12 months | Missed coupons in August 2023, failure to pay declared in October 2023 |
| **Cathay Pacific** | 8 Apr 2020 | L16 1.55x, L17 0.99x (0.83x without bank lines), L1 0.21x, L8 131% | Capacity cut to about 3%, large first-half loss expected by the company | Only one core ratio below 1.00x: send with conditions | **Lend with conditions** | New equity or a signed refinancing | HK$39 billion recapitalisation in mid-2020. Lost HK$21.6 billion in 2020 |
| **Sun Hung Kai Properties** | 5 Sep 2025 | L16 4.49x, L17 1.04x, L1 1.07x, L8 15%. Downside L17 0.84x | Moody's A1, outlook raised to stable in June 2025 | Downside case fails: send with conditions | **Lend with conditions** | Proof of its undrawn committed lines, which it calls substantial but doesn't quantify | S&P raised its outlook to stable, 15 Sep 2025 |
| **MTR** | 7 Mar 2025 | L16 6.10x, L17 1.17x (0.83x without bank lines), L1 0.90x, L3 1.8x | No relevant event found | L1 below 1.00x and L17 just misses the 1.20x exception: send with conditions | **Lend with conditions** | L17 of 1.20x or more | Raised US$3 billion of bonds in March and US$3 billion of perpetuals in June 2025, S&P AA+ affirmed |
| **Techtronic** | 28 Mar 2024, HK$106.10 | E1 2.15x, E9 +4.8 pts, L17 3.28x (0.86x without bank lines). DCF value below zero. Peers HK$137.5 | Second short-seller report, June 2023, says it defrauded Home Depot. Company denied it: High, not confirmed | High news event not confirmed: hold for information | **Hold** | A finding on the fraud claim | HK$94.95 on 28 Mar 2025, -10.5% |
| **Budweiser APAC** | 28 Mar 2024, HK$11.52 | DCF HK$17.0, 23.6% a year against 8.6% required. Peers: EV/EBITDA HK$13.7, P/E HK$10.8. E4 1.21x | Profit down 6.7%, share price fell 6.63% on 29 Feb 2024: Medium | Methods disagree: watch | **Hold** | Both peer multiples above the price | HK$9.49, -17.6% |
| **Xinyi Solar** | 28 Mar 2024, HK$6.06 | Free cash flow negative in 2021, 2022 and 2023. E5 -1.97x, L17 0.56x (0.40x without bank lines). Peers HK$4.5 (P/E) and HK$3.2 (EV/EBITDA) | Profit up 9.6%, shares up 24.28% on 29 Feb 2024. No High event found | Two critical questions open (value under two methods, share pledges), so confidence is Low: hold for information | **Hold** | A usable second method | HK$3.12, -48.5% |
| **Pop Mart** | 28 Mar 2024, HK$28.75 | DCF HK$16.8, -5.6% a year against 12.9% required. Peers HK$22.0 (P/E) and HK$19.9 (EV/EBITDA). E1 1.83x, E9 +22.9 pts | Record profit, overseas sales up 135%, management expects at least 30% growth. No High event found | Return below 0%: do not progress | **Sell** | A price below about HK$24 gives Hold | HK$153.20, +433% |

### Lender: inputs (millions, from each company's own website)

| | Country Garden 2022, RMB | Cathay 2019, HK$ | Sun Hung Kai June 2025, HK$ | MTR 2024, HK$ |
|---|---|---|---|---|
| EBITDA used | 8,708 | 17,549 | 29,893 | 27,064 |
| Interest, including capitalised | 17,305 | 3,277 | 4,751 | 3,237 |
| Cash tax | 14,942 (tax charge, estimate) | 285 | 4,730 | 1,190 |
| Maintenance capex (estimate) | 2,266 | 12,171 | 3,815 | 6,144 |
| Total capex | 2,445 | 12,171 | 9,331 | 33,800 (company guidance) |
| Debt due in 12 months, with leases | 93,798 | 20,752 | 15,193 | 18,646 |
| Free cash | 82,066 | 14,722 | 16,798 | 27,886 |
| Undrawn lines | Not found | 5,289 | Not given | 20,915 |
| Dividends | 0 | 1,496 | 11,346 | 8,420 |

### Lender: stress results (L16 / L17)

| | Base | Downside | Severe |
|---|---|---|---|
| **Country Garden** | -0.49x / 0.69x | -0.51x / 0.66x | -0.51x / 0.64x |
| **Cathay Pacific** | 1.55x / 0.99x | 0.41x / 0.87x | -0.24x / 0.78x |
| **Sun Hung Kai** | 4.49x / 1.04x | 2.63x / 0.84x | 1.57x / 0.68x |
| **MTR** | 6.10x / 1.17x | 3.58x / 1.07x | 2.15x / 0.99x |

The rate rise is applied to all debt except leases, which is cautious. The loss of the largest customer was not modelled.

### Lender: problems found (nothing changed yet)

| # | Type | Problem | Evidence | Possible fix, for approval |
|---|---|---|---|---|
| **1** | Gap | The rules don't say if capitalised interest counts | Country Garden capitalised all RMB 17,305 million, so its accounts show no interest cost and L2, L13 and L16 can't be read | Always use interest before capitalisation |
| **2** | Gap | "Unrestricted cash" doesn't mention buyers' pre-sale deposits | About RMB 46.2 billion sat inside cash at June 2022. If it is counted as free, L17 is 1.07x and the decision becomes Lend with conditions | Exclude pre-sale deposits for developers |
| **3** | Gap | The rules don't say if inventory write-downs are added back to EBITDA | Adding back Country Garden's write-downs gives L16 1.02x and Lend with conditions | Don't add them back for the decision. Show both |
| **4** | Poor judgement | Last year's accounts drive the base case after the business has stopped | Cathay's 2019 EBITDA was used while it flew about 3% of its flights. With zero EBITDA, L16 is negative and L17 is 0.53x: No lend. Under A2.5 this news is only Medium | If a confirmed event makes last year unrepeatable, use a forecast base case |
| **5** | Poor judgement | Strong borrowers can't reach "Lend" | Sun Hung Kai (A1) and MTR (AA+) get the same decision as Cathay in April 2020 | Look again at how L1 and L17 treat refinancing, growth capex and dividends that can be delayed |
| **6** | Gap | Property profit in EBITDA isn't always cash | MTR booked HK$12,185 million of Hong Kong property profit but received HK$3,007 million. Without that profit L17 is 0.97x | Count cash received, not profit booked |

### Lender: limits of these tests

- Country Garden's full 2022 accounts were not found on its own site. The figures are the 2022 comparatives in its 2023 results, published in January 2025. Revenue, gross profit, total debt, short-term debt and total cash match its March 2023 presentation. Operating profit isn't in that presentation, so it couldn't be checked for later changes.
- The RMB 46.2 billion of deposits is the June 2022 figure, used as an estimate for December 2022.
- The news check was short and in English only. The rule asks for Chinese as well.
- Loan purpose and approval (critical questions 1 and 2) don't exist in a past case, so they were taken as answered.
- **Not tested:** L10, L12, L14 and the trend flag.

**Sources:** [Country Garden 2023 results](https://www.countrygarden.com.cn/upload/file/2025-01-14/046c0c5a-7685-4b76-bd66-2364ca36a516.pdf), [2022 presentation](https://www.countrygarden.com.cn/upload/file/2023-03-30/1a35dd53-bff0-4bf7-bab3-c1e060e55c4b.pdf), [June 2022 interim](https://www.countrygarden.com.cn/upload/file/2022-08-30/53912e47-5d31-47c5-ba7a-ab5b17de160b.pdf), [Moody's page](https://www.moodys.com/credit-ratings/Country-Garden-Holdings-Company-Limited-credit-rating-820537613?lang=en&cy=centraleur), [default, Bloomberg](https://www.bloomberg.com/news/articles/2023-10-26/country-garden-s-missed-bond-payment-triggers-cds-payout), [Cathay 2019 report](https://www.cathaypacific.com/content/dam/cx/about-us/investor-relations/interim-annual-reports/en/annual_report_2019_eng.pdf), [3% of flights](https://www.businesstraveller.com/business-travel/2020/04/03/cathay-pacific-to-operate-3-per-cent-of-its-services-in-april-amid-coronavirus-crisis/), [2020 loss](https://internationalfinance.com/aviation/cathay-pacific-posts-hk-loss/), [Cathay recapitalisation](https://aviationnews-online.com/public/article/cathay-pacific-announces-deep-losses-for-2020), [Sun Hung Kai 2024/25 report](https://www.shkp.com/Content/Uploads/FinReports/SHKPAR_EN_2024_25.pdf), [Moody's on Sun Hung Kai](https://cbonds.com/news/3465713/), [MTR 2024 report](https://www.mtr.com.hk/archive/corporate/en/investor/annual2024/EMTRAR24.pdf), [MTR bonds](https://www.ifre.com/ifr-asia-awards/2347539/investment-grade-bond-mtr-corporations-us3bn-hybrid), [MTR rating](https://cbonds.com/news/3599923/). Rating and news items were read as search extracts.

### Equity: inputs (millions)

| | Techtronic, US$ | Budweiser APAC, US$ | Xinyi Solar, HK$ | Pop Mart, RMB |
|---|---|---|---|---|
| Free cash flow 2023 / 2022 / 2021 | 1,167 / 175 / -1,221 | 1,236 / 1,033 / 1,241 | -3,806 / -618 / -1,319 | 1,129 / 219 / 204 |
| Starting cash flow | 40 (3-year average) | 1,236 (latest) | Can't be used | 517 (3-year average) |
| Revenue growth 2023 | 3.6% | 5.8% | 29.6% | 36.5% |
| Net cash, without leases | -1,001 | 2,959 | -7,681 | 5,948 |
| Diluted shares | 1,836 | 13,272 | 8,904 | 1,341 |
| Beta, 5 years weekly against the Hang Seng | 0.94 | 0.80 | 0.91 | 1.89 (from Dec 2020) |
| Risk-free rate | 4.20% | 4.20% | 4.20% | 2.30% |
| Equity risk premium | 5.48% | 5.48% | 5.48% | 5.63% |
| Cost of equity / discount rate | 9.3% / 8.9% | 8.6% / 8.6% | 9.2% / 8.3% | 12.9% / 12.9% |
| EBITDA | 1,768 | 2,023 | 7,718 | 1,899 |

### Equity: ratio levels

| | Techtronic | Budweiser APAC | Xinyi Solar | Pop Mart |
|---|---|---|---|---|
| **E1** cash quality | 2.15x | 2.06x | 1.23x | 1.83x |
| **E2** receivables gap | 6.9 pts | 2.7 pts | -15.0 pts | 28.9 pts, High\*, capped at Warning |
| **E4** dividend cover | 2.15x | 1.21x, Warning | 2.09x | 2.87x |
| **E5** cash dividend cover | 2.67x | 2.47x | -1.97x, **High** | 9.28x |
| **E6** dilution | 0.0% | -0.1% | 0.1% | -3.7% |
| **E7** goodwill | 11% | 59%, High\*, capped at Warning | None listed | 0% |
| **E9** ROIC gap | +4.8 pts | +1.6 pts | +3.3 pts | +22.9 pts |
| **L2** interest cover | 9.1x | 25.8x | 15.4x | 38.1x |
| **L3** net leverage | 1.1x | Net cash | 1.1x | Net cash |
| **L17** 12-month cash cover, with lines | 3.28x | 3.30x | 0.56x, **High** | 8.15x |
| **L6** current ratio | 1.49x | 0.92x, High\*, capped at Warning | 1.15x, Warning | 4.43x |

E3 is 1.3% for Techtronic. It wasn't worked out for the others. E8 is "not found" for all four.

### Equity: valuation detail

| | Techtronic | Budweiser APAC | Pop Mart |
|---|---|---|---|
| Bear / bull value, HK$ | Below zero / below zero | 14.0 / 20.4 | 14.7 / 19.1 |
| Yearly return, rate 1 pt lower / higher | Not meaningful | 30.1% / 18.7% | -3.3% / -7.5% |
| Yearly return at a 10% rate | Not meaningful | 16.9% | 2.5% |
| Growth the price needs / actual | 108% / 3.6% | -4.3% / 5.8% | 56.3% / 36.5% |
| Using latest-year cash flow instead | HK$85.0, 1.5% a year | Same as main result | HK$31.9, 16.8% a year |

**Peers, fixed before their figures were fetched** (median, latest year published by the test date): Techtronic against Stanley Black & Decker, Makita, Snap-on, Chervon, Husqvarna. Budweiser APAC against China Resources Beer, Tsingtao, Heineken, Carlsberg, AB InBev. Xinyi Solar against Flat Glass, Xinyi Glass, GCL Technology, First Solar, Canadian Solar, JinkoSolar. Pop Mart against Mattel, Hasbro, Sanrio, Bandai Namco, Miniso.

### Equity: problems found (nothing changed yet)

| # | Type | Problem | Evidence | Possible fix, for approval |
|---|---|---|---|---|
| **7** | Poor judgement | The 3-year average can break the DCF for a sound company | One stock build-up in 2021 makes Techtronic worth less than zero, although it earned US$976 million. Without the news event, this alone would give Sell | Remove working capital swings from the starting cash flow, or don't use the recipe if the value is below zero |
| **8** | Poor judgement | The same average is harsh on fast growers | Pop Mart: Sell with the average, but HK$31.9 with 2023 cash flow, which would disagree with its peers and give Hold | Test a rule that treats steady growth differently from a one-off jump |
| **9** | Gap | No standard source for beta, risk-free rate or risk premium | Pop Mart is Sell at 12.9% and Hold at 10%. Earlier tests used a flat 10% | Fix one source and one beta method |
| **10** | Gap | The rules don't say if P/E and EV/EBITDA are one method or two | Counted as one here. If they are two, Xinyi Solar's value is below its price on both and it becomes Sell | Decide which |
| **11** | Poor judgement | A company with clear cash trouble gets only Hold | Xinyi Solar had High findings in two families, negative cash flow for three years and no usable DCF | Give a rule for companies whose recipe can't be used |
| **12** | Gap | It isn't clear if a short seller's claim counts as a High event | The source table says "a claim to test". The event table says "fraud claim with evidence". Techtronic is Hold if it counts, Sell if it doesn't | State it, with a time limit for unresolved claims |
| **13** | Gap | Peer medians mislead when peers' profits have collapsed | Techtronic's median is 19.3x because Stanley and Chervon had weak years (Chervon 134x). Only 3 of 5 had a positive P/E | Leave out peers with collapsed profit, or use a mid-cycle figure |
| **14** | Gap | "The downside case fails" isn't defined for equity | Budweiser's bear case returns 15.7% a year, but no line says what a fail is | Define it |

### Equity: limits of these tests

- **What happened next is price only**, without dividends. One year is short, and Pop Mart's 2024 revenue grew 107%, far above the 30% management expected.
- **Report dates:** Xinyi Solar's annual report came out on 30 April 2024, after the test date. Its results were announced on 28 February 2024. Pop Mart's annual report was also used for its accounts. Its results came out on 20 March 2024. Details found only in the full reports may not have been public yet.
- **Peer figures and share prices are from Yahoo Finance**, not checked against each company's accounts. US peers weren't adjusted for operating leases, as A2.1 asks.
- **Associates** were left out of all values. The second result with them was not run.
- **Bank lines:** Techtronic's US$5,775 million and Xinyi Solar's HK$3,105 million aren't described as committed. Both were counted, as A2.1 says.
- **Lease interest** for Techtronic in 2022 and 2021 wasn't separated, so those two cash flows are slightly high.
- **News:** searched in English and Chinese, mostly read as search extracts. The forced-labour claims about Milwaukee Tool gloves (May 2023) were denied by the company and didn't change the step.
- **Not tested:** L11, L14, L15, and the trend flag, except for Xinyi Solar, where L5 without lines fell from 1.21x to 0.40x and L2 from 26.8x to 15.4x (both Warning\*).

**Sources:** [Techtronic 2023 report](https://www.ttigroup.com/documents/annual-report-2023/), [Techtronic 2021 cash flow](https://www.ttigroup.com/documents/annual-report-2021/assets/files/cashflow-e.pdf), [Budweiser APAC 2023 report](https://www.budweiserapac.com/uploadfiles/2024/03/20240322162333607.pdf), [2021 report](https://www.budweiserapac.com/uploadfiles/2022/04/20220426113508570.pdf), [Xinyi Solar 2023 report](https://www.xinyisolar.com/uploadfiles/2024/04/20240430213108456.pdf), [2022 report](https://www.xinyisolar.com/uploadfiles/2023/06/20230619181136348.pdf), [Pop Mart 2023 report](https://prod-out-res.popmart.com/cms/ANNUAL_REPORT_2023_dc491a5410.pdf), [2022 report](https://prod-out-res.popmart.com/cms/ANNUAL_REPORT_2022_e5c3886181.pdf), [US 10-year yield](https://fred.stlouisfed.org/series/DGS10), [China 10-year yield](https://yield.chinabond.com.cn/), [risk premiums, January 2024](https://pages.stern.nyu.edu/~adamodar/pc/archives/ctryprem23.xlsx), [Techtronic short-seller claim and denial](https://finance.sina.com.cn/stock/hkstock/ggscyd/2023-06-06/doc-imywkaxc4466767.shtml), [glove claims](https://wisconsinwatch.org/2023/05/milwaukee-tool-gloves-chinese-prisoners/), [Budweiser results day](https://finance.sina.com.cn/roll/2024-03-01/doc-inakuiew4693061.shtml), [Xinyi Solar results day](https://www.finet.hk/newscenter/news_content/65e061afbde0b37037601b51), [Pop Mart results](https://www.thepaper.cn/newsDetail_forward_26758288).

### Fixed before looking at figures: the remaining round 1 tests (29 December 2026)

| Instrument | Entity and test date |
|---|---|
| **Banks** | Silicon Valley Bank 27 Feb 2023, Hang Seng Bank 28 Feb 2025, Standard Chartered 28 Feb 2025 |
| **Insurers** | Root 1 Mar 2022, PICC P&C 31 Mar 2025, Prudential 31 Mar 2025 |
| **Start-ups** | Missfresh 24 Jun 2021, Futu 7 Mar 2019, Prenetics 17 May 2022, GigaCloud 17 Aug 2022 |
| **Bonds** | Country Garden US dollar bond 14 Apr 2023, MTR US dollar bond March 2025, Hong Kong government bond, Standard Chartered perpetual 28 Feb 2025 |
| **Funds** (latest factsheet) | CSOP Hang Seng TECH ETF (3033), ABF Hong Kong Bond ETF (2819), Value Partners Classic Fund, CSOP 2x Hang Seng TECH (7226) |
| **Cash** (December 2026) | ZA Bank, HSBC Hong Kong, an offshore deposit, CSOP HKD money market ETF (3053) |
| **Gold** (December 2026) | SPDR Gold (2840), Bank of China paper gold, Hang Seng Bank gold bar, Chow Tai Fook gold |
| **Alternatives** | One strong and one weak private equity fund held by CalPERS, China Merchants China Direct (0133), bitcoin through a licensed Hong Kong product |

**Assumed buyer:** cash is HK$1,000,000 needed in three months. Gold is a first HK$100,000 purchase in a HK$2,000,000 portfolio with a 5% target weight. Alternatives buyer holds HK$10 million. Banks and insurers are judged with the lender goal first.

### Remaining instruments: results (29 December 2026)

A star (\*) means the level has no benchmark, so A2.2 caps it at Warning.

| Entity | Test date | Key ratios | News | Step (A2.4 or A2.6) | Decision (A2.7) | What would change it | What happened next |
|---|---|---|---|---|---|---|---|
| **Silicon Valley Bank** (lender goal) | 27 Feb 2023 | K1 12.05% against 7.0% required. K4 0.18%. K5 58.3% (Warning). K7 deposits -2.1% in the quarter. K2 and K3 don't apply to it | No confirmed event found before the date | No High finding: send to approver | **Lend** | K7 High | Failed on 10 Mar 2023, 11 days later |
| **Hang Seng Bank** (lender goal) | 28 Feb 2025 | K1 17.7%, K2 335.2%, K5 36.6%, ROE 11.3%. K4 6.12%, up from 2.83% (Warning\*). K3 not found | Jump in impaired property loans, 19 Feb 2025: Medium | No High finding: send to approver | **Lend** | K4 counted as High | Impaired loans 6.69% by June 2025 |
| **Standard Chartered** (lender goal) | 28 Feb 2025 | K1 14.2% against 10.5%. K2 138%, K3 135%. K4 2.17% (Warning). K5 64.0% reported (High), 59.4% underlying | No February 2025 event found | One High (K5): send with conditions | **Lend with conditions** | Using underlying K5 gives Lend | No default |
| **Root** (lender goal) | 1 Mar 2022 | N2 about 200% / 196% / 268% for 2019 to 2021 (our estimate). ROE -66%. N1 not published as a ratio, only "above" its thresholds | 330 job cuts and a US$300 million BlackRock loan, Jan 2022: Medium | One High family: send with conditions | **Lend with conditions** | N1 below its minimum | Kept operating. Shares fell about 81% in a year, then recovered |
| **PICC P&C** (lender goal) | 31 Mar 2025 | N1 232.6%, N2 98.8% (97.8%, 97.6%), ROE 13.0% against about 7.4% | No High event found | Send to approver | **Lend** | N2 above 100% | Not checked |
| **Prudential** (lender goal) | 31 Mar 2025 | N1 280% shareholder, 203% total. ROE 13.7% against about 9.6%. New business profit -2%, or +11% at constant currency | No High event found | Send to approver | **Lend** | N1 below 150% | Not checked |
| **Missfresh** | 24 Jun 2021 | S1 9.4 months at most (Warning). S2 13.0x. Loses RMB 5.9 per order after fulfilment (M4 High) | Losses every year since 2018. No High event found before the date | High findings: progress only if conditions are met | **Invest with conditions** | Positive M4 | Shares down about 98% in a year, on the edge of delisting |
| **Futu** | 7 Mar 2019 | Profit HK$138.5 million. S1 not meaningful, but only because operating cash includes clients' money. Over 97% of paying clients stay each quarter | No mainland brokerage licence, disclosed in its prospectus: Medium | No High finding: progress | **Invest** | Loss of licence | US$15.32 to US$10.50 after one year, US$159.49 after two |
| **Prenetics** | 17 May 2022 | Made US$4.9 million of cash after capex, so S1 is not meaningful. S5 14%. Much of its revenue was COVID testing | Merger approved and closing. No High event found | No High finding: progress | **Invest** | A check on one-off revenue | Shares down about 84% in a year |
| **GigaCloud** | 17 Aug 2022 | Made US$6.7 million of cash after capex. Profit US$29.3 million. No customer above 10% | No High event found | No High finding: progress | **Invest** | S1 or S5 worsening | US$19.30 on 22 Aug 2022, US$12.09 a year later, US$63.19 now |
| **Country Garden US dollar bond** | 14 Apr 2023 | Issuer L16 -0.49x and L17 0.69x. B2 Ba3 (Warning). B1 and B5 not available | See the lender test | Core test fails: avoid | **Sell** | L16 or L17 above 1.00x | Missed coupons in Aug 2023, then defaulted |
| **MTR 10-year US dollar bond, 4.875%** | 25 Mar 2025 | Yield 4.888%, spread 0.58 pts, duration 7.8, AA+. L16 6.10x, L17 1.17x. B1 can't be calculated | See the lender test | Core test can't be calculated: hold for information | **Hold** | A default rate and loss rate | No default |
| **Hong Kong government 10-year bond, 3.17%** | 21 Oct 2026 tender | Price 93.06, yield 4.164%, duration about 7.5. No spread, so B1 has no meaning | No event found | Core test can't be calculated: hold for information | **Hold** | A rule for government bonds | Too recent |
| **Standard Chartered perpetual, 7.625%** | 28 Feb 2025 | Spread 3.1 pts at issue. Ba1 / BB- / BBB-. Turns into shares if CET1 falls below 7.0% (it was 14.2%). Interest can be cancelled for good | As the bank above | Core test can't be calculated: hold for information | **Hold** | As MTR | No missed payment found |
| **CSOP Hang Seng TECH (3033)** | 30 Oct 2026 factsheet | F1 -0.62 pts (Warning). F2 +0.3%. F3 9.2%. F4 +0.52 pts (Warning\*). F5 HK$55.0bn | No event found | No High finding: progress | **Buy** | F4 counted as High | Too recent |
| **ABF Hong Kong Bond (2819)** | 30 Nov 2026 factsheet | F2 -0.3%. F3 11.1% in one government bond (Warning). F5 HK$2.66bn. F1 not found | No event found | Progress | **Buy** | F1 beyond 1 pt | Too recent |
| **Value Partners Classic (C units)** | 30 Nov 2026 factsheet | F3 9.9%. F5 US$950.5 million. F1 doesn't fit an active fund. Five years: +1.4%, index +35.4% | No event found | Progress | **Buy** | A check on active funds | Too recent |
| **CSOP 2x Hang Seng TECH (7226)** | 30 Oct 2026 factsheet | One year -65.0%, index -36.4%, so F1 -28.5 pts (Warning\*). F2 0.0%. F3 17.8% in a cash fund (Warning). F5 HK$9.84bn | The factsheet says it isn't meant to be held longer than one day | Progress | **Buy** | A rule for leveraged products | Too recent |
| **ZA Bank, 3 months** | 14 Dec 2026 | 0.51%, or about HK$1,272. C2 20% above the limit (Warning) | No event found | Progress | **Deposit** | Full protection required | Too recent |
| **HSBC Hong Kong, 3 months** | December 2026 | 3.295%, or about HK$8,215. C1 in line. C2 20% above the limit (Warning) | No event found | Progress | **Deposit** | Full protection required | Too recent |
| **HSBC Malaysia, HKD deposit, 3 months** (offshore) | Rate page of 12 Aug 2026 | 2.20%. Not covered by Hong Kong's protection | No event found | Progress | **Deposit** | Full protection required | Too recent |
| **CSOP HKD Money Market (3053)** | 30 Oct 2026 factsheet | One-year return 2.40%. Average duration 40.3 days. Not a protected deposit. Daily and weekly liquid share not found | No event found | Progress | **Deposit** | Full protection required | Too recent |
| **SPDR Gold (2840)** | 29 Dec 2026 | G1 about +0.7%. Yearly cost 0.40%. G2 0 pts. G3 1.47x. Named custodians hold allocated gold | No event found | Progress | **Buy** | G3 at 2.0x | Too recent |
| **Bank of China paper gold** | 29 Dec 2026 | G1 +0.1%, buy-sell gap 0.2%. G3 1.47x. Account terms not found | No event found | Progress | **Buy** | Bank owes the gold and won't confirm terms | Too recent |
| **Hang Seng Bank gold bar, 1 tael** | 29 Dec 2026 | G1 +1.5%, 1.7% lost on selling back. G3 1.47x | No event found | Progress | **Buy** | G1 above 6% | Too recent |
| **Chow Tai Fook gold** (mainland prices) | 28 Dec 2026 | G1 about +10% for investment gold and +42% for jewellery (both Warning\*). Selling back loses 10% and 31% | No event found | Progress | **Buy** | G1 counted as High | Too recent |
| **Hellman & Friedman VII** | 30 June 2026 figures | Net IRR 24.5%, A4 3.30x, A5 3.37x. A1 just under 6 months (Warning) | No event found | Progress | **Invest** | A1 over 6 months | Too recent |
| **CalPERS Clean Energy & Technology** | 30 June 2026 figures | Net IRR -18.2%, A4 0.28x (Warning), A5 0.29x (High). Manager's licence not confirmed | Its 71% loss was widely reported in Oct 2025 | Core test can't be calculated: hold for information | **Don't invest for now** | A confirmed licence, which gives "Invest with conditions" | Too recent |
| **China Merchants China Direct (0133)** | 29 Dec 2026, HK$26.14 | NAV HK$39.85 on 30 Nov 2026. A2 34.4% discount (Warning\*). No borrowing, from a third-party summary | Loss of US$59.8 million in the first half of 2026: Medium | Progress | **Invest** | A2 counted as High | Too recent |
| **Bitcoin through ChinaAMC (3042)** | 29 Dec 2026, HK$5.87 | Yearly cost 0.99%. A1 to A5 don't fit. Bitcoin is 61% below its peak and fell 77% from 2021 to 2022. Total-loss case: all money lost | No event found | Progress | **Invest** | A limit on size or loss | Too recent |

### Remaining instruments: did the rules work?

| Instrument | Result | Why |
|---|---|---|
| **Insurers** | Mostly works | The weak one and the two strong ones got different, sensible answers |
| **Banks** | **Fails** | Silicon Valley Bank got a better decision than Standard Chartered |
| **Start-ups** | **Fails** | Missfresh was only "with conditions". Prenetics had no warning at all |
| **Bonds** | **Can't be judged** | B1 can't be calculated, so every sound bond becomes Hold |
| **Funds** | **Fails** | All four are Buy, including a product meant to be held for one day |
| **Cash** | **Fails** | All four are Deposit, at 0.51% or 3.295%, protected or not |
| **Gold** | Mostly works | Three sensible answers, but jewellery at +42% is also Buy |
| **Alternatives** | **Fails** | A fund worth 0.29x would get "Invest with conditions" once its licence is confirmed |

### Remaining instruments: problems found (nothing changed yet)

| # | Type | Problem | Evidence |
|---|---|---|---|
| **15** | Poor judgement | No bank ratio shows hidden bond losses or uninsured deposits | Silicon Valley Bank's unrealised loss on held-to-maturity bonds was US$15.2 billion, 95% of its equity. It got Lend |
| **16** | Gap | Foreign and smaller banks may have no K2 or K3, and nothing says what to do | Silicon Valley Bank wasn't subject to either |
| **17** | Poor judgement | K5 alone lowers a strong bank's decision, and the rules don't say which figure to use | Standard Chartered: 64.0% reported gives conditions, 59.4% underlying gives Lend |
| **18** | Poor judgement | A very high bad loan ratio is only a Warning | Hang Seng Bank: 6.12%, more than double a year earlier |
| **19** | Gap | No rule for an insurer that doesn't publish N1 or N2 | Root says only that it is above its thresholds |
| **20** | Gap | No valuation formula for banks and insurers, so an equity run always ends in Hold | A4.9 has ratios only |
| **21** | Poor judgement | A start-up that loses money on every order still gets "Invest with conditions" | Missfresh. Same pattern as WeWork |
| **22** | Gap | Clients' money can hide cash burn in S1 | Futu's operating cash was HK$4,470 million against its own cash of HK$216 million |
| **23** | Gap | S2 and M4 don't fit a retailer that sells its own goods | If M4 is left out for Missfresh, the decision becomes Invest |
| **24** | Poor judgement | Nothing asks if revenue will last | Prenetics relied on COVID testing |
| **25** | Gap | No source for default rates (PD) and loss rates (LGD) | B1 failed for all four bonds. S&P's study blocked automated reading |
| **26** | Gap | B1 has no meaning for a government bond | The Hong Kong government bond can't get Buy |
| **27** | Gap | No rule for split ratings, and the holding period isn't asked | The perpetual is BBB- at Fitch and BB- at S&P. B4 couldn't be scored |
| **28** | Poor judgement | No rule for leveraged or inverse products | 7226 is Buy |
| **29** | Poor judgement | A much cheaper fund on the same index, or years of trailing the index, changes nothing | 3033 charges 1.04%, 3067 charges 0.25%. Value Partners trailed by 34 pts in five years |
| **30** | Gap | F3 treats government bonds and cash funds like one company's shares | 2819 and 7226 |
| **31** | Gap | Cash: a poor rate isn't flagged, and nobody asks if full protection is needed | ZA Bank pays about HK$6,900 less than HSBC for three months |
| **32** | Gap | Cash: A2.6 says to split a deposit above the limit, but the decision is still a plain "Deposit" | HSBC and ZA Bank |
| **33** | Poor judgement | The star cap hides very large costs | Chow Tai Fook jewellery at +42% is Buy |
| **34** | Poor judgement | A fund that has lost most of its investors' money can still get "Invest with conditions" | CalPERS Clean Energy. Same pattern as Yucaipa II |
| **35** | Gap | Alternatives: the rules never ask if the fund is still open, and net IRR, DPI and TVPI don't fit listed funds or bitcoin | Hellman & Friedman VII dates from 2011. 0133 becomes "Don't invest for now" if two questions count as unanswered |
| **36** | Gap | It isn't clear which rules a bitcoin ETF uses | As an alternative: Invest. As a fund, its size of about HK$209 million is High, so Hold |

### Remaining instruments: limits of these tests

- **Read from extracts, not full filings:** Silicon Valley Bank's final CET1 and its LCR position, Missfresh's March 2021 cash and fulfilment costs, Prenetics' customer shares and GigaCloud's customer note. Silicon Valley Bank's January 2023 release showed a preliminary CET1 of 12.09%.
- **Estimates:** Root's N2 is total operating expenses divided by net premiums earned. It is not Root's own ratio. Missfresh's S1 leaves out first-quarter capex, so the true runway was shorter.
- **Later restatement:** Prenetics' 2021 cash flow comes from a later filing. Its total includes businesses it later closed.
- **Cost of equity** uses five-year weekly betas (Prudential 1.05, Standard Chartered 0.66, PICC P&C 0.62), a 4.2% US 10-year yield and a 5.13% premium. Hang Seng Bank and Silicon Valley Bank are delisted, so K6 wasn't calculated for them.
- **Not found:** Country Garden's bond price in April 2023, tracking difference for 2819, current total charge for Value Partners (a 2019 document says 1.47%), a dated price for the perpetual on 28 February 2025, Bank of China's paper gold terms, and Hong Kong prices for Chow Tai Fook.
- **Not independent:** 3042's size and 0133's borrowing come from third-party sites. Hellman & Friedman's registration comes from aggregators.
- **News checks were lighter** than for lender and equity. Most used one search, and few were run in Chinese. "No event found" doesn't mean there was none.
- **Hindsight:** the bank, insurer and start-up outcomes are well known, so choosing these entities was not neutral. Round 2 needs less famous names.

**Sources:** [Silicon Valley Bank results, January 2023](https://d18rn0p25nwr6d.cloudfront.net/CIK-0000719739/8edb74b2-e2b7-4a56-b414-2f13980aeff2.pdf), [its 2022 annual report](https://www.sec.gov/Archives/edgar/data/719739/000071973923000021/sivb-20221231.htm), [Hang Seng Bank 2024 report](https://www.hsbc.com/-/files/hsbc/investors/hsbc-results/2024/annual/pdfs/hang-seng-bank-limited/250327-annual-report-and-accounts-2024-en.pdf), [impaired property loans](https://www.bloomberg.com/news/articles/2025-02-19/hsbc-s-hang-seng-bank-posts-surge-in-real-estate-impairments), [Standard Chartered 2024 results](https://www.sc.com/en/uploads/sites/66/content/docs/standard-chartered-plc-full-year-2024-press-release.pdf), [its presentation](https://www.sc.com/en/uploads/sites/66/content/docs/standard-chartered-plc-full-year-2024-presentation.pdf), [its capital securities](https://www.sc.com/en/uploads/sites/66/content/docs/standard-chartered-plc-full-year-2025-main-features.pdf), [Root 2021 report](https://www.sec.gov/Archives/edgar/data/1788882/000162828022003524/root-20211231.htm), [Root loan](https://www.insurancejournal.com/news/national/2022/01/27/651114.htm), [PICC P&C 2024 report](https://mproperty.picc.com.cn/tzzgx/en/yejigonggao/202503/P020250327726016826643.pdf), [Missfresh prospectus](https://www.sec.gov/Archives/edgar/data/1851682/000119312521185472/d123092df1.htm), [Missfresh share price fall](https://www.jiemian.com/article/7586196.html), [Futu prospectus](https://www.sec.gov/Archives/edgar/data/0001754581/000119312518361084/d620103df1.htm), [Prenetics filing](https://www.sec.gov/Archives/edgar/data/1876431/000110465922075217/tm2212435-12_f1a.htm), [GigaCloud prospectus](https://www.sec.gov/Archives/edgar/data/1857816/000119312522224561/d160437d424b4.htm), [government bond tender](https://www.hkma.gov.hk/eng/news-and-media/press-releases/2026/10/20261021-4), [ABF factsheet](https://www.assetmanagement.hsbc.com.hk/api/v1/download/document/hk2819031405/hk/en/factsheet), [3033 factsheet](https://fsm.global/sg/fsm/admin/etf/factsheet/factsheet_HKEX_3033.pdf), [7226 factsheet](https://fsm.global/sg/fsm/admin/etf/factsheet/factsheet_HKEX_7226.pdf), [3053 factsheet](https://fsm.global/sg/fsm/admin/etf/factsheet/factsheet_HKEX_3053.pdf), [Value Partners factsheet](https://www.hfi.hsbc.com.hk/data/hk/invest/unit/ut_fs_63459_en.pdf), [3067 charge](https://www.blackrock.com/hk/en/literature/key-fact-statement/20260430-ishares-hang-seng-tech-etf-kfs-hk-en.pdf), [3032 charge](https://www.hangsenginvestment.com/cms/ivp/hsvm/document/3032_kfs_listed_e.pdf), [2837 charge](https://www.globalxetfs.com.hk/funds/hang-seng-tech-etf/), [deposit rates](https://www.stashaway.sg/en-HK/r/best-hkd-time-deposit-interest-rates-and-offers), [HSBC Malaysia rates](https://www.hsbc.com.my/accounts/products/foreign-currency/time-deposit/rates/), [SPDR Gold](https://www.ssga.com/hk/en/individual/etfs/spdr-gold-shares-2840), [Hong Kong gold prices](https://www.hkgoldrate.com/en/), [0133 net asset value](https://www.cmcdi.com.hk/en/ir/highlights.php), [0133 manager](https://www.cmcdi.com.hk/eng/about/manager.htm), [clean energy fund loss](https://gvwire.com/2025/10/28/ca-state-retirement-fund-lost-71-of-468m-put-in-clean-energy-wont-say-how/). CalPERS figures are from its own private equity performance page. Share prices, ETF prices and betas are from Yahoo Finance.

### Proposed fixes after round 1, for Hans to approve or reject

Hans approved all 12 on 29 December 2026, and they are now in the finance reference. New number lines are our own and need a finance reviewer.

| Fix | What changes | Solves | Main effect |
|---|---|---|---|
| **1. Two High families = bad column** | High findings in two or more families give No lend, Sell or Don't invest | 11, 21 | Xinyi Solar to Sell. Missfresh to Don't invest, but only if S2 (13.0x) is counted for a retailer. Every earlier case must be rerun |
| **2. Hidden bank losses** | New ratio: unrealised bond losses / CET1 capital. Healthy up to 20%, Warning to 50%, High above. Also show uninsured deposits | 15, 16 | Silicon Valley Bank no longer gets a plain Lend |
| **3. Bank ratios** | K4 above 4% counts as High. K5 is capped at Warning. Always use reported figures | 17, 18 | Hang Seng Bank to conditions, Standard Chartered to Lend |
| **4. Stars** | G1 above 6%, F4 above 0.5 pts and A2 above 25% count as High | 29, 33 | Jewellery, 3033 and 0133 no longer get the good decision |
| **5. Start-ups** | Leave clients' money out of S1. Use M4 for retailers. Ask what share of revenue is one-off: above 50% is High | 22, 23, 24 | Prenetics likely becomes "with conditions" |
| **6. Bonds** | Fix one yearly source for PD and LGD. Skip B1 for government bonds. Use the lower of split ratings. Ask the holding period | 25, 26, 27 | Bonds can reach Buy |
| **7. Funds** | Leveraged or inverse products are Sell if held longer than one day. An active fund that trails its index over five years is High. F3 ignores government bonds and cash funds | 28, 29, 30 | 7226 to Sell, Value Partners to Hold |
| **8. Cash** | Ask if full protection is needed. Above the limit = "Deposit with conditions". Flag a rate more than 0.5 pts below similar deposits. Test money market funds as funds | 31, 32 | Four different, clearer answers |
| **9. Alternatives** | After year 6, TVPI below 1.0x = Don't invest. Ask if the fund is still open. Listed funds and bitcoin skip IRR, DPI and TVPI. A bitcoin ETF must also pass the fund checks | 34, 35, 36 | Clean energy fund to Don't invest, bitcoin ETF at best "with conditions" |
| **10. Lender** | Count capitalised interest. Leave out pre-sale deposits. Don't add back write-downs. Count property cash received. Use current trading after a shutdown. Look again at L1 and L17 for strong borrowers | 1 to 6 | Cathay to No lend. Strong borrowers may reach Lend |
| **11. Equity** | Take working capital swings out of the starting cash flow. Fix one source for beta and rates. P/E and EV/EBITDA count as one method. A short seller's claim is Medium until evidence is confirmed. Leave out peers with collapsed profit. The downside case fails if its return is below 0% | 7 to 10, 12 to 14 | Techtronic and Pop Mart must be recalculated |
| **12. Banks and insurers as shares** | Add one valuation: fair price-to-book = (ROE - growth) / (cost of equity - growth). For an unpublished N1 or N2, treat it as an open question | 19, 20 | Bank and insurer shares can reach Buy or Sell |

**Watch for these.** The new decision names show three older results that may be too soft:

- **Yucaipa II:** a fund that had lost money still gets "Invest with conditions".
- **WeWork:** gets "Invest with conditions" weeks before its listing was withdrawn.
- **Credit Suisse:** gets "Lend with conditions" weeks before its takeover.

If new companies show the same pattern, the rule needs to change after the round.

**Gold:** G3 was added on 29 December 2026, before the instrument tests. Test it on dates when it was Healthy, Warning and High. All past dates were used to set the 2.0x line, so only results after December 2026 are independent proof.

## Rerun of round 1 under rule version 2 (29 December 2026)

Hans approved all 12 fixes. The reference was updated and frozen again (SHA-256 `c5174dcb1e259022...`). 24 of 38 decisions changed.

**This rerun doesn't prove the rules,** because these cases were used to write them. Only round 2 can do that.

| Entity | Version 1 | Version 2 | Main reason |
|---|---|---|---|
| **Country Garden** | No lend | No lend | L16 and L17 below 1.00x |
| **Cathay Pacific** | Lend with conditions | **No lend** | Shutdown rule: zero EBITDA (estimate) gives L16 -3.80x and L17 0.53x |
| **Sun Hung Kai Properties** | Lend with conditions | **Lend** | Strong borrower exception: Downside L16 2.63x, L8 15%, L17 1.04x |
| **MTR** | Lend with conditions | Lend with conditions | Only cash from property counted: L16 3.26x, L17 1.02x (0.68x without bank lines). It meets the strong borrower exception. The lines are committed, but their expiry isn't stated, so proof is still needed |
| **Techtronic** | Hold | Hold | DCF HK$54.2, -12.7% a year. Three of five peers left out for collapsed profit, so there is no second method. Pledges and second method both open: hold for information |
| **Budweiser APAC** | Hold | Hold | DCF HK$15.3, 19.3% a year, bear case 11.8%. P/E gives HK$10.8, EV/EBITDA HK$14.3: methods disagree |
| **Xinyi Solar** | Hold | **Sell** | High in two families: E5 (dividends) and L17 (short-term cash) |
| **Pop Mart** | Sell | **Hold** | DCF HK$22.2, 3.5% a year against 12.9% required. Bear case -1.4% |
| **Silicon Valley Bank** | Lend | **Lend with conditions** | K8 High: unrealised losses of US$17.7 billion before tax, more than its CET1 capital (about 129%, an estimate) |
| **Hang Seng Bank** | Lend | **Lend with conditions** | K4 6.12% is now High. K8 not found |
| **Standard Chartered** | Lend with conditions | **Lend** | K5 capped at Warning. K8 not found, so confidence is Medium |
| **Root** | Lend with conditions | **No lend for now** | N1 and N2 are both unpublished, so two questions are open |
| **PICC P&C** | Lend | Lend | No change |
| **Prudential** | Lend | Lend | No change |
| **Missfresh** | Invest with conditions | Invest with conditions | M4 High. S2 no longer applies to a retailer, so only one family is High |
| **Futu** | Invest | Invest | Clients' money left out. Profitable on its own accounts |
| **Prenetics** | Invest | **Invest with conditions** | S7 High: 94% of 2021 revenue from diagnostics, mostly COVID testing |
| **GigaCloud** | Invest | Invest | No change |
| **Country Garden bond** | Sell | Sell | Issuer fails its core test |
| **MTR 10-year bond** | Hold | **Buy** | B1 43x (spread 0.58 pts against 0.013 expected loss). Assumes held to maturity |
| **Hong Kong government bond** | Hold | **Buy** | No B1 test. Assumes held to maturity |
| **Standard Chartered perpetual** | Hold | **Buy** | Lowest rating BB-: B2 Warning. B1 1.6x: Warning. Assumes a professional investor who holds to the call date |
| **CSOP Hang Seng TECH (3033)** | Buy | **Hold** | F4 +0.52 pts is now High |
| **ABF Hong Kong Bond (2819)** | Buy | Buy | Government bonds left out of F3. F1 still not found |
| **Value Partners Classic** | Buy | **Hold** | F6 High: 34 points behind its index in five years |
| **CSOP 2x Hang Seng TECH (7226)** | Buy | **Sell** | Leveraged product. Assumes held longer than one day |
| **ZA Bank** | Deposit | **Deposit with conditions** | HK$200,000 above the limit. C3 flag: more than 2.5 pts below similar deposits |
| **HSBC Hong Kong** | Deposit | **Deposit with conditions** | HK$200,000 above the limit. No C3 flag |
| **HSBC Malaysia** | Deposit | **Deposit with conditions** | No Hong Kong protection: C2 High. C3 flag: about 1 pt below similar deposits |
| **CSOP HKD Money Market (3053)** | Deposit | **Buy** | Now tested as a fund. No High finding |
| **SPDR Gold (2840)** | Buy | Buy | No change |
| **Bank of China paper gold** | Buy | Buy | No change. Terms still not found |
| **Hang Seng Bank gold bar** | Buy | Buy | No change |
| **Chow Tai Fook gold** | Buy | **Hold** | G1 10% and 42% are now High |
| **Hellman & Friedman VII** | Invest | **Don't invest for now** | A 2011 fund. Assumed closed to new money, not confirmed with the manager |
| **CalPERS Clean Energy** | Don't invest for now | **Don't invest** | TVPI 0.29x fails the core test |
| **China Merchants China Direct (0133)** | Invest | **Invest with conditions** | A2 34.4% is now High |
| **Bitcoin through ChinaAMC (3042)** | Invest | **Invest with conditions** | Fund size about HK$209 million: F5 High |

### Earlier cases in the reference (A13)

| Entity | Version 1 | Version 2 | Main reason |
|---|---|---|---|
| **GDS** | Lend with conditions | **No lend** | High in three families: L1 0.28x, L16 0.90x, L8 124.5% |
| **Credit Suisse** | Lend with conditions | **No lend** | K6 and K7 High, in two families |
| **Yucaipa II** | Invest with conditions | **Don't invest** | TVPI 0.91x |
| **Fubon deposit** | Deposit | **Deposit with conditions** | HK$200,000 above the limit |
| **Li Ning** | Sell | Sell | -11% a year |
| **Tencent** | Hold | Hold | Not recalculated before working capital. Hold unless its starting cash flow is below about RMB 99 billion |
| **WeWork** | Invest with conditions | Invest with conditions | Only founder deals are High. S6 is capped at Warning |
| **New World, CLP, HSBC, ZhongAn, Klook, New World bond, Tracker Fund, gold bar** | As before | No change | No new rule reaches them on the figures in A13 |

### New problems found in the rerun (no rule changed)

| # | Type | Problem | Evidence |
|---|---|---|---|
| **37** | Poor judgement, possible | "Two High families" can be too harsh for lenders. One weakness, thin cash after interest, can show up in both L1 and L16 | GDS goes from "with conditions" to No lend, although its L17 is 2.10x |
| **38** | Poor judgement, possible | Two open questions come before a failed core test, so a clearly expensive share shows Hold | Techtronic: -12.7% a year, but Hold |
| **39** | Poor judgement | Weak start-ups still get "with conditions" | Missfresh loses money on every order. WeWork owes about 24 times its cash |
| **40** | Poor judgement, possible | A bank whose hidden losses exceed its capital still gets "with conditions" | Silicon Valley Bank |

These are carried into round 2. If new entities show the same pattern, the rule changes after the round.

**Assumptions added for the rerun:** bonds are held to maturity (the perpetual to its call date), the perpetual's buyer is a professional investor, 7226 is held longer than one day, and the cash doesn't need full protection.

**New sources:** [Basel default rates](https://www.bis.org/committees/bcbs/basel-consolidated-guidelines/module/cri/20), [Basel loss rates](https://www.bis.org/committees/bcbs/basel-framework/standard/cre?allChapters=true), [Prenetics revenue split](https://www.sec.gov/Archives/edgar/data/1876431/000110465922075217/tm2212435-12_f1a.htm) (search extract).

# Round 2

## Fixed before looking at figures (29 December 2026, rule version 2)

**Source recheck:** 145 links outside HKEX were opened. 109 loaded, 36 blocked automated access or timed out, and none returned "page not found". HKEX and mirror links weren't opened, as agreed.

| Instrument | Entities and test dates |
|---|---|
| **Lender** | VTech (0303) 30 Jun 2025, Kerry Properties (0683) 30 Apr 2025, HKBN (1310) 30 Nov 2023, Emperor International (0163) 31 Jul 2024 |
| **Equity** | Vitasoy (0345) 30 Jul 2021, Cafe de Coral (0341) 31 Jul 2024, Man Wah (1999) 31 Jul 2023, ASMPT (0522) 28 Mar 2024 |
| **Banks** | Dah Sing Banking (2356) and Bank of East Asia (0023) 31 Mar 2025, Western Alliance (US) 28 Feb 2023 |
| **Insurers** | Lemonade (US) 1 Mar 2022, China Taiping (0966) 31 Mar 2025 |
| **Start-ups** | Smart Share Global 1 Apr 2021, Zhangmen Education 8 Jun 2021, Duolingo 28 Jul 2021, Boqii 30 Sep 2020 |
| **Bonds** | Airport Authority Hong Kong US dollar bond, Lai Sun Development 5% 2026 on 31 Jul 2024, Bank of East Asia perpetual on 31 Mar 2025 |
| **Funds** (latest factsheet) | Premia China STAR50 (3151), Hang Seng China Enterprises ETF (2828), one inverse product on the Hang Seng, one active Hong Kong equity fund run by a bank |
| **Cash** (December 2026) | Mox Bank, Dah Sing Bank, one money market ETF not run by CSOP |
| **Gold** (December 2026) | Value Gold ETF (3081), Chow Sang Sang gold bar, one bank gold passbook account |
| **Alternatives** | The first two CalPERS funds in alphabetical order with a vintage of 2012 and 2016, one listed Hong Kong REIT |

**Assumptions:** same buyers as round 1. Bonds are held to maturity unless the test says otherwise. Bond buyers are professional investors.

**Limits known in advance:** the outcomes of Emperor International, HKBN, Zhangmen and Western Alliance are partly known, so this choice isn't fully neutral either. If a company's own site has no report, the entity is replaced and the reason is logged.

## Round 2: lender results (29 December 2026)

**One replacement:** VTech's website blocks automated access, so Johnson Electric (0179), 30 Jun 2025, took its place. It was chosen before its figures were seen.

| Entity | Test date | Key ratios | News | Step (A2.4) | Decision (A2.7) | What happened next |
|---|---|---|---|---|---|---|
| **Johnson Electric** | 30 Jun 2025 | L16 9.56x, L17 4.24x (3.67x without its credit line), net cash. Downside L16 5.59x | US tariffs: Medium. Moody's Baa1, S&P BBB, both stable | Send to approver | **Lend** | Same ratings in September 2025. S&P affirmed BBB in late 2026 |
| **Kerry Properties** | 30 Apr 2025 | L16 0.76x, L17 2.10x (0.61x without bank lines), L1 0.17x, L3 11.7x, L8 42% | Profit down 75% in 2024: Medium | High in three families: do not progress | **No lend** | No default found. Net debt fell 18% in 2025 |
| **HKBN** | 30 Nov 2023 | L16 2.21x, L17 2.72x, L2 1.05x, L3 4.6x, L8 343%, L9 83% | Sale talks stalled in June 2023: Medium | High in two families: do not progress | **No lend** | No default found. China Mobile Hong Kong took control in 2025 |
| **Emperor International** | 31 Jul 2024 | L16 0.13x, L17 0.20x, L8 73%, L9 49% | Auditor reported a material uncertainty about going concern, June 2024 | Core test fails: do not progress | **No lend** | HK$16.6 billion of bank loans overdue or in breach, disclosed in June 2025 |

**Did the rules work?** Two of four are clearly right: Johnson Electric and Emperor. Kerry and HKBN look too harsh. Under version 1 both would be "Lend with conditions".

### Problems found (no rule changed)

| # | Type | Problem | Evidence | Possible fix, for approval after the round |
|---|---|---|---|---|
| **37, confirmed** | Poor judgement | "Two High families" is too harsh for ordinary borrowers | GDS, Kerry and HKBN all become No lend while L17 is above 2x. The failing companies (Country Garden, New World, Emperor, and Cathay under the shutdown rule) are already caught by the core test | Drop the rule for ordinary borrowers. Keep it for banks, insurers, shares and other instruments |
| **41** | Gap | No rule says how serious an auditor's going concern warning is | Emperor's auditor gave one a year before the overdue loans. The rules list only adverse opinions and disclaimers | Count it as High |
| **42** | Gap | The rules don't say if interest income belongs in EBITDA | Kerry: HK$578 million, 14% of the EBITDA used | Leave it out |

### Inputs (millions)

| | Johnson Electric, March 2025, US$ | Kerry, 2024, HK$ | HKBN, August 2023, HK$ | Emperor, March 2024, HK$ |
|---|---|---|---|---|
| EBITDA used | 568.6 | 4,160 | 2,289.9 | 290.6 |
| Interest, including capitalised | 33.7 (paid) | 2,769 | 707.1 | 919.2 (capitalised part not found) |
| Cash tax | 50.8 | 1,614 | 238.7 | 25.8 (tax charge, estimate) |
| Maintenance capex (estimate) | 195.5 | 437 | 489.4 | 145.7 |
| Total capex | 197.3 | 5,710 | 489.4 | Not found, so counted as 0 |
| Debt due in 12 months, with leases | 74.0 | 9,740 | 435.8 | 6,729.1 |
| Free cash | 790.6 | 10,979 | 1,016.8 | 1,494.3 |
| Undrawn lines | 200 | 26,929 | 1,763 | Not found |
| Dividends | 76.1 | 2,403 | 591.6 | 22 (estimate) |

### Limits

- **Write-downs:** adding them back gives Kerry L16 1.28x and Emperor L16 0.60x. Neither decision changes.
- **Kerry's cash** may include some buyers' deposits. Restricted deposits of HK$228 million were left out. Its bank lines aren't described as committed in the section that gives the amount.
- **HKBN's EBITDA** adds back the cost of winning customers, as the company does. Taking that cash cost out gives L16 1.89x. The decision doesn't change.
- **Emperor** was tested on its results announcement, because its full annual report wasn't opened. Missing capex makes its real L17 lower still.
- **Hindsight:** Emperor's outcome was partly known before the test. The outcomes for Kerry and HKBN come from search extracts.
- **News** was searched in English and Chinese for most names, and read as search extracts. Loan purpose and approval were taken as answered.
- **Not tested:** L10, L11, L12, L14 and the trend flag.

**Sources:** [Johnson Electric 2024/25 report](https://www.johnsonelectric.com/pub/media/sigma/annual/1e_Annual_Report_2024-25.pdf), [S&P on Johnson Electric](https://cbonds.com/news/4225887/), [Kerry 2024 report](https://www.kerryprops.com/en/report/view?id=51), [Kerry profit fall](https://news.qq.com/rain/a/20250319A04ZN600), [HKBN 2023 report](https://reg.hkbn.net/WwwCMS/upload/pdf/en/e_AnnualReport_2023.pdf), [HKBN sale stalls](https://www.thestandard.com.hk/news/article/204355/HKBN-sale-stalls-as-stakeholders-disagree-on-valuation), [China Mobile and HKBN](https://www.hk.chinamobile.com/upload/onlineshop/2025-08-05/004LetterfromCICCEnglish.pdf), [Emperor 2023/24 results](https://cms.emperorint.com/Upload/Display/Files/740d2bd75715cc44f5527eab8fd882bf.pdf), [Emperor overdue loans](https://www.mingtiandi.com/real-estate/finance/emperor-international-shares-dive-as-hong-kong-builder-reveals-2-1b-in-overdue-loans/).

The other instruments follow below.

## Round 2: remaining instruments (29 December 2026)

**One replacement:** Cafe de Coral's website blocks automated access, so its closest listed rival, Fairwood (0052), took its place. It was chosen before its figures were seen. **Link REIT** was picked as the REIT before its figures were searched.

A star (\*) means the level has no benchmark, so A2.2 caps it at Warning.

| Entity | Test date | Key ratios | News | Decision (A2.7) | What happened next | Sensible? |
|---|---|---|---|---|---|---|
| **Vitasoy** | 30 Jul 2021, HK$21.80 | Cost of equity 3.06%, so the DCF gives HK$717 a share. No peer data. E2 14 pts (Warning) | Mainland boycott, July 2021 | **Hold** (no second method) | HK$11.82 after a year, down 46% | **No.** Should be Sell |
| **Fairwood** | 31 Jul 2024, HK$7.27 | DCF HK$14.9, 36% a year against 7.4% required. E5 0.20x (High). Only 3 usable peers | No High event found | **Hold** (High finding, no second method) | HK$5.54, down 24% | Yes |
| **Man Wah** | 31 Jul 2023, HK$6.72 | DCF HK$1.00, -39% a year. Peer P/E 20.0x gives about HK$9.8 | No High event found | **Sell** (return below 0%) | HK$4.42, down 34% | Yes, but the DCF value is too low to believe |
| **ASMPT** | 28 Mar 2024, HK$98.40 | DCF HK$38.4, -20% a year. Peer P/E 44.4x gives about HK$77, EV/EBITDA 25x about HK$115 | No High event found | **Sell** (return below 0%) | HK$56.85, down 42% | Yes |
| **Dah Sing** (lender goal) | 31 Mar 2025 | K1 16.9%, K4 3.21% (Warning), K5 48.2% (Warning), K6 -1.1 pts (Warning). K2 and K3 don't apply. K7 deposits and K8 not found | Credit charge up 145%: Medium | **Lend** | No default found | Yes |
| **Bank of East Asia** (lender goal) | 31 Mar 2025 | K1 17.7%, K2 204.6%, K3 126.2%, K4 2.72% (Warning), K5 45.9% (Warning), K6 -3.25 pts (High) | S&P A-, stable | **Lend with conditions** | No default found | **No.** Too harsh |
| **Western Alliance** (lender goal) | 28 Feb 2023 | K1 9.3% against 7.0%, K4 0.16%, K5 46.9% (Warning), K6 +8.2 pts, K7 -3.5% in the quarter, K8 about 21% (Warning). About 55% of deposits uninsured | No High event found | **Lend** | Deposits fell 11% in the first quarter and shares 65% by 13 March. It survived | Yes, but the main risk wasn't scored |
| **Lemonade** (lender goal) | 1 Mar 2022 | N1 about 546%. N2 far above 100% for three years (estimate). N3 deeply negative: High | Results and Metromile deal: Medium | **Lend with conditions** | Kept operating. Shares down 37% in a year | Yes |
| **China Taiping** (lender goal) | 31 Mar 2025 | N1 271% (group), N2 98.1% (98.4%), N3 -1.2 pts (Warning) | Fitch A, negative outlook: Medium | **Lend** | No default found | Yes |
| **Smart Share Global** | 1 Apr 2021, US$8.50 | Makes cash, so S1 is not meaningful. Price is about 183x 2020 profit | Lawsuit over a 3% stake: Medium | **Invest** | Shares US$1.11 at the end of 2022, down 87% | **No** |
| **Zhangmen** | 8 Jun 2021, US$11.50 | S1 about 18 months. Prepaid tuition of RMB 3.5bn is more than its RMB 3.0bn cash. S4 about 17 months (Warning, estimate) | Fined by China's market regulator, 1 June 2021: High | **Invest with conditions** | New tutoring rules in July 2021. NYSE stopped trading in June 2022 | **No.** Too soft |
| **Boqii** | 30 Sep 2020 | S1 17.8 months. M4 positive after fulfilment. Active buyers 4.60m to 3.27m, gross margin 25.4% to 18.1% | No High event found | **Invest** | Shares down 68% in a year | **No** |
| **Duolingo** | 28 Jul 2021, US$102 offer price | Makes cash. S4 about 9 months (estimate). 51% of revenue comes through Apple's store | No High event found | **Invest** | US$134 to US$95 after one year, US$151 after two | Yes |
| **Airport Authority 10-year US dollar bond, 5.125%** | 8 Jan 2025 | AA+. Spread about 0.45 pts, so B1 is about 37x (estimate). Issuer L17 0.68x. L16 1.41x before maintenance capex, below 1.00x if that is over HK$1.6bn | No High event found | **Sell** (issuer fails its core test, estimate) | No default | **No.** Clearly wrong |
| **Lai Sun Development 5% 2026** | 31 Jul 2024 | Unrated, so B1 not found. Price about 65 and yield about 27% in January 2024: B5 High. B3 healthy with bank lines | Half-year loss of HK$1.85bn: Medium | **Hold** (one High family) | Exchange offer in 2026: part cash, part new 8% notes | **No.** Too soft |
| **Bank of East Asia perpetual, 5.825%** | 31 Mar 2025 | BB / Ba2 (Warning). March 2025 price not found, so B1 can't be calculated | As the bank above | **Hold** (missing information) | Repaid at par, 21 October 2025 | Yes, given the missing price |
| **Premia STAR50 (3151)** | September 2026 factsheet and later | F1 -1.54 pts (High\*, capped). F3 9.2%. F5 about HK$620m (Warning) | No event found | **Buy** | Too recent | Yes, but see problem 55 |
| **Hang Seng China Enterprises (2828)** | December 2026 | F1 -0.91 pts for 2025 (Warning). F3 8.4%. Charge 0.66%. F5 about HK$22bn | No event found | **Buy** | Too recent | Yes |
| **CSOP inverse Hang Seng (7300)** | December 2026 | Made for one day. F5 HK$107m (High). Charge 1.25% | No event found | **Sell** | Too recent | Yes |
| **BOCHK Hong Kong Equity Fund** | December 2026 | F6 High: -13.7% over 2021 to 2025, against -5.9% for the index before dividends. F3 about 8%. F5 HK$2.3bn | No event found | **Hold** | Too recent | Yes |
| **Mox, 3 months** | December 2026 | 2.80%. HK$200,000 above the limit. C3 flag against 3.40% | No event found | **Deposit with conditions** | Too recent | Yes |
| **Dah Sing Bank, 3 months** | December 2026 | 3.40% for new customers, 0.15% board rate (C3 flag). HK$200,000 above the limit | No event found | **Deposit with conditions** | Too recent | Yes |
| **Value Partners HKD Money Market (3421)** | 29 Dec 2026 | One-year return 2.49%. Charge 0.30%. F2 +0.1%. F5 HK$471m (Warning) | No event found | **Buy** | Too recent | Yes |
| **Value Gold ETF (3081)** | December 2026 | G1 about -0.3%. Charge 0.40%. Gold held at the airport depository. G3 1.47x | No event found | **Buy** | Too recent | Yes |
| **Chow Sang Sang gold bar** | 11 Nov 2026 price | G1 about +9% (High). Selling back loses 9.8%. G3 1.47x | No event found | **Hold** | Too recent | Yes |
| **Hang Seng Statement Gold** | December 2026 | Buy-sell gap capped at 3%. The bank owes the gold. Today's quote not found. G3 1.47x | No event found | **Buy** | Too recent | Yes |
| **Advent International GPE VII-C** (2012) | 30 June 2026 figures | Net IRR 13.0%, DPI 1.73x, TVPI 1.79x | No event found | **Don't invest for now** (closed) | Too recent | Yes |
| **Advent International GPE VIII-B** (2016) | 30 June 2026 figures | Net IRR 14.9%, DPI 1.64x, TVPI 2.07x | No event found | **Don't invest for now** (closed) | Too recent | Yes |
| **Link REIT (0823)** | 29 Dec 2026, HK$39.78 | NAV HK$56.99. A2 30.2% discount (High). A3 about 38% of NAV (High), but only 26% of assets | Payout stable. S&P A, Moody's A2 | **Don't invest** (two High families) | Too recent | **No.** Too harsh |

### Did the rules work?

**All 33 round 2 cases ended with a decision, and 23 look sensible.** The other ten are Kerry, HKBN, Vitasoy, Bank of East Asia, Smart Share, Zhangmen, Boqii, Airport Authority, Lai Sun and Link REIT.

| Instrument | Sensible | Verdict |
|---|---|---|
| **Lending** | 2 of 4 | Too harsh on ordinary borrowers |
| **Equity** | 3 of 4 | Discount rate can break the DCF. No share has ever been rated Buy |
| **Banks** | 2 of 3 | Mostly works |
| **Insurers** | 2 of 2 | Works |
| **Start-ups** | 1 of 4 | **Fails** |
| **Bonds** | 1 of 3 | **Fails** |
| **Funds** | 4 of 4 | Works |
| **Cash** | 3 of 3 | Works |
| **Gold** | 3 of 3 | Works |
| **Alternatives** | 2 of 3 | Works for private funds, not for REITs |

"Sensible" is our judgement. For older cases it uses the outcome, which can also be luck.

### Problems found (no rule changed)

| # | Type | Problem | Evidence |
|---|---|---|---|
| **38, not seen again** | Poor judgement | Open questions come before a failed core test | No new case in round 2 |
| **39, confirmed** | Poor judgement | Weak start-ups are still approved | Smart Share, Zhangmen, Boqii |
| **43** | Poor judgement | A low beta and low interest rates can push the discount rate almost down to the 3% growth rate | Vitasoy: 3.06% gives HK$717. At 8% it gives HK$9.5, which is -18% a year and a Sell |
| **44** | Poor judgement | One bad year of sales is carried forward for ten years | At 0% starting growth, Man Wah is HK$2.4 (still Sell), but ASMPT is HK$97.9, 9.3% a year (Hold) |
| **45** | Gap | A consumer boycott isn't in the news list | Vitasoy |
| **46** | Poor judgement | Low bank profitability (K6) lowers a lending decision, although capital is strong | Bank of East Asia: K1 17.7%, S&P A- |
| **47** | Gap | Uninsured deposits have no level | Western Alliance about 55%. Silicon Valley Bank about 94% |
| **48** | Gap | The start-up rules never ask if the price is too high | Smart Share at about 183x profit |
| **49** | Gap | Customers' prepaid money counts as free cash | Zhangmen |
| **50** | Gap | A shrinking business raises no finding | Boqii lost 29% of its buyers |
| **51** | Poor judgement | Regulator action against the main business gives only "with conditions" | Zhangmen |
| **52** | Poor judgement | The issuer test rejects a government-owned issuer that is still building. The rules also don't say if money just raised counts as cash | Airport Authority. Counting its US$7bn issue gives L17 about 1.8x and Buy |
| **53** | Poor judgement | A distressed bond can't reach Sell, because all bond credit checks sit in one family | Lai Sun |
| **54** | Gap | REITs are tested with levels meant for private and alternative funds | Link REIT. The SFC lets REITs borrow up to 50% of total assets |
| **55** | Poor judgement, possible | F1 is capped at Warning however large the gap | 3151 trails its index by 1.54 pts, against a 0.58% yearly charge |

### Bank and insurer shares: first test of the fair price-to-book formula

| Entity | Average ROE | Cost of equity | Fair P/B | Value per share | Price, 31 Mar 2025 | A year later |
|---|---|---|---|---|---|---|
| **Bank of East Asia** | 3.8% (partly estimated) | 7.25% | 0.19x | About HK$7.4 | HK$11.62 | HK$13.07 |
| **Dah Sing Banking** | 6.1% (two years) | 7.32% | 0.72x | Book value not found | HK$8.57 | HK$12.15 |
| **China Taiping** | 9.25% (two years) | 11.24% | 0.76x | Book value not found | HK$11.82 | HK$20.48 |

The formula said Bank of East Asia was too expensive, and the share rose 12%. **This is one weak result, not proof.** The formula is very sensitive when ROE is close to 3%. It needs a full test in round 3.

### Limits

- **Read from search extracts, not full documents:** China Taiping, Lai Sun, Airport Authority, Western Alliance's CET1 ratio, Dah Sing's ROE, Link REIT's borrowing and most fund charges. Some start-up figures come from an automated summary of the prospectus.
- **Later documents used for older figures:** Fairwood and Man Wah use prior-year columns from the next year's report.
- **Airport Authority:** depreciation wasn't found, so the failed L16 is an estimate. The spread uses the coupon, not the exact yield.
- **Western Alliance:** K8 assumes its unrealised losses aren't already taken off CET1. CET1 capital is estimated.
- **BOCHK fund:** yearly returns were read from a chart by position. The index figure leaves out dividends, so the real gap is larger.
- **Chow Sang Sang:** the price is from 11 November 2026 on a comparison site, set against gold futures of the same day.
- **Smart Share's** later price is adjusted data from a price site. Its purchase of equipment wasn't found separately, so total investing cash was used.
- **Not found:** Lai Sun's price in July 2024, a peer method for Vitasoy, same-day NAV for 3151, similar-fund median charges (F4) for 3151, 2828, BOCHK and 3421, and ordinary (non-promotional) terms at Mox.
- **"Unusual cash flow"** couldn't be checked for Vitasoy and Man Wah, because the year before wasn't found.
- **News checks** were light for most names. "No event found" doesn't mean there was none.
- **Still untested:** S3 with real customer data, M1 to M3, tracking error, Sharpe ratio, IRR from cash flows, rights issue price, an open private fund, and any share that earns a Buy.

**Sources:** [Bank of East Asia 2024 report](https://www.hkbea.com/pdf/en/about-bea/investor-communication/annual-and-interim-reports/E_2024%20Annual%20Report.pdf), [Dah Sing 2024 results](https://www.dahsing.com/pdf/aboutus/DSBG_Eng_Announcement_2024.pdf), [Western Alliance 2022 results](https://www.sec.gov/Archives/edgar/data/1212545/000121254523000004/pressrelease-12312022.htm), [Federal Reserve on Silicon Valley Bank](https://www.federalreserve.gov/publications/2023-april-svb-evolution-of-silicon-valley-bank.htm), [China Taiping 2024 results](https://www.cntaiping.com/upload/cms/ctih/202503/2419444803p4.pdf), [Smart Share prospectus](https://www.sec.gov/Archives/edgar/data/1834253/000104746921000827/a2243138z424b4.htm), [Smart Share prices](https://macrotrends.net/stocks/charts/EM/smart-share-global/stock-price-history), [Zhangmen prospectus](https://www.sec.gov/Archives/edgar/data/1838937/000119312521182906/d145427df1a.htm), [tutoring fines](https://www.nbd.com.cn/articles/2021-06-01/1770558.html), [Zhangmen delisting](https://www.businesswire.com/news/home/20220602005696/en/NYSE-to-Suspend-Trading-Immediately-in-Zhangmen-Education-Inc.-ZME-and-Commence-Delisting-Proceedings/), [Boqii prospectus](https://www.sec.gov/Archives/edgar/data/1815021/000119312520255132/d893404df1a.htm), [Duolingo prospectus](https://www.sec.gov/Archives/edgar/data/1562088/000162828021014753/duolingo424b4.htm), [Airport Authority 2023/24 report](https://www.legco.gov.hk/yr2024/english/counmtg/papers/cm20240703-sp046-e.pdf), [Airport Authority bond](https://www.hongkongairport.com/en/media-centre/press-release/2025/pr_1770), [Lai Sun interim results](https://www.laisun.com/f/upload/2863/E_488_A_Interim-Results_20240322.pdf), [Lai Sun bond price](https://www.bondsupermart.com/bsm/article-detail/buying-lai-sun-bond-faith-analyzing-whether-lai-sun-will-be-able-to-repay-2026-bond-RCMS_292226), [Premia 3151](https://etfprod.premia-partners.com/etf/3151), [2828 key facts](https://www.hangsenginvestment.com/cms/ivp/hsvm/document/2828_kfs_e.pdf), [7300](https://www.csopasset.com/en/products/i-hsi), [BOCHK fund key facts](https://www.boci-pru.com.hk/Doc/Unit_Trust_Fund_Reports_E/BOCHK_HKEF_KFS_E.pdf), [3421](https://etf.valuepartners-group.com/en/etfs/hkd-money-market-etf), [3081](https://etf.valuepartners-group.com/en/etfs/value-gold-etf), [Hang Seng Statement Gold](https://www.hangseng.com/cms/tpr/eng/analyses/PDF/GLT_PB_ENG.pdf), [Chow Sang Sang price](https://www.hkgoldrate.com/en/rateinfo.php?c=13&s=2&b=1), [Link REIT interim results](https://www.linkreit.com/en/media/news-releases/link-reit-delivers-stable-dpu-and-advances-strategic-priorities/), [SFC REIT Code](https://www.sfc.hk/-/media/EN/assets/components/codes/files-current/web/codes/code-on-real-estate-investment-trusts/REIT-CodeEng-Clean1-Nov-2026.pdf).

### Proposed fixes after round 2, for Hans to approve or reject

Hans approved all 16 on 29 December 2026, and they are now in the reference (version 3). **Every new number below is our own judgement unless a source is named.**

| Fix | Change | Solves | Expected effect |
|---|---|---|---|
| **1. Ordinary borrowers** | Drop "two High families means No lend". A failed core test still means No lend | 37 | Kerry and HKBN become Lend with conditions. Emperor stays No lend |
| **2. Going concern warning** | An auditor's material uncertainty about going concern is High | 41 | Emperor would show it a year early |
| **3. EBITDA** | Leave interest income out | 42 | Kerry's figure falls 14% |
| **4. Order of the rows** | A failed core test comes before "open questions" | 38 | Techtronic becomes Sell |
| **5. DCF discount rate** | Never below 8% | 43 | Vitasoy: -18% a year, so Sell |
| **6. DCF after a sales drop** | If sales moved more than 10%, also show the value at 0% starting growth. If the decision differs, cap confidence at Medium | 44 | ASMPT gets a warning note. No decision changes |
| **7. Boycott** | A confirmed boycott or product removal in a main market is High | 45 | Vitasoy |
| **8. Bank lending** | For lenders, K6 is High only if ROE is negative. For shares, no change | 46 | Bank of East Asia becomes Lend. Credit Suisse stays No lend |
| **9. Uninsured deposits** | New K9: above 50% is Warning, above 80% is High, in the Funding family | 40, 47 | Silicon Valley Bank becomes No lend. Western Alliance stays Lend with a Warning |
| **10. Start-up price** | At an IPO, also run the listed equity test. The more cautious decision wins. If it can't be run, the best result is Invest with conditions | 39, 48 | Smart Share and Boqii can't be a plain Invest without it. Duolingo may also drop |
| **11. Start-up cash** | Leave customers' prepaid money out of S1 | 49 | Zhangmen has no free cash: High |
| **12. Weak start-ups** | Paying customers down more than 10% with a falling gross margin is High. A loss on every order (M4) means Don't invest. Confirmed regulator action against the main business means Don't invest for now | 39, 50, 51 | Boqii drops to conditions at best, Missfresh to Don't invest, Zhangmen to Don't invest for now or worse |
| **13. Government-backed bonds** | If the issuer is wholly government-owned and a rating agency calls support almost certain, use B1 instead of L16 and L17. Count money already raised as cash | 52 | Airport Authority becomes Buy |
| **14. Distressed bonds** | A spread above 10 points means Sell, unless the buyer is a distressed debt specialist | 53 | Lai Sun becomes Sell |
| **15. REITs** | Test borrowing against total assets: above 40% is Warning, above 50% is High. 50% is the SFC limit | 54 | Link REIT becomes Invest with conditions |
| **16. Tracking gap** | F1 is High when the gap is above 1 point and more than twice the fund's yearly charge | 55 | 3151 becomes Hold |

**Next, if approved:** update the reference to version 3, rerun the earlier cases, then run round 3 on new companies. Round 2 changed rules, so the count of clean rounds is still zero.

## Rerun of rounds 1 and 2 under rule version 3 (29 December 2026)

Hans approved all 16 fixes. The reference was updated and frozen as version 3 (SHA-256 `250a18be986bbb89...`). **Round 3 has not started,** as Hans asked.

**This rerun doesn't prove the rules,** because these cases were used to write them.

| Set | Cases | Decisions changed | Unchanged |
|---|---|---|---|
| **Round 1** | 38 | 5 | 33 |
| **Round 2** | 33 | 12 | 21 |
| **Earlier cases in A13** | 15 | 1 | 14 |

Affected cases were recalculated. The others were checked against each new rule, using the figures already in this log.

### Decisions that changed

| Entity | Version 2 | Version 3 | Main reason |
|---|---|---|---|
| **Techtronic** | Hold | **Sell** | -12.7% a year now comes before open questions |
| **Silicon Valley Bank** | Lend with conditions | **No lend** | K8 and K9 (about 94% uninsured) are both High |
| **Missfresh** | Invest with conditions | **Don't invest** | Loses money on every order (M4) |
| **Futu** | Invest | **Invest with conditions** | No completed valuation at its public offer |
| **GigaCloud** | Invest | **Invest with conditions** | Same as Futu |
| **GDS** (A13) | No lend | **Lend with conditions** | Two High families no longer reject an ordinary borrower |
| **Kerry Properties** | No lend | **Lend with conditions** | Without interest income: L16 0.55x, L17 2.03x |
| **HKBN** | No lend | **Lend with conditions** | L16 2.21x, L17 2.72x |
| **Bank of East Asia** | Lend with conditions | **Lend** | Low but positive ROE is only a Warning for lenders |
| **Vitasoy** | Hold | **Sell** | At the 8% floor: HK$9.5, or -18.3% a year |
| **Smart Share Global** | Invest | **Invest with conditions** | No completed valuation at its public offer |
| **Zhangmen** | Invest with conditions | **Don't invest** | Two High families: no cash of its own after prepaid tuition, and a regulator's fine |
| **Boqii** | Invest | **Invest with conditions** | S8 High, and no completed valuation |
| **Duolingo** | Invest | **Invest with conditions** | No completed valuation at its public offer |
| **Airport Authority bond** | Sell | **Buy** | Judged on B1, about 37x. L17 is 1.85x with the money it had just raised |
| **Lai Sun bond** | Hold | **Sell** | Spread above 10 points, using the January 2024 price |
| **Premia STAR50 (3151)** | Buy | **Hold** | F1 -1.54 pts is more than twice the 0.58% charge |
| **Link REIT** | Don't invest | **Invest with conditions** | Borrowing is 26% of assets. Only the 30.2% discount is High |

### Checks that didn't change a decision

- **Fairwood:** 32.9% a year at the 8% floor. Still Hold, because E5 is High and there is no second method.
- **Value at 0% starting growth:** ASMPT gives HK$97.9 and Hold, against Sell in the main result. Pop Mart gives HK$8.8 and Sell, against Hold. Both now carry Medium confidence at most. Man Wah and Li Ning stay Sell either way.
- **Western Alliance:** still Lend. K9 is about 55%, a capped Warning.
- **Credit Suisse:** still No lend. Its ROE was negative, so K6 stays High beside K7.
- **Emperor:** still No lend. The auditor's warning now also shows as High.
- **Interest income in EBITDA:** only Kerry's figure was corrected. The other lender figures weren't checked for it. The strong cases have wide margins, and the failing ones already fail.
- **Tencent** is still not recalculated before working capital.

### New problems for round 3 (no rule changed)

| # | Type | Problem | Evidence |
|---|---|---|---|
| **56** | Gap | A company has no beta at its public offer, so the listed equity test can't be completed. Every offer is capped at "Invest with conditions" | Duolingo and Futu get the same decision as Smart Share and Boqii |
| **57** | Untested | No share has ever been rated Buy | 10 shares so far, counting Li Ning and Tencent |

**One detail changed while writing:** a failed core test now also comes before unconfirmed news. Otherwise a rumour could lift a share from Sell to Hold, which contradicts A2.5.

**Status:** version 3 is frozen, round 3 is waiting for Hans, and the count of clean rounds is zero.


## Rule version 4: loan periods (29 December 2026)

Hans approved adding the loan periods, four rules (T1 to T4) and a checked SME definition. The reference is frozen as version 4 (SHA-256 `c1d11b1d0c336e7b...`). **Round 3 has not started.**

**Earlier lending decisions don't change.** None of those cases had a loan amount or purpose, so T1 to T4 are skipped and the decisions cover the borrower only.

### Trial runs of T3

Company figures are real and come from round 2. **Every loan below is invented**, and so is the start-up. Years after the first are estimates, because later debt repayments weren't collected.

| Borrower | Invented loan | Weakest year, business cash only | Weakest year, with cash held | Result under T3 |
|---|---|---|---|---|
| **Johnson Electric** | US$100m, 5 years, 5% | 5.72x | Not needed | Passes |
| **HKBN** | HK$500m, 5 years, 6% | 1.90x | Not needed | Passes. Its other conditions stay |
| **Kerry Properties** | HK$1,000m, 5 years, 5% | 0.12x | 3.10x | Lend with conditions |
| **Emperor International** | HK$300m, 5 years, 6% | 0.02x | Runs out in year 1 | No lend, same as before |
| **Start-up** (HK$40m cash, burns HK$10m a year) | HK$10m, 3 years, 8% | Negative | 0.66x | Fails at 3 years |
| **Same start-up** | HK$10m, 2 years, 8% | Negative | 2.69x | Lend with conditions, 2 years |

These runs show that the formula works. They don't prove the rules.

### Problems found (no further rule changed)

| # | Type | Problem | Evidence |
|---|---|---|---|
| **58** | Solved before the freeze | T3 clashed with version 3's fix 1. Counting only yearly business cash fails every borrower with L16 below 1.00x | Kerry. Cash held now counts, but leads to conditions |
| **59** | Gap | A new company set up by a strong group counts as a business under 1 year old, so the answer is No lend | No case yet. Test in round 3 |
| **60** | Untested | T1 to T4 on a real loan request, SME or start-up borrower | Accounts are rarely public |

## Full reread of version 4 (29 December 2026)

- **Read:** the whole reference, start to finish. **Recalculated:** the worked examples in A3.10, A7.2 and A13. All match.
- **Links:** 175 tested. 141 opened, none is dead (no 404). 29 refuse automated visits, 1 limits them, and 4 HKICPA pages didn't connect. A person should open those 34. The 3 Li Ning report links weren't tested.
- **Text corrected, no rule changed:** listed in C5 of the reference. Saved as `finance_reference_v4_corrected_2026-12-29.md` (SHA-256 `a1d07a2ad042d228...`).

| # | Type | Problem | Proposed answer, not applied |
|---|---|---|---|
| **61** | Gap, affects the code | High findings from rules (late report, founder deal, IP, audit opinion) belong to no family | Add one family for every goal: Rules and governance |
| **62** | Gap, affects the code | N3 for lenders doesn't say if K6's lender rule applies | Apply it: High only if ROE is negative |

## Rule version 5: SME and corporate applications, and two rule gaps (29 December 2026)

Hans approved the five SME and corporate suggestions, the two document lists and the answers to problems 61 and 62. Frozen as version 5 (SHA-256 `8419346f0fb94785...`).

**Earlier decisions don't change.** No earlier borrower was an SME application. Cases with a High finding from a rule or a news event were checked for problem 61 (WeWork, Emperor, New World's bond, Zhangmen), and five insurers for problem 62. The other cases weren't recalculated.

# Round 3

## Fixed before looking at figures (29 December 2026, rule version 5)

**Why these:** round 3 must test the newest rules, so it leans towards SME borrowers, a start-up borrower, a shares case with rule findings, an insurer and a private fund that is still open. None was used before.

| Goal | Entity | Test date | Invented request |
|---|---|---|---|
| **SME borrower** | Top Win International (watch trader) | Final US listing prospectus. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use, no collateral |
| **SME borrower** | WellChange Holdings (software) | Same | Same |
| **SME borrower** | Masonglory (building works) | Same | Same |
| **Start-up borrower and investment** | Regencell Bioscience | Final US listing prospectus, July 2021 | HK$5m, 3 years, 8% |
| **Corporate borrower** | Hysan Development | 31 March 2025 | HK$1,000m, 5 years, 5%, general use |
| **Corporate borrower** | Road King Infrastructure | 30 April 2025 | HK$500m, 5 years, 8%, general use |
| **Shares** | Stella International | 28 March 2024 | n/a |
| **Shares, with rule findings** | AGBA Group | 10-K for 2023 | n/a |
| **Insurer borrower** | FWD Group | Latest full year before 31 March 2026 | n/a |
| **Bank borrower** | New York Community Bancorp | 1 February 2024 | n/a |
| **Private fund, still open** | Partners Group Private Equity (Master Fund) | Latest report | Professional investor |

**Rules for this round**
- If a document can't be read, the item is "not found". The entity isn't swapped after its figures are seen.
- SEC's website refuses automated visits, so US filings are read only through search extracts. This is a limit of the round.
- Problems are logged and no rule is changed until the round ends.

## Round 3 results (rule version 5, no rule changed)

| Entity | Main numbers | Rules, news and gaps | Decision | Looks right? |
|---|---|---|---|---|
| **New York Community Bancorp** | K1 9.10%, against 7.0% (US 4.5% + 2.5% minimum stress buffer, assumed). K4 0.51%. K5 57.5%. Deposits down 1.6% in the quarter. Profit for the year US$2.4bn, including a US$2.2bn one-off gain | Quarterly loss of US$252m, dividend cut from US$0.17 to US$0.05, Moody's review at Baa3. None is High in our lists. K8 and K9 not found | **Lend** | **No.** Moody's cut it to junk days later, then it disclosed a material weakness |
| **FWD Group** | N1 265%. ROE 1.6% (US$104m / average US$6,313m), so N3 is a Warning. Before version 5 it would have been High if the gap was above 3 points | Planned CFO change: Medium. No High event found | **Lend** | Yes |
| **Hysan** | L16 1.89x (Downside 1.20x). L17 3.12x with committed lines. L1 0.56x, a Warning by the refinancing exception. L2 2.04x, L13 2.07x. L3 9.8x and L4 10.7x: High. L8 49.9%. L9 32.1%. T3 1.56x in year 1 | Baa2 and BBB. No High event found | **Lend with conditions** | Yes. Fitch's own warning line is 2.0x interest cover |
| **Road King** | Loss HK$4.12bn. Cash HK$4.27bn against HK$2.91bn due in a year. EBITDA and interest not found | Perpetual coupons suspended since November 2024 and debt already extended, both from press reports | **No lend for now** | Yes. It suspended offshore debt payments in August 2025 |
| **Regencell, loan** | No revenue. Cash US$0.31m, burn about US$0.06m a month. T3 fails in every year | Going concern warning | **No lend** | Yes |
| **Regencell, investment** | S1 5.0 months: High | Going concern warning and founder loans: one High in Rules and governance | **Don't invest** | Yes. Still no revenue found in later filings read |
| **AGBA** | Net loss US$49.2m, operating cash -US$42.3m, own cash US$1.9m. Interest cover: High | Going concern: High in Rules and governance. The new family works | **Sell** | Yes on the accounts. Later share price not checked |
| **Stella** | P/E 9.0x. E1 1.63x, E4 1.35x, E5 1.79x. DCF HK$23.0 against HK$12.48. Discount rate 8% (floor). Beta 0.36 | No High finding. Only two usable peers found, and four are needed, so one method only | **Hold** | Cautious. Price plus dividends rose about 47% in the next year |
| **Partners Group fund** | Last withdrawal round: about US$2.2bn asked, about a third paid | Withdrawal limits: High. Valuation age and TVPI not found | **Don't invest for now** | Yes, but partly for the wrong reason (problem 67) |
| **WellChange (SME)** | Net profit US$0.94m, operating cash US$0.80m, bank debt US$0.50m. T3 about 4.8x, or 1.5x after all its investing cash. Year 1, estimate | Auditor's report, cash and staff numbers not read | **No lend for now** | Not a full test |
| **Masonglory (SME)** | Net profit US$1.30m, but operating cash **-US$1.45m and -US$1.67m** in two years. T3 14.5x on profit. Largest customer 61% | Same gaps | **No lend for now** | Not a full test |
| **Top Win (SME)** | 7 staff. Bank debt US$7.9m, of which US$2.6m is due in a year. Earnings not found | Owner's personal guarantee already used for its bank loans | **No lend for now** | Not a full test |

**The three SMEs aren't full tests.** SEC's website refused my requests, so I had search extracts only. The open questions come from my access, not from the companies. The type check, SME application, loan period and T3 steps could be tried. The document lists and the bank statement method couldn't.

**Regencell, AGBA, Road King, the private fund and part of NYCB's news** also rest on search extracts. Hysan, FWD, Stella and NYCB's ratios come from the companies' own documents.

### Problems found

| # | Type | Problem | Seen in | Proposed fix, not applied |
|---|---|---|---|---|
| **63** | Wrong result | K7 looks only at the full year, and one-off gains hide a bad quarter | NYCB | K7: a loss in the latest quarter is a Warning. With a dividend cut of half or more, it is High. Leave one-off gains out of K6 and K7 |
| **64** | Gap | A review for downgrade at the lowest investment grade isn't in the news list | NYCB | Add it as High |
| **65** | Gap | Lending ratios use EBITDA. Nothing warns when profit doesn't turn into cash | Masonglory | New lender check L18, operating cash before interest: negative in the latest year is a Warning, negative two years in a row is High |
| **66** | Unclear | Hong Kong SME loans often have a "repayable on demand" clause, so the accounts show all of the debt as due now | WellChange | Use the agreed schedule for L1, L17 and T3. Also show the result if the bank asks for everything back |
| **67** | Rule doesn't fit | A fund that never closes has no DPI or TVPI, so that question can never be answered | Partners Group | For such funds, ask for the net yearly return since launch instead |

**With 63 and 64, NYCB would become No lend** (two High families). Earlier cases must be rerun before any fix is accepted.

**Round 3 isn't a clean round.** The count of clean rounds stays at zero.

**Sources:** [Hysan 2024 report](https://www.hysan.com.hk/app/uploads/2025/03/Hysan-2024-Annual-Report-Eng.pdf), [FWD 2025 results](https://www.fwd.com/files/v3/assets/blt7159ee3244a0ea01/blt4e24e44260a1987a/69b6571c31f53c1bf169a94a/FWD_Group_Holdings_Limited_Annual_Results_Announcement_2025_EN.pdf), [NYCB Q4 2023 results](https://s203.q4cdn.com/110803960/files/doc_financials/2023/q4/NYCB-4Q-2023-Earnings-Release-FINAL.pdf), [Moody's review of NYCB](https://sg.finance.yahoo.com/news/moodys-puts-york-community-bancorp-010245478.html), [Stella 2023 report](https://www.stella.com.hk/sites/default/files/publications/financial-reports/en/2023/Annual_Report_2023_Eng_en.pdf), [Road King, Guandian](https://www.guandian.cn/article/20250321/475352.html), [Road King default, 36Kr](https://eu.36kr.com/en/p/3422307402042761), [Partners Group fund](https://www.privateequitywire.co.uk/partners-group-us-evergreen-fund-faces-2-2bn-withdrawal-requests/), [Regencell prospectus](https://www.sec.gov/Archives/edgar/data/1829667/000121390021037613/ea144370-424b4_regencellbio.htm), [AGBA 10-K](https://www.sec.gov/Archives/edgar/data/1769624/000121390024027225/ea0202484-10k_agba.htm), [WellChange](https://www.sec.gov/Archives/edgar/data/1990251/000121390024011574/ff12024_wellchange.htm), [Masonglory](https://www.sec.gov/Archives/edgar/data/2020228/000121390025069393/ea0249730-20f_masonglory.htm), [Top Win](https://www.sec.gov/Archives/edgar/data/2033515/000121390025028008/ea0210397-14.htm)

**Status notes updated in the finance reference after round 3.** No formula, level or decision rule changed. Copy: `finance_reference_v5_after_round3_2026-12-29.md`.

# Rule version 6: five fixes from round 3 (30 December 2026)

Dixon approved the five fixes (63 to 67). **Hans still has to confirm them.** Frozen as version 6 (SHA-256 `70dbd0877959ab03...`, commit `dcddc3f`). The file changed after round 4, when only status notes, sources and the Tencent example were updated. Changes are listed in C1 of the reference.

## Rerun of earlier cases under version 6

**This rerun doesn't prove the rules,** because these cases were used to write them.

**What was rerun:** only cases that a fix can reach. Fixes 63 and 64 reach the nine banks. Fix 65 reaches ordinary borrowers. Fix 66 reaches borrowers with loans the bank can call back. Fix 67 reaches the Partners Group fund. Shares, bonds, cash, gold and other funds don't use these rules.

**SEC filings now open.** SEC asks automated visitors for a contact email, and Dixon gave one for this. So the three SMEs from round 3 now have full tests on their audited accounts.

### Decisions that changed

| Entity | Version 5 | Version 6 | Main reason |
|---|---|---|---|
| **New York Community Bancorp** | Lend | **No lend** | Two High families. Stability: quarterly loss of US$252m with a dividend cut from US$0.17 to US$0.05. Recent events: Moody's review at Baa3. Without the US$2.2bn gain, yearly profit is about US$0.1bn to US$0.2bn |
| **WellChange** (SME) | No lend for now | **Lend with conditions** | First full test. See below |
| **Masonglory** (SME) | No lend for now | **Lend with conditions** | First full test. L18 High |
| **Top Win** (SME) | No lend for now | **No lend** | First full test. T3 fails on every allowed schedule |
| **Partners Group fund** | Don't invest for now | **Invest with conditions** | Return since launch is published, so only the withdrawal limit is High |

### The three SMEs on full papers

Invented loan as fixed for round 3: HK$3m, 5 years, 6%, monthly. US$ thousand unless stated.

| | WellChange | Masonglory | Top Win |
|---|---|---|---|
| **Document** | Final prospectus, 2 Oct 2024 | Final prospectus, 8 Jul 2025 | Final prospectus, 2 Apr 2025 |
| **Figures used** | Year 2023 | 12 months to Sep 2024 | 12 months to Jun 2024 |
| **Staff** | 6 | 10 | 7 |
| **EBITDA** | 1,370 | 1,797 | **-55** |
| **Interest** | 17 | 2 | 311 |
| **Debt due, agreed schedule** | 65 | 1,969, owed to directors with no schedule | 1,149 |
| **Free cash** | 13 | 526 | 1,660 |
| **L16** | 54.8x | Above 100x | -0.18x, High |
| **L17** | 1.58x. **0.99x if the bank asks for everything** | 1.15x, Warning. Downside 0.97x | 1.10x, Warning |
| **L5** | 0.20x, High | 0.27x, High | 1.45x |
| **L18** | 814, then 1,182 the year before: Healthy | **-1,689 and -1,449: High** | 2,806, from selling stock |
| **T3, weakest year** | 4.6x | 0.84x, or 1.10x with cash held | -0.11x |
| **Auditor** | Going concern doubt: High | Clean | Clean |
| **Decision** | **Lend with conditions** | **Lend with conditions** | **No lend** |
| **What happened next** | 2024: loss of US$0.43m, operating cash -US$0.32m | Year to Mar 2025: operating profit US$1.50m, operating cash US$3.39m | 2024: loss of US$0.04m, operating cash -US$0.46m |

- **Conditions for WellChange:** the owner's guarantee, more cash in the bank, and proof that HSBC won't call its loan. That loan is under the government-backed scheme and is already guaranteed by the owner.
- **Conditions for Masonglory:** the owners' guarantee, and a signed promise that the directors won't take their US$1.97m back before our loan is repaid. On its March 2024 accounts alone, L17 is 0.54x and T3 fails, so the answer would be No lend.
- **Round 3's figures for Masonglory were older.** They came from search extracts of the two years to March 2024.
- **Estimates:** WellChange's tax is the tax charge. Its capital spending includes software it paid for in advance. Top Win's interest in later years is approximate. News was not searched again for the three SMEs.

### Cases that didn't change

| Case | Check | Result |
|---|---|---|
| **Sun Hung Kai Properties** | L18: net operating cash HK$38.1bn and HK$24.5bn | Healthy. Still **Lend** |
| **Johnson Electric** | L18: US$448m and US$582m after interest | Healthy. Still **Lend** |
| **Cathay (2019), CLP, Hysan, GDS** | L18: all positive in both years, except that GDS's 2024 figure wasn't separated | No change |
| **MTR, Kerry, HKBN** | L18 not checked. Kerry's 2024 figure wasn't found on an allowed site | Can't change: they already have conditions, and an ordinary borrower isn't rejected by L18 |
| **Country Garden, New World, Emperor** | L18 not found: their results announcements have no cash flow statement | Still **No lend** by the core test |
| **Road King, Regencell** | L18 can't make the result better | No change |
| **HSBC** | Without the US$4.8bn Canada gain, ROE is about 10.7%, not 13.6% (estimate). Latest quarter: profit of US$0.6bn after tax | Still **Lend** |
| **Standard Chartered** | Latest quarter: profit of US$526m. Dividend up 37% | Still **Lend** |
| **Bank of East Asia, Dah Sing** | Second half 2024: profits of about HK$2.5bn and HK$0.66bn (year less first half). Dividends up | Still **Lend** |
| **Western Alliance** | Latest quarter: profit of US$293m | Still **Lend** |
| **Credit Suisse** | The new K7 test also fires: loss of CHF 1.39bn in the last quarter of 2022, dividend halved from CHF 0.10 to CHF 0.05 (search extracts). K7 was already High | Still **No lend** |
| **Hang Seng, Silicon Valley Bank** | The new K7 test wasn't run. Their High findings stay | No change |

No earlier case in this log was recorded as under review at BBB- or Baa3, apart from NYCB. The older news searches were not repeated.

### Partners Group fund, details

- **Net yearly return since launch:** 9.4% for Class A, from 31 December 2016 to 31 March 2026. For Class I the fund gives 10 years only: 10.2%.
- **Withdrawals, official filing of 29 October 2026:** holders asked for US$2,208.8m. The fund accepted US$728.4m, or 33%.
- **Borrowing:** US$246m against net assets of US$13.8bn, about 2%.
- **Condition:** the buyer accepts that money may take years to come out.

### New problems found (no rule changed)

| # | Type | Problem | Evidence | Proposed answer, not applied |
|---|---|---|---|---|
| **68** | Wrong result | The stress test cuts EBITDA by 20%. If EBITDA is negative, that makes the result better | Top Win: L16 goes from -0.18x to -0.14x in the Downside case | If EBITDA is negative, make the loss 20% bigger (35% in the Severe case) |
| **69** | Gap | Money owed to directors has no schedule, so it all counts as due now. Banks usually ask the owners to sign that it stays in | Masonglory: US$1.97m of its debt | Leave out an owner's loan if a signed agreement ranks it behind ours. Until then it counts, and the signature is the condition |
| **70** | Unclear | N3 for insurers says "same test as K6". Version 6 takes one-off gains out of K6, but Dixon approved that for banks only | Reading the rules | Decide if N3 follows. Until then N3 uses reported profit |
| **71** | Gap | A fund that never closes can no longer fail the core test, even if it has lost money since launch | Reading the rules | Below 0% a year since launch, after three years or more, fails the core test |

**Sources:** [WellChange, final prospectus](https://www.sec.gov/Archives/edgar/data/1990251/000121390024084652/ea0201626-09.htm), [WellChange 2024 report](https://www.sec.gov/Archives/edgar/data/1990251/000121390025044576/ea0239213-20f_wellchange.htm), [Masonglory, final prospectus](https://www.sec.gov/Archives/edgar/data/2020228/000121390025062117/ea0207245-17.htm), [Masonglory report to March 2025](https://www.sec.gov/Archives/edgar/data/2020228/000121390025069393/ea0249730-20f_masonglory.htm), [Top Win, final prospectus](https://www.sec.gov/Archives/edgar/data/2033515/000121390025028008/ea0210397-14.htm), [Top Win 2024 report](https://www.sec.gov/Archives/edgar/data/2033515/000121390025042060/ea0239805-20f_topwin.htm), [Partners Group fund, yearly report](https://www.sec.gov/Archives/edgar/data/1447247/000139834426010605/fp0098460-3_ncsr.htm), [its half-year report](https://www.sec.gov/Archives/edgar/data/1447247/000139834426021520/fp0101379-1_ncsrs.htm), [its withdrawal result](https://www.sec.gov/Archives/edgar/data/1447247/000139834426019017/fp0101556-1_sctoia.htm). Bank of East Asia and Dah Sing half-year figures are from search extracts of their results. Other figures come from the documents listed in earlier rounds.

# Round 4

## Fixed before looking at figures (30 December 2026, rule version 6)

**How they were chosen.** None was used before. The SMEs follow a neutral rule: the latest first-time US listings of companies based in Hong Kong with fewer than 50 staff, from SEC's search. Only the listing type and staff numbers were looked at. Advance JV has 63 staff, so it tests the line between SME and corporate.

| Goal | Entity | Test date | Invented request |
|---|---|---|---|
| **Corporate borrower** | HKT (6823) | 31 March 2025 | HK$1,000m, 5 years, 5%, general use |
| **Corporate borrower** | Swire Properties (1972) | 31 March 2025 | Same |
| **Corporate borrower** | Chow Tai Fook Jewellery (1929) | 31 July 2025 | Same |
| **Corporate borrower** | Shui On Land (0272) | 30 April 2025 | HK$500m, 5 years, 8%, general use |
| **Unlisted, 63 staff** | Advance JV Group (building works) | Final prospectus, 1 September 2026. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| **SME borrower** | GreenVector Holdings | Final prospectus, 1 July 2026. Same | Same |
| **SME borrower** | Green Circle Decarbonize Technology | Final prospectus, 13 January 2026. Same | Same |
| **SME borrower** | JM Group. Acco Group if JM has 50 staff or more | Final prospectus, 11 December 2025 (Acco: 17 October 2025). Same | Same |
| **Bank borrower** | Nanyang Commercial Bank | 30 April 2025 | n/a |
| **Bank borrower** | Chong Hing Bank | 30 April 2025 | n/a |
| **Bank borrower** | PacWest Bancorp (US) | 28 February 2023 | n/a |
| **Insurer borrower** | Asia Financial Holdings (0662) | 30 April 2025 | n/a |
| **Insurer borrower** | Manulife Financial | 31 March 2026 | n/a |
| **Shares** | Samsonite (1910) | 28 March 2024 | n/a |
| **Shares** | Crystal International (2232) | 28 March 2024 | n/a |
| **Shares, bank** | BOC Hong Kong (2388) | 31 March 2025 | n/a |
| **Start-up** | MoneyHero (Hong Kong) | 13 October 2023 | n/a |
| **Start-up** | Oddity Tech | 19 July 2023 | n/a |
| **Start-up** | Onion Global | 7 May 2021 | n/a |
| **Bond** | HKT US dollar bond due 2029 | 31 March 2025 | Professional investor, held to maturity |
| **Bond** | Shui On Development US dollar bond due 2026 | 30 April 2025 | Same |
| **ETF** | Vanguard S&P 500 ETF (3140) | Latest factsheet | n/a |
| **Active fund** | Fidelity Greater China Fund | Latest factsheet | n/a |
| **Cash** | WeLab Bank, 3 months | December 2026 | HK$1,000,000, full protection not needed |
| **Cash** | Bank of East Asia, 3 months | December 2026 | Same |
| **Gold** | Luk Fook gold bar | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target |
| **Gold** | ICBC (Asia) paper gold | December 2026 | Same |
| **Private fund, never closes** | Hamilton Lane Private Assets Fund | Latest report | Professional investor |
| **REIT** | Fortune REIT (0778) | 29 December 2026 | Same |

**Peers, fixed now.** Samsonite: VF, Tapestry, Columbia Sportswear, Levi Strauss, Prada. Crystal: Shenzhou International, Eclat Textile, Makalot, Gildan, Regina Miracle. BOC Hong Kong: Hang Seng Bank, HSBC, Bank of East Asia, Dah Sing Banking, Standard Chartered.

**Rules for this round**
- A company is replaced only if its documents can't be opened at all, and before any figure is seen. The reason is logged.
- Problems are logged. No rule changes until the round ends.
- HKEX sites and mirror copies aren't opened.

**Limit known in advance:** the later history of Shui On, PacWest, Onion and MoneyHero is partly known, so those choices aren't fully neutral.

## Round 4 results (rule version 6, no rule changed)

**One fund wasn't what the plan said.** Vanguard has left Hong Kong. Stock code 3140 now belongs to the ChinaAMC HK-US AI ETF, launched on 18 March 2026. The fund behind the code was tested, and the mix-up is logged as a lesson: confirm the name, not only the code.

### Lending

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **HKT** | L16 3.59x (Downside 2.04x). L17 2.00x, or 0.83x without bank lines. L8 105%: High. L3 3.01x | **Lend with conditions:** proof that the bank lines are committed | No default found | Yes, cautious |
| **Swire Properties** | L16 3.43x (Downside 2.03x). L17 0.79x. L3 5.33x: High. L8 16%. T3 passes for 2 years with cash, fails for 3 to 5 | **Lend with conditions:** 2 years at most | No default found. Moody's A2, Fitch A | Too strict |
| **Chow Tai Fook Jewellery** | L16 11.7x. L17 0.92x and T3 1.17x in year 1, both counting HK$8.8bn of bonds sold in June 2025. L8 48% | **Lend with conditions** | No default found | Yes, but only because of the bond sale. Without it T3 is 0.74x: No lend |
| **Shui On Land** | L16 1.35x (Downside 0.82x). L17 0.71x. L3 8.2x: High. T3 at most 0.85x in year 1 | **No lend** | Loss of RMB1.78bn in 2025. Refinanced its 2026 notes at 9.75% in January 2026 | Yes |
| **Advance JV** (63 staff) | L16 6.7x. L17 0.55x. L18 -0.55m: Warning. T3 0.55x | **No lend** | Too recent | Partly. US$1.04m of its debt is owed to its owner, with no repayment date. If that ranks behind ours, T3 is 1.24x and it becomes Lend with conditions |
| **GreenVector** (SME) | L16 416x, L17 2.8x, T3 4.5x. L18 Healthy. About 80% of sales go to its own affiliate | **Lend with conditions:** owner's guarantee | Operating profit fell 91% in the year to March 2026 | Yes, but nothing flagged the affiliate sales |
| **Green Circle** (SME) | EBITDA -HK$0.2m, L16 -0.09x, L17 0.05x. Going concern doubt. Losses ten years in a row | **No lend** | Loss doubled. NYSE American began delisting it in November 2026 | Yes |
| **JM Group** (SME) | L16 4.70x, L17 0.63x, T3 0.65x. **Without a HK$10.3m release of bad-debt provisions:** L16 1.39x, L17 0.41x, T3 0.44x. Negative equity and going concern doubt. HK$43.6m of trade finance counts as due | **No lend** | Year to September 2025, which overlaps the tested year by six months: profit HK$18.7m, of which about HK$13.8m before tax was provisions released. Operating cash HK$16.2m | Not clear |

### Banks and insurers (lender goal)

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **Nanyang Commercial Bank** | K1 14.55%, K2 213%, K3 144%, K4 2.82% (Warning), K5 34.8%, ROE 4.8% (Warning). K8 close to 0%. K9 not found. Second half profit HK$1.8bn | **Lend** | Not checked | Yes |
| **Chong Hing Bank** | K1 15.82%, K4 3.14% impaired (Warning), K5 33.2%, ROE 3.55% (Warning). K2 and K3 don't apply: liquidity maintenance ratio 66.5%. K8 0%: its bonds held at cost are worth more than their book value. K9 not found. Second half profit HK$0.53bn | **Lend** | No default found. Moody's cut it one notch to Baa2, probably on 26 July 2024, before the test date (search extract): Medium, so no change | Yes |
| **PacWest Bancorp** | K1 8.70% against 7.0% (Warning). K8 33% (Warning). K9 52% (Warning\*). K5 51% (Warning). Deposits -0.8% in the quarter | **Lend** | Shares collapsed in March 2023. Merged into Banc of California in late 2023 | **No.** Too soft |
| **Asia Financial** | Net profit HK$647m. N1, N2 and the audit opinion not found, because its site shows an anti-robot check. Two critical questions are open, so confidence is Low | **No lend for now** | Profit rose 63% in 2025 | Not a full test |
| **Manulife** | N1 136% on Canada's own scale (Warning). ROE 12.0%, above its cost of equity | **Lend** | Fitch affirmed it in July 2026 | Yes |

### Shares

| Entity | Main numbers | Decision | Price one year later | Looks right? |
|---|---|---|---|---|
| **Samsonite**, HK$29.60 | DCF HK$99, or HK$28 at 0% growth. L8 104%: High. Only 3 usable peers | **Hold** | HK$18.52, -37% | Yes |
| **Crystal International**, HK$3.20 | P/E 7.1x. DCF HK$6.9, 40% a year. Peers HK$9.9. No High finding | **Hold**, only because its audit opinion and share pledges couldn't be read | HK$6.18, +93% | **First share whose numbers earn a Buy** |
| **BOC Hong Kong**, HK$31.40 | Fair P/B 1.94x, so HK$62.0. Peers' median P/B about 0.8x against its own 0.98x: methods disagree | **Hold** | HK$42.80, +36% | Too cautious |

### Start-ups

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **MoneyHero** | S1 20 months. S5 43% (Warning). As a listed share: operating loss (High) and L9 190% (High) on its June 2023 accounts | **Don't invest** | US$3.35 to US$1.10 in a year | Yes. After the US$100m it raised at closing, L9 may no longer be High. Then it is Invest with conditions |
| **Oddity Tech**, US$35 | Makes cash. Sales +46%. DCF US$48.6 at 8%, US$29.2 at 11% | **Invest with conditions:** no beta, so no completed valuation | US$40.12, +15% | Yes |
| **Onion Global**, US$7.25 | Makes cash. M4 positive. First quarter 2021: sales down about 7%, value of goods sold down 22.5% | **Invest with conditions:** no completed valuation | About US$1.40. Any change in its share ratio wasn't checked | Too soft |

### Bonds, funds, cash, gold and alternatives

| Entity | Main numbers | Decision | Looks right? |
|---|---|---|---|
| **HKT 3.25% 2029** | Baa2 / BBB. No dated price found, so B1 can't be calculated | **Hold** | Not a full test |
| **Shui On 5.5% 2026** | Unrated: Warning. No dated price found. L17 below 1.00x, L16 above | **Hold** | Not a full test |
| **ChinaAMC HK-US AI ETF (3140)** | F3 9.1%, F5 HK$545m (Warning). Under one year old, so no F1. F4: it charges 1.40% a year. Two similar funds charge 1.40% and 0.99%, so it is about 0.2 points above their middle: at most a Warning. Custodian: Citibank | **Buy** | Not certain: no one-year record, and the charges are from search extracts |
| **Fidelity Greater China Fund** | F6: -8.9% over five years, index +27.0%: High. F3 at 10% | **Hold** | Yes |
| **WeLab Bank, 3 months** | 3.15%. HK$200,000 above the limit | **Deposit with conditions** | Yes |
| **Bank of East Asia, 3 months** | 3.05%. HK$200,000 above the limit | **Deposit with conditions** | Yes |
| **Luk Fook gold, 1 tael** | HK$37,146 against a gold value of about HK$33,480: G1 +10.9%, High. Selling back loses 13% | **Hold** | Yes |
| **ICBC (Asia) paper gold** | No handling fee. The gap between its buying and selling price isn't published | **Buy** | Not a full test |
| **Hamilton Lane Private Assets Fund** | Net yearly return since launch 15.4% (Class I), 14.4% (Class R). Bought back every share offered so far, from a third-party summary. Borrowing about 1% | **Invest** | Yes. Fix 67 works |
| **Fortune REIT**, HK$4.43 | Net asset value HK$12.21: A2 64% discount, High. Borrowing 26.9% | **Invest with conditions** | Yes |

### Did the rules work?

**29 cases, all with one decision.** Six aren't full tests (Asia Financial, Crystal, both bonds, the new ETF and ICBC). Of the other 23, **17 look right.** JM isn't clear. The other five don't: Swire (too strict), Advance JV (partly), PacWest (too soft), BOC Hong Kong (too cautious) and Onion (too soft).

**"What happened next" isn't always later.** For JM, GreenVector, Masonglory and Top Win, the later results cover a period that had already ended by the test date. They were published afterwards.

**Round 4 isn't a clean round.** The count of clean rounds stays at zero.

### Problems found

| # | Type | Problem | Seen in | Proposed fix, not applied |
|---|---|---|---|---|
| **68, seen again** | Wrong result | The stress test improves a negative EBITDA | Green Circle: L16 -0.09x becomes -0.07x | As above |
| **69, confirmed** | Gap | Owners' loans with no repayment date decide the answer | Advance JV | Reworded: run T3, L5 and L17 with and without the owner's loan. If the core test passes only without it, the best decision is Lend with conditions, and the condition is a signed agreement ranking the owner's loan behind ours before any money goes out. If the owner won't sign, it counts in full |
| **72** | **Wrong result** | T3 assumes that every loan from other lenders is repaid from cash. Trade finance and gold loans roll over against stock and unpaid invoices, and strong companies refinance | JM (No lend), Chow Tai Fook (saved by a bond sale), Swire (2 years only) | Two changes to T3. **a)** For trade and gold loans, count interest only, up to the value of the stock and unpaid invoices behind them. **Only if L16 is 1.00x or more,** otherwise a loss-making trader such as Top Win would pass. **b)** If L16 is 1.50x or more in the Downside case and L8 is Healthy, leave out repayments to other lenders and add a refinancing plan as a condition |
| **73** | Wrong result | K9's Warning doesn't count towards "three Warnings make one High" | PacWest. Western Alliance in round 2 had the same pattern | Let K9's Warning count. Both would become Lend with conditions |
| **74** | Gap | Nothing asks how much is sold to companies under the same owner | GreenVector: about 80% of sales, then profit fell 91% | Show the share for every borrower. Above half is High |
| **75** | Gap | A private company just above 50 staff counts as corporate, so no rule asks for its owner's guarantee, though every bank asked for one | Advance JV | Ask for it from any unlisted company run by its owner |
| **76** | Poor judgement | The fair price-to-book formula has no floor, and a low beta raises the value by about a third | BOC Hong Kong: 6.8% gives HK$62.0, 8% gives HK$46.6 | Use the same 8% floor as the DCF |
| **77** | Gap | Falling sales in the latest quarter raise no finding for a start-up | Onion | A fall against the same quarter last year is a Warning |

**Evidence on older open points**
- **#56, beta at a public offer:** Oddity shows how much it matters. Its yearly return is 20% at an 8% rate and 4.5% at 11%. An industry average beta would settle it.
- **#57, no Buy yet:** Crystal's figures pass both methods. **A person can open its 2023 annual report and check the audit opinion and share pledges.** If both are clean, it is the first Buy.

### Limits

- **Estimates:** later years of interest and repayments in T3, HKT's interest on leases, Shui On's yearly spending, and capital spending at Swire, which includes its share of joint ventures.
- **Crystal** rests on its own five-year summary and Yahoo Finance, because its site links its reports to a mirror that isn't allowed.
- **Peer figures, betas and prices** are from Yahoo Finance. Gold prices are from a comparison site. Deposit rates are from two comparison sites.
- **News** was searched for every company except JM, Advance JV and the funds, mostly with one search each. The search found nothing on JM. "No default found" isn't proof.
- **Hang Seng Bank** left the exchange, so its price wasn't available. BOC Hong Kong's peer median uses four banks and an estimate for the fifth.
- **Not tested:** L10, L12, L14, L15 and the trend flag for most borrowers, and the bank statement method.
- **One formula from A13.6 now has a real check:** Fidelity publishes an information ratio of -1.49, and ours gives -1.51 from its rounded figures.

**Sources:** [HKT 2024 report](https://www.hkt.com/api-service/assets/e01-2024%20Annual%20Report.pdf), [Swire Properties 2024 report](https://ir.swireproperties.com/en/ir/reports/ar2024.pdf), [Chow Tai Fook 2025 report](https://www.ctfjewellerygroup.com/content/dam/ctfjewellerygroup/ir/financial-report/ar2025_en.pdf), [its bond sale](https://www.cliffordchance.com/news/news/2025/07/clifford-chance-advises-on-chow-tai-fook-jewellery-s-hk-8-8-bill.html), [Shui On Land 2024 report](https://www.shuionland.com/pic/20250423/202504230717144739.pdf), [Advance JV](https://www.sec.gov/Archives/edgar/data/2089447/000149315226040933/form424b4.htm), [GreenVector](https://www.sec.gov/Archives/edgar/data/2078037/000149315226031463/form424b4.htm), [Green Circle](https://www.sec.gov/Archives/edgar/data/1926293/000149315226002087/form424b4.htm), [its delisting](https://s2.q4cdn.com/154085107/files/doc_news/NYSE-American-to-Commence-Delisting-Proceedings-Against-Green-Circle-Decarbonize-Technology-Limited-GCDT-2026.pdf), [JM Group](https://www.sec.gov/Archives/edgar/data/2049717/000121390025120247/ea0226195-17.htm), [its 2025 report](https://www.sec.gov/Archives/edgar/data/2049717/000121390026014380/ea0275514-20f_jmgroup.htm), [Nanyang 2024 report](https://vpr.hkma.gov.hk/statics/assets/doc/100060/ar_24/ar_24.pdf), [Chong Hing 2024 report](https://vpr.hkma.gov.hk/statics/assets/doc/100039/ar_24/ar_24_eng.pdf), [PacWest 2022 report](https://www.sec.gov/Archives/edgar/data/1102112/000162828023005257/pacw-20221231.htm), [Manulife 2025 results](https://www.sec.gov/Archives/edgar/data/1086888/000108688826000007/a4q25pressrelease.htm), [BOC Hong Kong 2024 report](https://www.bochk.com/dam/bochk/desktop/top/aboutus/ir/docs/finreport/bochkholdings/2024ar/e101_fullset.pdf), [Crystal five-year summary](https://ir.crystalgroup.com/en/about/summary.php), [MoneyHero prospectus](https://www.sec.gov/Archives/edgar/data/1974044/000119312523242470/d497333d424b3.htm), [Oddity prospectus](https://www.sec.gov/Archives/edgar/data/1907085/000110465923082792/tm223332-38_424b4.htm), [Onion prospectus](https://www.sec.gov/Archives/edgar/data/1829949/000119312521155568/d32788d424b4.htm), [Fidelity factsheet](https://www.fidelityinternational.com/FILPS/Documents/en/current/mf.en.xx.LU0048580855.pdf), [3140 factsheet](https://fsm.global/sg/fsm/admin/etf/factsheet/factsheet_HKEX_3140.pdf), [Hamilton Lane report](https://www.sec.gov/Archives/edgar/data/1803491/000121390026066804/ea0291054-01_ncsr.htm), [Fortune REIT interim results](https://www.fortunereit.com/wp-content/uploads/2026/08/FortuneREIT_2026IR_Announcement_EN.pdf), [deposit rates](https://www.stashaway.sg/en-HK/r/best-hkd-time-deposit-interest-rates-and-offers) and [second list](https://www.syfe.com/hk/magazine/december-time-deposit-interest-rate-hk/), [gold prices](https://www.hkgoldrate.com/en/). Samsonite's results announcement is on its investor site.

# Open items closed after round 4 (30 December 2026)

| Item | Result |
|---|---|
| **HK$500 million SME line** | Confirmed in the final Banking (Capital) Rules: a "small business" has yearly sales of HK$500 million or less, for the company or its whole group. In force since 1 January 2025 |
| **Tencent before working capital** | Working capital added RMB19.2bn in 2023 and took RMB18.5bn in 2022. Without it, cash flow rose 38%, not 89%, so the latest year is used. Value HK$326 against a price of HK$288.90, or 14.4% a year. Still **Hold**, because there is only one method |
| **Official rules not rechecked before** | Nine topics read again at the source, and trading costs from search extracts. All hold. Listed in C4 of the reference |
| **Would the proposed T3 change (72b) let a weak borrower through?** | No. None of the borrowers that later failed or got No lend by the core test would pass it: Country Garden, Cathay in 2020, New World, Emperor and Shui On all have L16 below 1.50x in the Downside case |

## Second review of rounds 3 and 4 (30 December 2026)

Two independent checks read the log, the reference and the review pack again. **No decision changed under version 6.** The corrections are already in the tables above:

- **JM Group:** its profit came mostly from releasing bad-debt provisions, which the first write-up missed. Rule A2.1 asks for both figures.
- **Proposal 72a** would also have let Top Win through, a trader with negative EBITDA. It now needs L16 of 1.00x or more.
- **Proposal 69** didn't say which figure decides. It now does.
- **BOC Hong Kong and Nanyang:** return on equity now leaves out payments to holders of the banks' additional capital.

# Rule version 7: 27 changes (30 December 2026)

Dixon told us that he and Hans approve the ten fixes from round 4 (68 to 77) and 17 smaller choices (78 to 94). **Dixon approved the 17 as a set before the full list was shown to him.** The list was shown right after, so he and Hans can still change any of them. A change would mean that round 5 can't count as clean. Three AI reviewers read the draft and a fourth challenged their findings: 58 of 59 held up. Frozen as version 7 (SHA-256 `432bb8d0c2a25436...`, commit `4ef0c7b`). C1 of the reference lists every change.

## Rerun of earlier cases under version 7

**This rerun doesn't prove the rules,** because these cases were used to write them. Only cases that a change can reach were rerun, using the figures already in this log.

| Entity | Version 6 | Version 7 | Main reason |
|---|---|---|---|
| **Advance JV** | No lend | **Lend with conditions** | Fix 69. T3 is 0.55x with the owner's loan and 1.24x without it. Conditions: the owner ranks behind us and isn't repaid first, and gives a guarantee |
| **JM Group** | No lend | **Lend with conditions** | Fix 72. Its trade loans of HK$43.6m are covered by unpaid invoices of HK$64.4m. Without released provisions, L16 is 1.39x and T3 passes only with cash it holds. L17 is still below 1.00x |
| **PacWest** | Lend | **Lend with conditions** | Fix 73. Warnings in three families: Capital, Funding and Profitability |
| **Western Alliance** | Lend | **Lend with conditions** | Fix 73. The same three families |

**Same decision, different reason**

| Entity | What changed |
|---|---|
| **Swire Properties** | Still Lend with conditions. The 2-year limit is gone, and the condition is a refinancing plan |
| **Chow Tai Fook** | Still Lend with conditions. It now passes T3 without its bond sale, with leases counted: 1.43x in year 1 |
| **Masonglory** | Still Lend with conditions. The core test passes with the directors' loan, so no signed agreement is needed. L18 is still High |
| **Top Win, Green Circle** | Still No lend. Their Downside L16 is now lower than the base case: -0.21x and -0.11x |
| **Shui On Land** | Still No lend. Its Downside L16 of 0.82x is too low for the refinancing rule |
| **BOC Hong Kong** | Still Hold. Value HK$46.6. The bear case gives about 3% a year. Peers still disagree |
| **MoneyHero** | Still Don't invest. L3 and L4 are now High as well, because it has debt and negative EBITDA |
| **Partners Group, Hamilton Lane** | Both have positive returns since launch, so the new test passes |
| **Insurers** | N3 without one-off gains wasn't recalculated. For a lender it matters only if the return turns negative |

No other logged decision was found to depend on the changes. L19 and S9 weren't looked up again for older cases.

# Round 5

## Fixed before looking at figures (30 December 2026, rule version 7)

**How they were chosen.** None was tested for the same goal before. Hang Seng Bank was tested earlier as a borrower and for two gold products, but not for a deposit. Bank of East Asia was tested earlier as a borrower, for a bond and for a deposit, but not for gold. Acco Group was a reserve in round 4 and wasn't tested. The three SMEs and Cre8 follow the round 4 rule: the next most recent first-time US listings of companies based in Hong Kong. Only the listing type, staff numbers and industry were looked at. Four companies were dropped before the list was fixed, because their websites block automated visits: Chow Sang Sang, Shangri-La Asia, First Pacific and Hongkong and Shanghai Hotels.

| Goal | Entity | Test date | Invented request |
|---|---|---|---|
| **Corporate borrower** | Wharf REIC (1997) | 31 March 2025 | HK$1,000m, 5 years, 5%, general use |
| **Corporate borrower** | Pacific Basin Shipping (2343) | 31 March 2025 | Same |
| **Corporate borrower** | K. Wah International (0173) | 30 April 2025 | Same |
| **Corporate borrower** | VSTECS Holdings (0856), a distributor | 30 April 2025 | HK$300m, 5 years, 5%, general use |
| **Unlisted, 193 staff** | Uptrend Holdings (building works) | Final prospectus, 30 November 2026. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| **Unlisted, 87 staff** | Cre8 Enterprise (printing) | Final prospectus, 23 July 2025. Same | Same |
| **SME borrower** | Acco Group Holdings | Final prospectus, 17 October 2025. Same | Same |
| **SME borrower** | ChowChow Cloud International | Final prospectus, 16 September 2025. Same | Same |
| **SME borrower** | Hang Feng Technology Innovation | Final prospectus, 12 September 2025. Same | Same |
| **Bank borrower** | China CITIC Bank International | 30 April 2025 | n/a |
| **Bank borrower** | Public Bank (Hong Kong) | 30 April 2025 | n/a |
| **Bank borrower** | Comerica (US) | 28 February 2023 | n/a |
| **Insurer borrower** | Sun Life Financial | 31 March 2026 | n/a |
| **Insurer borrower** | Hippo Holdings (US) | 1 March 2023 | n/a |
| **Shares** | Lenovo (0992) | 31 July 2024 | n/a |
| **Shares** | SITC International (1308) | 31 March 2025 | n/a |
| **Shares, bank** | Bank of Communications (3328) | 31 March 2025 | n/a |
| **Start-up** | Instacart (CART), US$30 offer price | 19 September 2023 | n/a |
| **Start-up** | Allbirds, US$15 offer price | 3 November 2021 | n/a |
| **Start-up** | Yatsen, US$10.50 offer price | 19 November 2020 | n/a |
| **Bond** | CK Hutchison 10-year US dollar bond, sold in September 2024 | Issue date | Professional investor, held to maturity |
| **Bond** | Melco Resorts Finance 7.625% 2032, sold in April 2024 | Issue date | Same |
| **ETF** | Global X Hang Seng High Dividend Yield (3110) | Latest factsheet | n/a |
| **Active fund** | JPMorgan ASEAN Fund | Latest factsheet | n/a |
| **Cash** | Hang Seng Bank, 3 months | December 2026 | HK$1,000,000, full protection not needed |
| **Cash** | Fusion Bank, 3 months | December 2026 | Same |
| **Gold** | Bank of East Asia paper gold | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target |
| **Gold** | TSL gold, 1 tael | December 2026 | Same |
| **Private fund, never closes** | Starwood Real Estate Income Trust | Latest report | Professional investor |
| **REIT** | Sunlight REIT (0435) | 30 December 2026 | Same |

**Peers, fixed now.** Lenovo: HP, Dell, Acer, Asustek, Quanta. SITC: COSCO Shipping (1919), OOIL (0316), Evergreen Marine, Wan Hai, Regional Container Lines. Bank of Communications: ICBC, China Construction Bank, Agricultural Bank, Bank of China, China Merchants Bank, all Hong Kong shares.

**New this round:** separate AI testers apply the written rules on their own, so unclear wording shows up. Another checks their work.

**Rules for this round**
- A company is replaced only if its documents can't be opened at all, and before any figure is seen.
- Problems are logged. No rule changes until the round ends.
- HKEX sites and mirror copies aren't opened.

**Limit known in advance:** the later history of Comerica, Hippo, Instacart, Allbirds, Yatsen and Lenovo is partly known, so those choices aren't fully neutral. The start-ups, Comerica and Hippo are US-listed and test the rules only.

## Round 5 results (rule version 7, no rule changed)

**How it was done.** Four AI testers applied the written rules on their own. Three other AI checkers then compared the deciding figures with the source documents, and tried to disprove each problem. A fourth merged what was left. The checkers changed one decision (VSTECS) and corrected several figures. The tables show the corrected results.

### Lending

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **Wharf REIC** | L16 4.03x (Downside 2.65x). L17 1.25x, or 0.51x without its HK$11.4bn of undrawn lines. L1 0.66x. L3 3.51x (Warning). T3 passes | **Lend with conditions:** proof of how much of the lines is committed | Profit +5% in 2025. No default found | Yes |
| **Pacific Basin** | L16 8.38x (Downside 5.05x). L17 2.49x. T3 at least 1.24x. No High finding | **Lend** | Profit fell 56% in 2025 (search extract). Net cash, no default found | Yes |
| **K. Wah International** | L16 0.05x. L17 5.35x, or 1.83x without its HK$17.7bn of undrawn lines. L3 6.5x: High. T3 without the lines is 0.55x in year 2 | **Lend with conditions:** proof that the lines last as long as the loan, and a refinancing plan | Loss of HK$869m in 2025. No default found | Yes |
| **VSTECS** | From Yahoo Finance only. L16 3.39x. L17 0.59x. L9 77%: High. T3 2.17x if its loans are trade loans, 0.63x if not. Audit opinion and loan list not found | **No lend for now** | Profit up in 2025. No default found | Not a full test |
| **Uptrend** (193 staff) | L16 9.48x. L17 1.83x. T3 1.26x in year 1. L19 at least 57%: High, because its owner's family controls the customers | **Lend with conditions:** owner's guarantee, and contracts behind the related sales | Too recent | Can't be judged |
| **Cre8** (87 staff) | L16 24.1x. L17 0.91x and L1 0.37x with the HK$11.6m owed to its owners. T3 1.002x. Going concern doubt: High | **Lend with conditions** | Profit HK$5.3m in 2025. It paid its owners back HK$10.6m | Yes |
| **Acco** (SME) | No bank debt. L17 19.8x. T3 about 11x | **Lend with conditions:** owner's guarantee and credit check | Operating income fell 79% in the year to June 2026. Operating cash still positive | Yes |
| **ChowChow Cloud** (SME) | L16 79x. L17 about 10x. T3 6.5x. L9 71%: High, because customers' prepayments count as liabilities. A High Court claim by Hewlett-Packard: Medium | **Lend with conditions:** owners' guarantee and credit check | Revenue fell 82% in the first half of 2026. Going concern doubt | **No.** Too soft. Part of the loss came from spending after its listing |
| **Hang Feng** (SME) | T3 10.1x on reported figures, or 2.95x without a one-time fund fee. Adjusted for a business bought in December 2024, T3 is 7.2x, or 0.08x without the fee. L19 38% | **Lend with conditions:** owner's guarantee and credit check | Operating loss in 2025, mostly share pay. No default found | Can't be judged |

### Banks and insurers (lender goal)

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **China CITIC Bank International** | K1 13.7%, K2 227%, K4 2.13% (Warning), K6 Warning. A closed HK$4m fine for 2015 to 2018: High | **Lend with conditions** | Profit rose in 2025. No default found | Can't be judged. If a closed fine isn't High, it is Lend |
| **Public Bank (Hong Kong)** | K1 23.8%. Liquidity 63% against a minimum of 25%. A loss of HK$117m, 2% of its capital, makes both K6 and K7 High | **No lend** | Profit of HK$153m in 2025 | **No.** Too strict: one loss counts twice |
| **Comerica** | K1 10.0%. K8 38.5%, K9 63.7%, K5 56%: Warnings in three families | **Lend with conditions** | Deposits fell 9.4% in the next quarter. No default | Yes. Fix 73 works |
| **Sun Life** | N1 157% for the group. ROE 14.5% without a one-off gain | **Lend** | N1 142% in September 2026. No default found | Yes |
| **Hippo** | N1 not published. ROE about -44%. Claims were 245% of premiums | **No lend for now** | Losses in 2022 and 2023. No default found | Yes, but not a full test |

### Shares

| Entity | Main numbers | Decision | Price one year later | Looks right? |
|---|---|---|---|---|
| **Lenovo**, HK$10.08 | DCF HK$9.84, 7.1% a year, bear case -1.4%. L9 84%: High. Audit opinion and share pledges not found | **Hold** | HK$10.12, about +4% with dividends | Yes, but not a full test |
| **SITC**, HK$21.15 | DCF HK$132, or HK$47 at 0% growth. Peers HK$6 to HK$11: methods disagree | **Hold** | HK$34.08, +85% with dividends | Can't be judged. Its cash flow came from a boom, so caution was fair |
| **Bank of Communications**, HK$6.96 | Fair P/B HK$18.76. Peers HK$7.49. No High finding | **Buy.** The first for a share in these tests | HK$7.04, +7.3% with dividends | Yes, but thin. After the share sale it had just announced, the peer value is only about 2% above the price |

### Start-ups

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **Instacart**, US$30 | Makes cash. Open audits on how its shoppers are classed: High. Value US$13 on the 3-year average, US$116 on the last 12 months, both at 8% | **Invest with conditions:** no beta, so no completed valuation | US$41.83, +39% | Yes |
| **Allbirds**, US$15 | Operating loss: High. ROIC -52%: High | **Don't invest** | US$3.07, -80% | Yes |
| **Yatsen**, US$10.50 | Operating loss, negative EBITDA with a loan, and shares bought back from its founders above fair value: High in four families | **Don't invest** | US$3.00, -71% | Yes |

### Bonds, funds, cash, gold and alternatives

| Entity | Main numbers | Decision | Looks right? |
|---|---|---|---|
| **CK Hutchison 4.75% 2034** | Lowest rating A-. L16 3.11x, L17 1.53x. B1 above 30x, estimated from the coupon. UK merger review: High as written | **Hold** | **No.** Too strict: a merger review isn't an investigation into wrongdoing. Not a full test. Fitch later raised its rating |
| **Melco Resorts Finance 7.625% 2032** | L3 at least 9.8x, negative equity. Loan conditions waived until nine days before the sale, and a loan extended the day before | **Sell** | Can't be judged. No default found. If the extension is routine, it is Hold |
| **Global X High Dividend ETF (3110)** | F1 -0.74 points (Warning). F3 3.2%. F4 about the same as similar funds | **Buy** | Too recent |
| **JPMorgan ASEAN Fund** | F6: 12.9% over five years, index 20.6%: High | **Hold** | Yes |
| **Hang Seng Bank, 3 months** | 2.40%. HK$200,000 above the limit | **Deposit with conditions** | Yes |
| **Fusion Bank, 3 months** | 2.50%. HK$200,000 above the limit | **Deposit with conditions** | Yes |
| **Bank of East Asia paper gold** | G3 1.44x. Gap between buying and selling 0.26%. Account terms not found | **Buy** | Not a full test |
| **TSL gold, 1 tael** | G1 +7.8%: High. Selling back loses 9.8% | **Hold** | Yes |
| **Starwood Real Estate Income Trust** | Borrowing 55% of assets: High. Normal withdrawals stopped since April 2026: High | **Don't invest** | Yes |
| **Sunlight REIT**, HK$2.115 | Net asset value HK$6.92: A2 69% discount, High. Borrowing 28% | **Invest with conditions** | Too recent |

### Did the rules work?

**30 cases: 18 look right, 3 look wrong and 9 can't be judged.** Five aren't full tests: VSTECS, Hippo, Lenovo, the CK Hutchison bond and the Bank of East Asia gold account. Of the other 25, 16 look right, 2 look wrong and 7 can't be judged.

**Round 5 isn't a clean round.** The count of clean rounds stays at zero.

**The main weakness is wording, not levels.** In 9 of the 30 cases, two careful readers could reach different decisions: VSTECS, ChowChow Cloud, Hang Feng, China CITIC Bank International, Instacart, Lenovo, CK Hutchison, Melco and Starwood. Five of these come from the list of news events in A2.5, which treats routine events like serious ones.

### Proposed rule changes, not applied

The testers reported 64 problems, numbered P1 to P64. Three were rejected, because the rules already answer them: P15 (bank lines reported as committed and uncommitted together), P32 (one-off losses at banks and insurers) and P44 (results announcements without a cash flow statement). The other 61 became 15 of the first 16 proposals below, 15 of the wording corrections and a list of known limits. The checkers added proposal 97 and the correction to A2.5 step 1. Proposal 111 was found while proofreading version 7. **Dixon and Hans decide.** The fixes were compared with earlier cases, using the figures in this log and saved documents. No earlier case was rerun in full, and the table names some that weren't recalculated at all, such as Boqii and New World.

| # | Problem | Text to add or replace | Effect |
|---|---|---|---|
| **95**, must fix | **One yearly loss at a bank counts as two High families.** Seen in: Public Bank (Hong Kong) | Add to A4.9, notes on K6 and K7: "For lenders, if K7 is High only because of a loss, a negative ROE in K6 is the same fact. Show it, but don't count it a second time, as a High or as a Warning." | Public Bank (Hong Kong): Lend with conditions. Credit Suisse stays No lend, because its withdrawals make K7 High without the loss. New York Community Bancorp stays No lend, because its two families are Stability and Recent events. No logged case changes. |
| **96**, must fix | **Say what a trade loan is, and what to do if the type isn't known.** Seen in: VSTECS | Add to A3.10, T3 step 4, trade and gold loans: "A loan counts here only if the accounts, the bank or the loan letter link it to stock, customer invoices, imports or gold. If the papers don't give the type and the borrower buys and sells goods, show T3 both ways. If T3 passes only when they count as trade loans, the best decision is Lend with conditions, and the condition is a loan list that proves it before any money goes out. Property held for sale is never stock here." | VSTECS: one answer on this point, Lend with conditions at best. With the next fix it is No lend for now until its accounts are read. JM Group (factoring named in its accounts), Chow Tai Fook (covered by the strong borrower rules), Top Win (L16 below 1.00x) and Shui On Land don't change. |
| **97**, must fix | **Say when the question on total debt counts as answered.** Seen in: VSTECS, Cre8. Every test with an invented loan | Add to A2.3: "Question 4 is answered when the company's own accounts or papers show its total debt and the amount due in the next 12 months. If later years are missing, label T3 an estimate (A3.10), but the question stays answered. A figure found only on a data site leaves it open. In a test with an invented loan, question 2 and 'who approved the loan' count as answered." | VSTECS: No lend for now, because questions 4 and 6 are both open. Cre8 stays Lend with conditions. No logged change found. Crystal also used Yahoo Finance and is already Hold. |
| **98**, must fix | **The age of a business is the age of its trade, not of a new holding company.** Seen in: ChowChow Cloud, Hang Feng | Add to A3.10, Business under 1 year old: "Count from when the business itself started trading. A new holding company placed above an existing business takes that business's age. A new company that starts a new business doesn't take the age of its parent." | Both: Lend with conditions, one reading. No logged case changes. Top Win stays No lend, because its T3 fails. |
| **99**, must fix | **Closed fines, merger reviews and routine inspections aren't open investigations.** Seen in: China CITIC Bank International, CK Hutchison bond, Instacart, Lenovo | 1. A2.5 High list, replace 'Regulator or criminal investigation' with: "An open regulator or criminal investigation into suspected wrongdoing by the company, its managers or its controlling shareholder. A fine, order or settlement, unless it is closed as described under Medium." 2. Add to the Medium list: "A fine, order or settlement that is closed, if an official source says the fault is fixed and no limit on the business remains. A merger review. A tax or local inspection, until a charge or a claim against the company is reported." 3. Add to the source table, Official: "A named company statement quoted by reliable news counts, but only for what the company admits." 4. Add to A2.4, Start-ups and regulators: "The action must still be open, or still limit the main business. An audit or inquiry is judged under A2.5, but isn't confirmed action by itself." | China CITIC Bank International: Lend. CK Hutchison bond: Buy. Instacart: Invest with conditions. Lenovo: Hold. Zhangmen stays Don't invest, because no source says its fault was fixed a week after the fine. Techtronic's denial still confirms nothing. |
| **100**, must fix | **Separate a routine loan renewal from a rescue.** Seen in: Melco Resorts Finance bond | A2.5 High list, replace 'Asking lenders for a waiver, extension or restructuring' with: "Asking lenders for a waiver or a restructuring, or for more time because a loan can't be repaid when due. A waiver counts while it runs and for 12 months after it ends. A renewal is routine, and only listed, if it was agreed before the due date, L17 is 1.00x or more, and no waiver ran in the last 12 months." | Melco bond: Sell, one reading. Road King stays No lend for now. No logged decision was found to rest on a routine renewal. |
| **101**, must fix | **Preferred shares that convert at a public offer.** Seen in: Instacart, Allbirds, Yatsen | Add below the table in A4.3: "At a public offer, treat preferred shares that convert into ordinary shares as ordinary shares: in both years for E6, and as equity in E9." | Instacart: Invest with conditions. Allbirds stays Don't invest (ROIC about -52%). Yatsen stays Don't invest. E6 and E9 were never logged for earlier start-ups. Boqii wasn't recalculated and could become Don't invest. |
| **102**, must fix | **Only listed REITs are outside the 'fund that never closes' group.** Seen in: Starwood REIT, Sunlight REIT | A10.2, replace 'Listed funds, REITs and bitcoin products aren't in this group' with: "Listed funds, listed REITs and bitcoin products aren't in this group. A4 and A5 don't apply to listed REITs. The REIT line of A3 covers listed and unlisted REITs." | Starwood: Don't invest, one reading. Sunlight stays Invest with conditions. Link REIT, Fortune REIT, Partners Group and Hamilton Lane don't change. |
| **103**, should fix | **Leases alone don't make L3 and L4 High.** Seen in: Allbirds. Earlier: Duolingo, MoneyHero | Add to A3.3, after 'If the company has debt and EBITDA is zero or negative, L3 and L4 are High': "Here, debt means loans and bonds. Lease liabilities alone don't trigger this rule." | Allbirds: Don't invest, because of Interest cover and E9. Duolingo: Invest with conditions, as logged. MoneyHero stays Don't invest, because the log says it has debt. |
| **104**, should fix | **Debt due has one meaning, and rent is counted once.** Seen in: Cre8, Acco, ChowChow Cloud, Uptrend | A3.3, note on L17, replace the line on debt due with: "Debt due in 12 months means the same in L1, L5, L17 and T3: loans, bonds and lease liabilities due. If rent has already been taken off EBITDA, as under US rules, leave those lease liabilities out and don't add the rent back." | Same four decisions. CK Hutchison's L5 falls from 1.95x to 1.66x and Pacific Basin's to 5.15x, still Healthy. Sun Hung Kai, Johnson Electric and MTR already had leases in their logged debt. GDS's L17 moves from 2.10x to 2.13x. L5 with leases wasn't recalculated for earlier shares. |
| **105**, should fix | **Define cash tax, and test the full tax charge as well.** Seen in: Uptrend, Cre8, ChowChow Cloud, Hang Feng, Acco | Add to A3.2: "Cash tax means tax paid in the year. If it isn't found, use the current tax charge and label it an estimate. If the charge is higher than the tax paid, run the core test and T3 again with the charge. If either then fails, the best decision is Lend with conditions, and the condition is proof that the tax owed is paid or has a payment plan. List tax still owed as a risk." | All five: Lend with conditions. Cre8 gets a tax condition. The MTR bond stays Buy and Sun Hung Kai stays Lend, because their core tests also pass with the full charge. |
| **106**, should fix | **Income from the owner's side, or that may not last.** Seen in: Uptrend, Hang Feng. Earlier: GreenVector | 1. Add to A3.3, note on L19: "Count sales to the owner, the directors and their close families as persons too. Control means holding more than 50%. If the share isn't given, show L19 with and without that customer, and ask." 2. Add to A3.10, T3 step 5: "If a document shows that income was one-time, or comes from a contract that ends before the loan does, show T3 again without it, and without the sales counted in L19. If T3 then fails on every allowed schedule, the best decision is Lend with conditions. The condition names the signed contract or cash that replaces this income." | Both: Lend with conditions, with a clearer condition. Uptrend's L19 is High on one reading. GreenVector stays Lend with conditions. No logged case changes. |
| **107**, should fix | **How much pre-sale money to take out of a developer's cash.** Seen in: K. Wah. Earlier: Country Garden, Sun Hung Kai Properties | A3.2, add to the rule on unrestricted cash: "Take out restricted cash and any pre-sale money that the accounts say sits inside cash. If the accounts say neither, take out the full pre-sale deposits owed, but never more than the cash held, and label it an estimate." | K. Wah: Lend with conditions. Country Garden stays No lend, Sun Hung Kai stays Lend and Kerry stays Lend with conditions. |
| **108**, can wait | **Money drawn from bank lines isn't free.** Seen in: K. Wah | Add to A3.10, T3 step 2: "If T3 draws on a line, add interest on the part drawn, at the borrower's average rate. Count the line only in the years it is open. If the report doesn't give its end date, proof of that date is part of the condition." | K. Wah: Lend with conditions. The proof must cover all 5 years. The Kerry trial loan (T3 3.10x with cash and lines) wasn't rerun, but its margin is wide. |
| **109**, can wait | **Take impairments of fixed assets out of EBITDA.** Seen in: Melco Resorts Finance. Earlier: GDS | Add to A2.1, rule 5: "Take impairments of fixed assets, land use rights and goodwill out of EBITDA and list them, because they work like depreciation. Inventory write-downs stay in. Banks and insurers follow A4.9." | Melco bond: Sell, because its other High ratios stay. GDS already works this way. Emperor stays No lend: even with all write-downs added back, L16 is 0.60x. New World wasn't recalculated. |
| **110**, can wait | **Beta for unlisted banks and for companies listed elsewhere.** Seen in: China CITIC Bank International, Sun Life, Comerica | Add to A4.5, Beta row: "If the company is listed elsewhere, use the main index of its home market. If a bank isn't listed, use the median beta of listed local banks. Label both as estimates." | No change from this fix. K6 is a Warning for China CITIC Bank International at any beta above about 0.20. Earlier foreign banks and insurers weren't recalculated. |
| **111**, should fix | **T3 may test a period that T1 doesn't allow.** Found while proofreading, not in a case | In A3.10, T3 row, replace 'and the longest period T2 allows' with: "and the longest period that T1 and T2 both allow" | No logged case changes |

**Four of the testers' own fixes were changed,** because they would have broken earlier results: the MTR bond, Country Garden, Duolingo and Western Alliance.

### Wording corrections, not applied

Most of these write down what the rules already mean or how the tests were done. Some settle a point that the rules leave open, and one adds a search step. They change no round 5 decision. They need approval too, because the rules are frozen.

| Where | Text |
|---|---|
| A3.2, Property profit | "If the accounts don't show the cash received, use booked profit, label it an estimate, and show cash from operations beside it." K. Wah was tested this way. |
| A2.1 rule 13 | "Total capex means cash paid in the year. Assets taken on lease aren't included." Don't add the tester's second idea, leaving out depreciation on leased assets. L16 would then miss most of the rent of shops and restaurants under Hong Kong rules. |
| A3.3, L15, High column | "Above 8%, and L3 or L4 is High once the guarantees are added." |
| A2.7, With conditions | "Name at least one condition that can be checked. If no rule names it, write one that targets the High finding, with a figure and a date, and label it our own choice. For a deep discount (A2), use a written reason for the discount and the next independent valuation. For an active fund behind its index (F6), use a comparison with a cheaper index fund." A price far above NAV still has no level. |
| A3.2, Money raised after the balance sheet date | "A repayment confirmed in the same way comes off both cash and debt." |
| A5.4 rule 5 | "For a borrower, money owed to owners or directors follows A3.3. Other founder deals, such as leases and licences, follow this rule." Acco and Hang Feng should then show a High in Rules and governance. Their decisions stay the same. |
| A4.9, K1 and N1 | "The 4.5% for K1 and the 100% for N1 are the Hong Kong minimums. For a bank or insurer elsewhere, use the minimum set by its own regulator, and name the scale." The 5% minimum for mainland banks wasn't confirmed at a source. |
| A4.9, K7 and K8 | K7, Healthy column: "deposits haven't fallen by more than 5% in a quarter". K8: "Use losses before tax." Don't use after-tax losses, as the tester suggested. Silicon Valley Bank was logged before tax. Western Alliance's logged 21% isn't labelled, but its published after-tax loss alone is 13% of CET1. On that basis it could lose its Warning and go back to Lend. |
| A3.3, note on L17, Dividends | "Use last year's dividends, including any settled by offset, unless the board has formally stopped them." |
| A4.7, Unusual cash flow | "Use the last three full financial years, and show the last 12 months beside it." Earlier shares were tested this way. It will matter once a beta for public offers is agreed: Instacart is then worth about US$13 against a price of US$30. |
| A7.5 | "The issuer's Warnings are listed only. The rule on three Warnings uses the bond's own families." The existing text already says this, but a tester read it as a possible Sell. |
| A3.2, EBITDA | "EBITDA leaves out the share of profit from associates and joint ventures. Show a second figure with the dividends received from them in cash." The CLP example already leaves that share out. |
| A8.2, F1 | "One year means the latest 12 months shown, with the same dates for fund and index. If the last calendar year would be High, list it as a risk." The earlier test of fund 2828 used calendar 2025, so its figure should be looked up again. |
| A6.2, C3 | "Yield below the median of similar deposits, same term, currency and amount." C3 is only a flag. |
| A7.1 and A7.5 | "Use the accounts of whoever must legally pay: the guarantor if there is one, otherwise the issuer. Companies that the payer doesn't own are outside its group, also for L15." |
| A2.5 step 1, How | "Also read the notes on legal proceedings and on events after the year end in the company's own filings." Two testers wrote that they found no lawsuit, but the filings they used described one. Both are Medium, so no decision changes. This is a new search step, not a new level. |

### Known limits, no fix proposed

- P9: Cre8 passes T3 with its owners' money by only 0.2%, so no signed agreement is asked for. A safety margin such as 1.20x would be a new number. With the cash tax fix, Cre8 still gets a tax condition.
- P10: The owner's guarantee depends on more than 50% of the shares and a seat on the board. Control through votes is missed (Cre8: 48.6% of shares, 89.3% of votes). This was approved as change 84. The question about manufacturing falls away, because Cre8's suppliers do all its printing.
- P12: The death of a managing director counts as a sudden exit, so it is High. This is cautious and changed nothing for K. Wah.
- P14: L12 can jump from a tiny base (Pacific Basin, 1.0 to 5.0 days). It is capped at Warning and never counts.
- P17: Insurers have no stability test, so a very large loss gives only one High. A size limit would be a new number. Hippo is held anyway, because N1 isn't published.
- P21 and P41: L9 reads customers' prepayments and unpaid suppliers as heavy debt (ChowChow 70.7%, Lenovo 84.3%). The 70% line comes from a rule that leaves out advance receipts, but nobody has read that rule at its source. Both fixes would make the rules looser, and neither changes a round 5 decision. ChowChow later did badly. Read the source before changing L9.
- P27: K9 is often not published, so a bank that publishes it can be marked down. The rules already ask for 'not found'.
- P34: Pay in shares stays inside the starting cash flow. The text has one reading. Without it, Lenovo falls from 7.1% to -1.3% a year, which is Sell. This is the strongest candidate for a later change to the share rules. Test it on more shares first.
- P37: E6 looks only at the last 12 months, so share issues already announced are missed (Lenovo 21.4%, Bank of Communications 18.6%). List them as a risk. Bank of Communications stays Buy, but the new shares cut its peer value to about HK$7.10, only 2% above the price.
- P42: The DCF recipe treats a boom year as growth (SITC, HK$132 against a price of HK$21). The second method stopped a Buy.
- P43: Fair price-to-book gives very high returns for mainland banks, and any gap counts as agreement. A 10% margin would be a new number. The Buy on Bank of Communications is thin.
- P45: A start-up test also needs peers, not only a beta. Fix at least four peers in the next plan. The missing beta is already open in A14.
- P47: E3 doesn't see one-off tax gains (Instacart, US$357m). A2.1 already asks for figures with and without them.
- P48: S7 can't be worked out when an event only lifts normal sales. Write 'not found' and list it as a risk.
- P56: The return since launch can hide recent losses (Starwood). The test was approved in version 7. Show the last three years as a risk.
- P57: Stopped withdrawals give one High and conditions, not a failed test. Starwood is Don't invest for other reasons.
- P59: A1 turns High when a REIT's half-year valuation passes six months. It sits in the same family as the discount.
- P60: Money above the deposit limit must be split, while an unprotected deposit needs only acceptance. The decision is the same.
- P62: The cash goal doesn't look at the bank's own ratios. Fusion Bank's loss and falling capital can be listed as risks.
- No beta is agreed for public offers, so every start-up offer is still capped at Invest with conditions.

### Limits of this round

- **Not fully blind.** Testers already knew, or saw in search results, part of what happened later to Pacific Basin, K. Wah, VSTECS, Cre8, Acco, ChowChow Cloud, Public Bank, Comerica, Hippo, Lenovo, the three start-ups, CK Hutchison and Melco. They say they didn't use it.
- **VSTECS** was tested on Yahoo Finance figures only. Its reports are on a site that appears to hold copies of HKEX files, so they weren't opened. Some search results showed short extracts of HKEX documents, and these were used to check three VSTECS totals. Bank of Communications' third-quarter figures and Lenovo's warrant count also come from search extracts, and some of those summarise HKEX documents. No HKEX page was opened. For Bank of Communications, the China 10-year yield and part of the capital requirement came from the tester's memory, not from a source. Neither changes the decision.
- **News checks were thin:** one or two searches for most names. The checkers found two lawsuits, at ChowChow Cloud and Hippo, that the testers had missed in the companies' own filings.
- **No copies were kept** of the Bank of East Asia and TSL gold prices, and the 1.60% charge of the JPMorgan fund wasn't confirmed.
- **Every SME gets conditions,** because a prospectus never shows a signed guarantee. So these tests can't show a plain Lend for an SME.
- **AI agents did both the testing and the checking.** Nobody in the team has checked the figures yet.

### Sources

Links recorded by the testers. They include pages used only for the later outcome.

| Case | Links |
|---|---|
| Wharf REIC | [1](https://www.wharfreic.com/storage/fm/Announcement/2025-03/250310-wharf-reic-2024-final-results-e.pdf), [2](https://www.wharfreic.com/storage/fm/PresentationAndOther/2025-03/wreic-2024-final-results-presentation.pdf), [3](https://www.wharfreic.com/storage/fm/FinancialReport/ReportFile/2023/e-wreic-annual-report-2023.pdf), [4](https://www.wharfreic.com/storage/fm/FinancialReport/ReportFile/2024%20AR/wreic-ar24-e-sd.pdf), [5](https://www.wharfreic.com/storage/fm/Announcement/2026-03/260310-wharf-reic-2025-final-results-e.pdf) |
| Pacific Basin Shipping | [1](https://www.pacificbasin.com/upload/en/ir/financial_disclosure/report/2024/e2343_250307_ar.pdf), [2](https://www.itiger.com/news/1139256115) |
| K. Wah International | [1](https://www.kwih.com/uploads/IR/Financial%20Reports/e_00173_2024AR.pdf), [2](https://www.kwih.com/uploads/IR/Announcements/2024/20241111e_00173_ann_F.pdf), [3](https://www.kwih.com/en/investor-relations/circulars-announcements), [4](https://www.kwih.com/uploads/IR/Announcements/2026/e_00173_2025ARAnn_1divs.pdf) |
| VSTECS Holdings | [1](https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/0856.HK), [2](https://www.vstecs.com/investor-relations/financial-reports.html), [3](https://stockanalysis.com/quote/hkg/0856/financials/balance-sheet/) |
| Uptrend Holdings | [1](https://www.sec.gov/Archives/edgar/data/2046370/000121390026124757/ea0221953-30.htm) |
| Cre8 Enterprise | [1](https://www.sec.gov/Archives/edgar/data/2003977/000121390025066853/ea0201513-23.htm), [2](https://www.sec.gov/Archives/edgar/data/2003977/000121390026047573/ea0285864-20f_cre8.htm) |
| Acco Group Holdings | [1](https://www.sec.gov/Archives/edgar/data/2038378/000121390025099963/ea0214214-19.htm), [2](https://www.sec.gov/Archives/edgar/data/2038378/000121390025111270/ea0263146-20f_acco.htm), [3](https://www.sec.gov/Archives/edgar/data/2038378/000121390026111364/ea0308052-20f_acco.htm) |
| ChowChow Cloud International | [1](https://www.sec.gov/Archives/edgar/data/2041829/000149315225013607/form424b4.htm), [2](https://www.sec.gov/Archives/edgar/data/2041829/000149315226023952/form20-f.htm), [3](https://www.sec.gov/Archives/edgar/data/2041829/000149315226057460/ex99-1.htm) |
| Hang Feng Technology Innovation | [1](https://www.sec.gov/Archives/edgar/data/2060083/000121390025087229/ea0233710-12.htm), [2](https://www.sec.gov/Archives/edgar/data/2060083/000121390026044270/ea0285142-20f_hang.htm), [3](https://www.sec.gov/Archives/edgar/data/2060083/000121390026097662/ea030376201ex99-1.htm) |
| China CITIC Bank International | [1](https://vpr.hkma.gov.hk/statics/assets/doc/100040/ar_24/ar_24.pdf), [2](https://vpr.hkma.gov.hk/statics/assets/doc/100040/fd_int/fd_int_1224_eng.pdf), [3](https://vpr.hkma.gov.hk/statics/assets/doc/100040/fd_int/fd_int_0624.pdf), [4](https://www.hkma.gov.hk/eng/news-and-media/press-releases/2024/12/20241206-6/), [5](https://vpr.hkma.gov.hk/statics/assets/doc/100040/fd_fin/fd_fin_1225.pdf) |
| Public Bank | [1](https://vpr.hkma.gov.hk/statics/assets/doc/100022/ar_24/ar_24_eng.pdf), [2](https://vpr.hkma.gov.hk/statics/assets/doc/100022/fd_int/fd_int_1224_pt01_eng.pdf), [3](https://vpr.hkma.gov.hk/statics/assets/doc/100022/fd_int/fd_int_0624_eng.pdf), [4](https://vpr.hkma.gov.hk/statics/assets/doc/100022/fd_fin/fd_fin_1225_eng.pdf) |
| Comerica | [1](https://www.sec.gov/Archives/edgar/data/28412/000002841223000094/cma-20221231.htm), [2](https://www.sec.gov/Archives/edgar/data/28412/000002841223000005/a2022q4pressrelease-ex991.htm), [3](https://www.sec.gov/Archives/edgar/data/28412/000002841223000155/a2023q1pressrelease-ex991.htm) |
| Sun Life Financial | [1](https://www.sec.gov/Archives/edgar/data/1097362/000109736226000010/a2025q4slfmdalive.htm), [2](https://www.sec.gov/Archives/edgar/data/1097362/000109736226000010/slf-20251231_d2.htm), [3](https://www.sec.gov/Archives/edgar/data/1097362/000109736226000032/a2026q3slfenrlive.htm) |
| Hippo Holdings | [1](https://www.sec.gov/Archives/edgar/data/1828105/000182810522000055/hippo-20220930.htm), [2](https://www.sec.gov/Archives/edgar/data/1828105/000162828022006061/hippo-20211231.htm), [3](https://www.sec.gov/Archives/edgar/data/1828105/000182810523000002/hippo-20230118.htm), [4](https://www.sec.gov/Archives/edgar/data/1828105/000182810523000011/hippo-20221231.htm) |
| Lenovo Group | [1](https://investor.lenovo.com/en/financial/results/presentation_2324_q4.pdf), [2](https://investor.lenovo.com/en/financial/results/press_2324_q4.pdf), [3](https://investor.lenovo.com/en/financial/cash_flow.php), [4](https://investor.lenovo.com/en/financial/balance_sheet.php), [5](https://investor.lenovo.com/en/cg/pdf/E_CG%20Report_2024.pdf), [6](https://www.businesstoday.in/technology/news/story/indian-tax-officers-visit-factory-bengaluru-office-of-chinas-lenovo-399970-2023-09-27), [7](https://www.business-standard.com/companies/news/cooperating-with-authorities-promise-all-support-lenovo-on-i-t-searches-123092800446_1.html), [8](https://ca.finance.yahoo.com/news/lenovo-issue-2-bln-bonds-230244591.html), [9](https://pages.stern.nyu.edu/~adamodar/pc/archives/ctryprem23.xlsx) |
| SITC International | [1](https://www.sitc.com/en/upfile/202503/2025031047646177.pdf), [2](https://www.sitc.com/en/upfile/202403/2024032063794253.pdf), [3](https://www.sitc.com/en/upfile/202303/2023031732982157.pdf), [4](https://www.sitc.com/en/upfile/202409/2024090443906329.pdf), [5](https://www.sitc.com/en/upfile/202504/2025040333970009.pdf), [6](https://pages.stern.nyu.edu/~adamodar/pc/archives/ctryprem24.xls) |
| Bank of Communications | [1](https://vpr.hkma.gov.hk/statics/assets/doc/100023/ar_24/ar_24_eng.pdf), [2](https://www.fsb.org/uploads/P261124.pdf), [3](https://globaltimes.cn/page/202503/1331171.shtml), [4](https://tipranks.com/news/company-announcements/bank-of-communications-releases-stable-q3-2024-results), [5](https://pages.stern.nyu.edu/~adamodar/pc/archives/ctryprem24.xls) |
| Instacart | [1](https://www.sec.gov/Archives/edgar/data/1579091/000119312523237900/d55348d424b4.htm), [2](https://pages.stern.nyu.edu/~adamodar/pc/archives/betas22.xls), [3](https://pages.stern.nyu.edu/~adamodar/pc/archives/ctryprem22.xls) |
| Allbirds | [1](https://www.sec.gov/Archives/edgar/data/1653909/000162828021021575/allbirds424b4.htm), [2](https://climatecasechart.com/case/dwyer-v-allbirds-inc/), [3](https://pages.stern.nyu.edu/~adamodar/pc/archives/betas20.xls) |
| Yatsen Holding | [1](https://www.sec.gov/Archives/edgar/data/1819580/000119312520298091/d57580d424b4.htm) |
| CK Hutchison 4.75% US$500m bond due 13 September 2034 | [1](https://www.ckh.com.hk/upload/attachments/en/pr/e_CKHH_AR_2023_full_20240321.pdf), [2](https://www.ckh.com.hk/upload/attachments/en/pr/e_CKHH_IR_2024_full_20240815.pdf), [3](https://www.gov.uk/government/news/cma-sets-out-provisional-view-on-vodafone-three-merger), [4](https://davispolk.com/experience/ck-hutchison-holdings-1-billion-notes-offering), [5](https://itiger.com/news/2466472387), [6](https://www.maritimeprofessional.com/news/hutchison-plans-raise-billion-dollar-396851), [7](https://fred.stlouisfed.org/series/DGS10), [8](https://www.itiger.com/news/2617050276) |
| Melco Resorts Finance 7.625% US$750m bond due 2032 | [1](https://www.sec.gov/Archives/edgar/data/1381640/000119312524089202/d788182dex991.htm), [2](https://www.sec.gov/Archives/edgar/data/1381640/000119312524090491/d802694dex991.htm), [3](https://www.sec.gov/Archives/edgar/data/1381640/000119312524089312/d818356dex992.htm), [4](https://www.sec.gov/Archives/edgar/data/1381640/000119312524074554/d520585d20f.htm), [5](https://agbrief.com/news/hong-kong/09/04/2024/melco-resorts-senior-unsecured-usd-notes-should-help-groups-financial-leverage-brokerages/), [6](https://www.sec.gov/Archives/edgar/data/1381640/000119312526105023/d55680d20f.htm), [7](https://agbrief.com/news/macau/29/11/2026/sp-revises-melco-outlook-to-negative-says-dividend-return-could-slip-to-late-2027-or-beyond/) |
| Global X Hang Seng High Dividend Yield ETF | [1](https://www.globalxetfs.com.hk/funds/hang-seng-high-dividend-yield-etf/), [2](https://investments.miraeasset.com.hk/docs/ETF/eKFS-2-Global-X-Hang-Seng-High-Dividend-Yield-ETF_listed.pdf?v=1.6), [3](https://maily.so/centraldesk/posts/wdr9899lolx) |
| JPMorgan ASEAN Fund | [1](https://am.jpmorgan.com/content/dam/jpm-am-aem/asiapacific/hk/en/literature/fact-sheet/jpmorgan_asean_e.pdf), [2](https://am.jpmorgan.com/content/dam/jpm-am-aem/asiapacific/hk/en/literature/offering-document/offerdoc_jf.pdf), [3](https://am.jpmorgan.com/gb/en/asset-management/adv/products/jpm-asean-equity-a-acc-usd-lu0441851309.md), [4](https://www.fidelity.co.uk/factsheet-data/factsheet/LU0048573645USD-/charges-and-key-documents) |
| Hang Seng Bank | [1](https://www.stashaway.sg/en-HK/r/best-hkd-time-deposit-interest-rates-and-offers), [2](https://www.syfe.com/hk/magazine/december-time-deposit-interest-rate-hk/), [3](https://vpr.hkma.gov.hk/statics/assets/doc/100057/fd_int/fd_int_0626_pt01_eng.pdf), [4](https://www.dps.org.hk/en/for-depositors/list-of-scheme-members/), [5](https://www.hsbc.com/investors/hsbc-proposal-to-privatise-hang-seng-bank) |
| Fusion Bank | [1](https://www.stashaway.sg/en-HK/r/best-hkd-time-deposit-interest-rates-and-offers), [2](https://www.syfe.com/hk/magazine/december-time-deposit-interest-rate-hk/), [3](https://vpr.hkma.gov.hk/statics/assets/doc/100330/fd_int/fd_int_0626_eng.pdf), [4](https://vpr.hkma.gov.hk/statics/assets/doc/100330/fd_int/fd_int_0626_pt01_eng.pdf), [5](https://www.dps.org.hk/en/for-depositors/list-of-scheme-members/) |
| Bank of East Asia paper gold | [1](https://www.hkbea.com/hk-form/?formId=RATE&rateType=gold&language=en#/forms/MISC), [2](https://www.hkgoldrate.com/en/rate.php?c=6&t=0&b=3&u=tta), [3](https://www.syfe.com/hk/magazine/zh-hant/?p=8283), [4](https://fred.stlouisfed.org/series/CPIAUCNS) |
| TSL | [1](https://www.tslj.com/en-hk/dynamicGoldPrice), [2](https://www.tslj.com/en-hk/gifts/gold-bars), [3](https://www.hkgoldrate.com/en/rate.php?c=0&t=0&b=3&u=tta), [4](https://fred.stlouisfed.org/series/CPIAUCNS) |
| Starwood Real Estate Income Trust | [1](https://www.sec.gov/Archives/edgar/data/1711929/000119312526499130/ck0001711929-20261216.htm), [2](https://www.sec.gov/Archives/edgar/data/1711929/000119312526457735/ck0001711929-20260930.htm), [3](https://www.sec.gov/Archives/edgar/data/1711929/000119312526192168/ck0001711929-20260429.htm), [4](https://www.sec.gov/Archives/edgar/data/1711929/000119312526332741/ck0001711929-20260803.htm), [5](https://www.sec.gov/Archives/edgar/data/1711929/000119312526117060/ck0001711929-20251231.htm), [6](https://www.sec.gov/Archives/edgar/data/1711929/000095017025043128/ck0001711929-20241231.htm), [7](https://www.sec.gov/Archives/edgar/data/1711929/000095017024034645/ck0001711929-20231231.htm) |
| Sunlight REIT | [1](https://www.sunlightreit.com/wp-content/uploads/2026/08/e00435_Interim-Report-24-Aug-26.pdf), [2](https://www.sunlightreit.com/wp-content/uploads/2026/10/e00435_Operational-Statistics-30-Sep-26-14-Oct-26.pdf), [3](https://www.sunlightreit.com/wp-content/uploads/2026/12/e0435_Ann_payment-of-mgr-fee_20261210.pdf) |

# Rule version 8 (30 December 2026)

Hans approved the version 8 list and said that Dixon approves too: questions 56 and 59, proposals 95 to 111, 16 wording corrections, and new items 112 to 118. C1 of the reference lists them. Two AI reviews, one as a lender and one as an investor, found 11 unclear spots, which were corrected before the freeze. **Frozen as version 8 (SHA-256 `dbf8c8d6454101f1...`).** After the freeze, only status and result sections change, not rules.

## Rerun of earlier cases under version 8

**This rerun doesn't prove the rules,** because these cases were used to write them. Only cases that a change can reach were rerun. It uses the figures already in this log, and share prices and dividends from Yahoo Finance.

### Decisions that changed

| Entity | Version 7 | Version 8 | Main reason |
|---|---|---|---|
| **Public Bank (Hong Kong)** | No lend | **Lend with conditions** | Fix 95. One loss counts once |
| **China CITIC Bank International** | Lend with conditions | **Lend** | Fix 99. The fine is closed. K4 and K6 are Warnings in two families |
| **CK Hutchison bond** | Hold | **Buy** | Fix 99. A merger review is Medium |
| **VSTECS** | No lend for now | **No lend for now** | Same decision, new reason. Questions 4 and 6 are open (fix 97) |
| **Boqii** | Invest with conditions | **Don't invest** | Operating loss, so interest cover and return on capital are High, beside S8. High in three families |

### Same decision, checked again

| Entity | What changed |
|---|---|
| **Cre8** | Lend with conditions, now with a condition on the tax it owes |
| **Uptrend, Hang Feng, ChowChow Cloud, Acco** | Lend with conditions. The conditions now name the income that may not last |
| **K. Wah, Pacific Basin, Sun Hung Kai, Johnson Electric, MTR bond** | Debt due, leases and pre-sale cash follow one definition. No level moves enough to change a decision |
| **New World** | No lend. L16 is 0.40x and L17 0.74x. L16 would need HK$3.3bn more EBITDA to reach 1.00x, and L17 fails anyway |
| **Kerry Properties** | Lend with conditions. Interest on drawn lines lowers T3 from 3.10x, but the margin is wide. An estimate, not a full rerun |
| **Melco bond** | Sell. Its waiver ended less than 12 months before the sale |
| **Instacart** | Invest with conditions. It now has a beta, but no peers were fixed in advance |
| **Yatsen, Allbirds** | Don't invest. High in two or more families, whatever the beta |
| **Oddity, Futu, Duolingo, Smart Share, GigaCloud** | Invest with conditions. A beta is now available, but not a second method |
| **Starwood, Sunlight** | No change |

### Target prices for shares tested earlier

| Share and date | Price | Target | Decision | Price about one year later |
|---|---|---|---|---|
| **Bank of Communications**, 31 March 2025 | HK$6.96 | **HK$7.09**, from the lower peer value | Buy | HK$7.04 |
| **Crystal International**, 28 March 2024 | HK$3.20 | **HK$4.31**, from the lower DCF value | Hold, documents missing | HK$6.18 |
| **Budweiser APAC**, 28 March 2024 | HK$11.52 | Range HK$11.94 to HK$13.45 | Hold | HK$9.49 |
| **BOC Hong Kong**, 31 March 2025 | HK$31.40 | Range HK$29.96 to HK$36.94 | Hold | HK$42.80 |
| **Pop Mart**, 28 March 2024 | HK$28.75 | **HK$29.66**, from the DCF | Hold | HK$153.20 |
| **ASMPT**, 28 March 2024 | HK$98.40 | **HK$76.21** from the DCF if its lower peer value decides, otherwise a range | Sell | HK$56.85 |
| **Man Wah**, 31 July 2023 | HK$6.72 | Range HK$3.85 to HK$7.97 | Sell | HK$4.42 |
| **Tencent, Li Ning, Techtronic, Vitasoy, Fairwood, Stella, Samsonite, Lenovo** | n/a | **No target price:** only one method | As before | n/a |
| **SITC**, 31 March 2025 | HK$21.15 | Range. The top end rests on a DCF of HK$132, which isn't believable | Hold | HK$34.08 |

**What this shows:** the target follows the decision, but it isn't an accurate forecast. Of the four shares with a single target, two ended close to it or moved the same way, and Pop Mart missed by a very wide margin. **Not looked up:** the latest 12 months of fund 2828.

# Round 6

## Fixed before looking at figures (30 December 2026, rule version 8)

**How they were chosen.** None was tested before, although Agricultural Bank was once a peer. Names were kept only if their own reports, or an official register, open without being blocked. Some weak names were added on purpose: Wynn Macau in 2022, Metro Bank in 2023, Rivian and Rakuten. The three SMEs are the next most recent first-time US listings of companies based in Hong Kong. Grande Group was skipped, because it is a licensed financial firm.

| Goal | Entity | Test date | Invented request |
|---|---|---|---|
| **Corporate borrower** | Henderson Land (0012) | 30 April 2025 | HK$1,000m, 5 years, 5%, general use |
| **Corporate borrower** | KLN Logistics, formerly Kerry Logistics (0636) | 30 April 2025 | Same |
| **Corporate borrower** | Wynn Macau (1128) | 29 April 2022 | HK$500m, 5 years, 8%, general use |
| **SME borrower** | Pitanium | Final prospectus, 2025. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| **SME borrower** | OFA Group | Final prospectus, 2025. Same | Same |
| **SME borrower** | Phoenix Asia Holdings | Final prospectus, 2025. Same | Same |
| **Bank borrower** | CMB Wing Lung Bank | 30 April 2025 | n/a |
| **Bank borrower** | Metro Bank (UK) | 30 September 2023 | n/a |
| **Insurer borrower** | Beazley (UK) | 31 March 2026 | n/a |
| **Shares** | China Mobile (0941) | 30 April 2025 | n/a |
| **Shares** | Geely Automobile (0175) | 30 April 2025 | n/a |
| **Shares** | Anta Sports (2020) | 30 April 2025 | n/a |
| **Shares** | Galaxy Entertainment (0027) | 30 April 2025 | n/a |
| **Shares** | Hutchison Telecommunications Hong Kong (0215) | 30 April 2025 | n/a |
| **Shares** | Luk Fook (0590) | 31 July 2025 | n/a |
| **Shares, bank** | Agricultural Bank of China (1288) | 30 April 2025 | n/a |
| **Shares, insurer** | AXA (France) | 31 March 2026 | n/a |
| **Start-up** | Klaviyo, US$30 offer price | September 2023 | n/a |
| **Start-up** | Rivian, US$78 offer price | November 2021 | n/a |
| **Start-up** | Figma, US$33 offer price | July 2025 | n/a |
| **Bond** | Alibaba 4.875% US dollar bond due 2030, sold in November 2024 | Issue date | Professional investor, held to maturity |
| **Bond** | Rakuten 11.25% US dollar bond due 2027, sold in early 2024 | Issue date | Same |
| **ETF** | Hang Seng TECH Index ETF (3032) | Latest factsheet | n/a |
| **Active fund** | Value Partners High-Dividend Stocks Fund | Latest factsheet | n/a |
| **Cash** | Airstar Bank, 3 months | December 2026 | HK$1,000,000, full protection not needed |
| **Cash** | Ant Bank (Hong Kong), 3 months | December 2026 | Same |
| **Gold** | HSBC Gold Token | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target |
| **Gold** | King Fook gold, 1 tael | December 2026 | Same |
| **Private fund, never closes** | Cliffwater Corporate Lending Fund | Latest report | Professional investor |
| **REIT** | Champion REIT (2778) | 30 December 2026 | Same |

**Peers, fixed now**

| Company | Peers |
|---|---|
| **China Mobile** | China Telecom (0728), China Unicom (0762), HKT, Singtel, KDDI, Verizon |
| **Geely** | BYD, Great Wall Motor, GAC, SAIC, Toyota, Hyundai Motor |
| **Anta** | Li Ning, Xtep, Nike, adidas, Puma, Asics |
| **Galaxy** | Sands China, Wynn Macau, MGM China, SJM, Las Vegas Sands, Wynn Resorts |
| **Hutchison Telecom** | SmarTone, HKT, HKBN, Far EasTone, Taiwan Mobile, Spark New Zealand |
| **Luk Fook** | Chow Tai Fook, Chow Sang Sang, Lao Feng Xiang, Signet, Pandora, Titan |
| **Agricultural Bank** | ICBC, China Construction Bank, Bank of China, Bank of Communications, China Merchants Bank, Postal Savings Bank, all Hong Kong shares |
| **AXA** | Allianz, Zurich, Generali, Ageas, Aviva |
| **Klaviyo** | HubSpot, Braze, Twilio, Shopify, Sprinklr |
| **Rivian** | Tesla, Lucid, NIO, XPeng, Li Auto |
| **Figma** | Adobe, Atlassian, HubSpot, Datadog, Snowflake, Autodesk |

**Rules for this round**
- It is judged by the pass standard in C5: every full test has its crucial figures, at least 25 of 30 are full tests, no wrong decision is caused by a rule, and two separate checks agree on at least 27 of 30.
- A company is replaced only if its documents can't be opened at all.
- Problems are logged. No rule changes until the round ends.
- HKEX sites and mirror copies aren't opened.

**Limits known in advance:** the later history of Metro Bank, Wynn Macau, Klaviyo, Rivian, Figma and Rakuten is partly known. CMB Wing Lung Bank's 2024 profit appeared in a search result before this list was written. Nothing has been pushed to GitHub, so this plan isn't published. Its fingerprint and time are below.

**Plan fixed:** 30 December 2026, 18:50, Hong Kong time. SHA-256 of the plan text: `bde708f2ad0d9dd0ee8dcde60d324f7858c89cf35e92d72cdbe9e69e73032e89`.

## Round 6 results (rule version 8, no rule changed)

**Round 6 did not pass.** The count of passed rounds stays at zero.

| Pass standard (C5) | Result | Met? |
|---|---|---|
| At least 25 of 30 are full tests | **21.** Not full: Henderson Land, the three SMEs, Klaviyo, Figma, the Rakuten bond, fund 3032 and Ant Bank | **No** |
| Every full test has its crucial figures, or ends in Hold or "for now" | Yes, for the 21 full tests | Yes |
| No wrong decision caused by a rule | **Galaxy is a Sell because of a rule,** and the shares then rose about 22% | **No** |
| Two separate checks agree in at least 27 of 30 | **22 of 30 at most.** They differ on China Mobile, AXA, Metro Bank, Pitanium, Phoenix Asia, Klaviyo, Figma and Cliffwater. For some funds, deposits and gold, the first check gave only an expected result | **No** |

**How it was done.** One AI did both checks. The first check took the figures from the documents and reached a decision. The second read the rules again line by line, and recalculated the eight share values with separately written code. All eight values matched. The second check didn't reread every figure in the documents. The tables show the result after the second check.

### Lending

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **Henderson Land** | L16 1.03x (Downside 0.63x). L17 0.63x without bank lines. The company says it has "abundant" committed lines but gives no figure. L3 about 15x: High | **No lend for now.** Ask for the undrawn committed amount | Not checked | Not a full test |
| **KLN Logistics** | L16 5.1x (Downside 3.2x). L17 1.8x without lines. L8 31%. T3 about 1.8x. L19 about 3%: sales to the S.F. group of HK$1,858m | **Lend** | Not checked | Can't be judged |
| **Wynn Macau** | L16 -0.18x. L17 4.75x. L3 and L8: High. T3 passes for 1 and 2 years (at least 3.15x, using cash held) and fails from 3 years (0.75x, or 0.98x with the bank line). Gaming licence due to end on 26 June 2022 | **Lend with conditions:** 2 years at most, and a signed new or extended licence first | It got a new licence and is still operating (from memory, not checked) | Yes |
| **Pitanium** | L16 12.1x on the tax charge, but 0.37x on tax paid, because about HK$11.7m of older tax was settled in the year (our estimate). L17 4.2x, or 1.2x if the bank calls its loans. T3 passes only with cash held. **Audit opinion not read** | **No lend for now.** With a clean audit opinion: Lend with conditions | Too recent | Not a full test |
| **OFA Group** | Loss of US$0.7m on sales of US$0.2m. L16 and L17 both below 1.00x, so it fails whatever the auditor says. Audit opinion not read | **No lend** | Too recent | Not a full test |
| **Phoenix Asia** | L17 10.7x. T3 11.7x. No bank loans found. Largest customer about 38%: Warning. Chairman holds 80.5%. **Audit opinion not read** | **No lend for now.** With a clean audit opinion: Lend with conditions, for the owner's guarantee | Too recent | Not a full test |

### Banks and insurers (lender goal)

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **CMB Wing Lung Bank** | CET1 14.6% against 7.5%. LCR 141%. NSFR 139%. Impaired exposures HK$3,749m, about 1.5% of its loans and bank placements. Hidden bond losses about 0% of CET1. ROE about 4%: Warning | **Lend** | Not checked | Can't be judged |
| **Metro Bank** | CET1 10.4% against 8.2%. Loss for 2022: K7 High. Three more families at Warning: bad loans 2.86%, hidden bond losses about 40% of CET1, cost-to-income about 90%. Three Warnings make a second High | **No lend** | A rescue nine days later. Some bondholders took a loss | Yes |
| **Beazley** | Solvency 281%. Combined ratio 81%. ROE 19%. Auditor reports a going concern uncertainty, only because Zurich's takeover offer could change its plans: High | **Lend with conditions:** Zurich confirms its support | The takeover closed in October 2026 and ratings rose | Too strict |

### Shares

| Share | Price | Main numbers | Decision | Target | Later | Looks right? |
|---|---|---|---|---|---|---|
| **China Mobile** | HK$81.05 | DCF HK$149.97 (32.5% a year), P/E HK$95.18 (13.9%). The US regulator opened an investigation on 21 March 2025 into whether nine Chinese companies, including its US unit, were avoiding a ban: High | **Hold** | HK$87.28 (83.78 to 92.76) | HK$84.60 plus HK$5.24 | Too cautious. Without the investigation it is a Buy |
| **Geely** | HK$16.36 | Average cash flow is negative, so there is no DCF and only one method | **Hold** | No target price | HK$22.90 plus HK$0.33 | Too cautious |
| **Anta** | HK$91.95 | DCF HK$126.32. Peers HK$79.70 and HK$85.40. The methods disagree | **Hold** | HK$92.61 to 108.36 | HK$81.15 plus HK$2.55 | Yes |
| **Galaxy** | HK$28.20 | Cash flow HK$ -6,556m, 2,943m and 6,252m in 2022 to 2024. The 3-year average gives HK$11.59 (-18.9% a year). Without 2022 it is HK$42.10 (24.7%). Peers HK$31.28 and HK$28.60 | **Sell** | HK$22.37 to 30.41 | HK$33.16 plus HK$1.20 | **No. Caused by a rule** |
| **Hutchison Telecom** | HK$1.01 | DCF HK$1.74 after licence fees owed. P/E and EV/EBITDA point in opposite directions. Dividends above profit: High | **Hold** | Range only, unreliable | HK$1.16 plus HK$0.075 | Too cautious |
| **Luk Fook** | HK$20.55 | DCF HK$28.52 (20.4%, bear 10.8%). P/E HK$30.67, EV/EBITDA HK$30.34. No High | **Buy** | HK$23.55 (21.58 to 25.42) | HK$24.64 plus HK$1.10 | Yes |
| **Agricultural Bank** | HK$4.74 | Fair P/B HK$12.45. Peers HK$4.10. The methods disagree. K8 not found | **Hold** | HK$4.50 to 6.68 | HK$6.08 plus HK$0.269 | Too cautious |
| **AXA** | EUR 39.24 | Fair P/B EUR 50.48 (17.4%). Peers EUR 39.24 (7.9%, just below the required 8%) | **Hold** | EUR 40.03 (39.27 to 43.60) | EUR 49.07 plus EUR 2.32 | Too cautious, and two readings |

"Later" is about one year after the test date, or the latest price for AXA.

### Start-ups

| Entity | Main numbers | Decision | What happened next | Looks right? |
|---|---|---|---|---|
| **Klaviyo**, US$30 | Sales +51%, makes cash, 119% net retention. Operating loss of US$55m in 2022: High in Interest cover and in Use of capital, although it has no loans. Section on legal cases not read | **Don't invest** | About US$33.50 a year later, +12% | Too strict. Not a full test |
| **Rivian**, US$78 | Almost no sales. Operating loss of US$1.0bn in 2020, with US$1.25bn of new secured notes: High in several families. No valuation possible | **Don't invest** | About US$33, -58% | Yes |
| **Figma**, US$33 | Sales +46%. Operating loss of US$877m in 2024, mostly one-time share pay: High in two families. The peer sales multiple gives about US$20 | **Don't invest** | US$24.32, -26% | Yes, but not a full test: the prospectus was too large to open |

### Bonds, funds, cash, gold and alternatives

| Entity | Main numbers | Decision | What happened next |
|---|---|---|---|
| **Alibaba 4.875% 2030** | Spread about 0.66 points. B1 about 21x at an A rating | **Buy** | Not checked |
| **Rakuten 11.25% 2027** | Spread about 8.2 points: below the 10-point distress line. B1 7.1x at BB. L16 is below 1.00x. L17 not found, because cash of the bank and of the rest of the group isn't shown apart | **Hold**, information missing | Not a full test. Its outlook was later raised |
| **Hang Seng TECH ETF (3032)** | F1 -0.36 points over one year (-1.02 in 2025, below the High line of twice the charge). Charge 0.66%. Size above HK$4bn. **F4 not settled:** sources disagree on what similar funds charge (0.25% to 1.49%). F2 not checked | **Hold,** information missing | Not a full test |
| **Value Partners High-Dividend** | Five years +27.1% against +42.4% for the index (+86.1% for the high-dividend index): F6 High. Largest holding 9.7%. Charge 1.47%, below two similar funds (1.55% and 1.85%). With its 2025 performance fee, the cost was 5.17% | **Hold:** compare with a cheaper index fund | Too recent |
| **Airstar Bank, now EleBank**, HK$1m | 2.90% for 3 months, close to similar offers. HK$200,000 above the protection limit | **Deposit with conditions:** split between banks | Too recent |
| **Ant Bank**, HK$1m | 3-month rate not found | **Don't deposit for now** | Not a full test |
| **HSBC Gold Token** | Margin at most 2% in trading hours, 5% outside. Allocated gold, but no delivery. G3 1.44x | **Buy**, in trading hours only | Too recent |
| **King Fook gold, 1 tael** | HK$36,120 against a spot value of HK$33,576. G1 +7.6%: High. 9.7% lost on selling back. G3 1.44x | **Hold:** find a cheaper product | Too recent |
| **Cliffwater Corporate Lending** | Withdrawals limited in all four quarters of 2026, with 14% to 17% asked for: High. About 9.4% a year since launch, to February 2026. Borrowing about 22% of net assets in September 2026 (a finance blog): Warning. S&P gave about 25%. Above 30% would be a second High, and Don't invest | **Invest with conditions:** proof of the borrowing figure from the fund's own report | Too recent |
| **Champion REIT** | Price 66% below NAV: High. Borrowing 25.4% of assets. Valuations six months old: Warning | **Invest with conditions:** a written reason for the discount, and the next independent valuation | Too recent |

### Did the rules work?

- **30 cases.** 5 look right, plus Figma. 1 is wrong because of a rule. 7 look too cautious. 16 can't be judged.
- **The failing names were caught:** Metro Bank, Rivian, and Wynn Macau's loan cut to 2 years.
- **The rules lean cautious.** Six of the eight shares were Hold and only one was Buy. Seven of the eight then rose. That is one rising market, so it isn't proof that the levels are too strict.
- **Missing documents cost nine full tests.** That is a problem of access, not of the rules, but the agent will meet it too.
- **The three-Warnings rule worked.** It turned Metro Bank from "Lend with conditions" into "No lend". The first check missed it.

### Proposed rule changes, not applied

| # | Problem | Text to add or replace | Effect |
|---|---|---|---|
| **119**, must fix. **Reworded** | **A year in which the authorities closed the business distorts the 3-year average.** Seen in: Galaxy | Add to A4.7, "Unusual" cash flow: "If an official source shows that the authorities closed or limited the main business in one of the three years, that the limit has ended, and that sales in that year were less than half of the latest year's, also work out the average without that year. Show both. If the two give different decisions, the decision is Hold. If they give the same one, it stands." The half is a new number of our own | Galaxy: Hold. No other logged case changes |
| **120**, must fix. **Reworded** | **A value almost equal to the price counts as a second method in favour.** Seen in: AXA | Add to A4.7: "A method says the share is worth more only if its value is above the price after trading costs (value x 0.99783)." | AXA: the methods disagree, so Hold, one reading. No other logged case changes |
| **121**, **withdrawn** | **An investigation into a small unit blocks a Buy.** Seen in: China Mobile only | None. A 1% limit would be a new number resting on one company | Known limit |
| **122**, **withdrawn** | **A going concern note caused only by a takeover offer.** Seen in: Beazley only | None until a second case is found | Known limit |
| **123**, can wait | **No risk-free rate for euro and pound shares.** Seen in: AXA | Add to A4.5: "For other currencies, use the 10-year government yield of that currency. For the euro, use Germany's." | None. AXA was tested this way |

### Are the fixes one-sided? Checked against other companies

Hans asked for this before any rule changes. No rule has changed.

**119, on 18 companies in travel, gambling, hotels, restaurants and shops.** Test date 30 April 2025, Yahoo Finance figures, one flat 9% rate. This is a rough screen, not full tests. The 3-year average is used for only five of them:

| Company | 2022 sales / 2024 sales | Return with 2022 | Without 2022 | Next year |
|---|---|---|---|---|
| **Galaxy** | 26% | -14% | 28% | +22% |
| **SJM** | 23% | No DCF, average negative | 41% | -5% |
| **Melco** | 29% | No DCF, average negative | -42% | +12% |
| **Hongkong and Shanghai Hotels** | 41% | No DCF | No DCF | +10% |
| **Miramar** | 48% | 42% | 46% | +26% |

- The first wording always capped the result at Hold. That would have blocked Miramar, where both averages agree, so the cap now applies only when they differ.
- Without the "less than half" test, the fix could also reach ordinary weak years. Li Ning and Vitasoy were correctly rated Sell, and neither is touched by the new wording: Li Ning uses its latest year, and Vitasoy's sales didn't halve (from general knowledge, not rechecked).

**120, on eight logged shares.** The first wording, "the lower of the two values decides", was wrong:
- It would have turned **Pop Mart** from Hold into Sell (-0.2% a year on its peer value). The share then rose 433%.
- **Correction:** an earlier version of this log said that Bank of Communications would probably become Hold. It wouldn't. Its lower value still gives 10.6% a year, or 8.6% after its new shares, against 8% required.
- The new wording changes only values up to 0.22% above the price.

**121 and 122** each rest on one company, so they are withdrawn. **123** changes no decision and applies to every share in those currencies.

### Known limits, no fix proposed

- **An investigation into a small unit** counts as High for the whole company (China Mobile).
- **A going concern note caused only by a takeover offer** counts as High (Beazley).
- **Operating losses count twice for a company with no loans** (Klaviyo, Figma). Interest cover and Use of capital both turn High. A fix would also loosen Allbirds, which later lost 80%, so it needs more tests first.
- **Settling old tax bills lowers L16 for one year** (Pitanium). The decision stays reasonable.
- **Bank lines without a figure** (Henderson Land) end in "No lend for now", even for a large company. That is what the rules intend.
- **A P/E above 100x** makes the peer range useless (Hutchison Telecom).

### Limits of this round

- **One AI chose the cases, tested them and checked them.** It is the same AI that wrote version 8. No person has checked the figures.
- **Documents dated after the test date:** OFA Group's figures come from a filing of September 2025, later than its first listing.
- **Not taken from the main document:** Figma (articles and Yahoo Finance), Cliffwater (news and rating notes), Alibaba's ratings (search extracts), and parts of Pitanium, Phoenix Asia and Klaviyo (automatic summaries of the prospectus). **The auditors' reports of the three SMEs weren't read:** the page reader cuts off before the end of these long filings. A person can open them in a browser.
- **Unverified:** the Chinese and German 10-year yields, and AXA's 2023 ROE.
- **News checks were thin.** Only some names had their own news search, and few were searched in Chinese. Later events weren't searched for the cases marked "Not checked".
- **Not fully blind.** The later history of Metro Bank, Wynn Macau, Klaviyo, Rivian, Figma and Rakuten was partly known.

### Sources

- **Company reports:** Henderson Land, KLN Logistics, Wynn Macau, CMB Wing Lung Bank, Metro Bank, Beazley, China Mobile, Geely, Anta, Galaxy, Hutchison Telecom, Luk Fook, Agricultural Bank, AXA, Rakuten (third quarter of 2023) and Champion REIT (interim report 2026), from their own websites.
- **Prospectuses and filings:** [Pitanium](https://www.sec.gov/Archives/edgar/data/2046573/000164117225012990/form424b4.htm), [OFA Group](https://www.sec.gov/Archives/edgar/data/2036307/000149315225015721/formf-1a.htm), [Phoenix Asia](https://www.sec.gov/Archives/edgar/data/2035709/000164117225006129/form424b3.htm), [Klaviyo](https://www.sec.gov/Archives/edgar/data/1835830/000162828023032570/klaviyoincfinalprospectus.htm), [Rivian](https://www.sec.gov/Archives/edgar/data/1874178/000119312521328239/d157488d424b4.htm).
- **Figma:** [Tomasz Tunguz](https://tomtunguz.com/figma-s1-analysis/), [CJ Gustafson](https://cjgustafson.substack.com/p/figma-ipo-s1-breakdown), [Sacra](https://sacra.com/c/figma/).
- **Bonds:** [Alibaba](https://www.businesswire.com/news/home/20241119897976/en), [Rakuten](https://global.rakuten.com/corp/news/press/2024/0131_02.html).
- **Funds, cash and gold:** [3032 key facts](https://www.hangsenginvestment.com/cms/ivp/hsvm/document/3032_kfs_listed_e.pdf), [Value Partners factsheet, November 2026](https://www.valuepartners-group.com/ftp/files/reports/vphy/001_fact_sheet/eng/vphy_fact_sheet_2026-11-01_en.pdf), [EleBank rates](https://www.elebank.com/en-hk/hkprime.html), HSBC Gold Token brochure, King Fook price page. US inflation comes from the Bureau of Labor Statistics.
- **Cliffwater:** [withdrawal limits](https://stockanalysis.com/news/cliffwater-caps-fund-withdrawals-q4-2026/), [borrowing, S&P](https://www.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/101658392), [return to February 2026](https://missionwealth.com/wp-content/uploads/2026/03/CCLFX-Fact-Page-Feb-2026.pdf).
- **News:** [US regulator and China Mobile](https://www.skadden.com/insights/publications/2025/04/fcc-council-on-national-security-launches-investigation), [Metro Bank](https://www.skadden.com/insights/publications/2023/10/the-implications-of-metro-bank), [Beazley](https://www.insurancebusinessmag.com/us/news/breaking-news/beazley-credit-ratings-lifted-as-zurich-integration-gets-underway-598753.aspx).
- **Prices and peer figures:** Yahoo Finance. **Risk premiums and betas:** Damodaran.


# Round 7

## Fixed before looking at ratios (30 December 2026, rule version 9)

**How they were chosen.** None was a test case before. The main documents were checked first, so that a round isn't lost to closed files. This favours companies with open reports, and that is a limit. Weak names were added on purpose: Regal Hotels, Echo, Rongzun, Co-operative Bank in 2017, Made.com and Vedanta. **Genting Singapore and Singapore Airlines** each had a year limited by the authorities in their last three, so they test change 119 in two sectors. JD Sports and the two Singapore shares test change 123.

| Goal | Entity | Test date | Invented request |
|---|---|---|---|
| **Corporate borrower** | CK Infrastructure (1038) | 30 April 2025 | HK$1,000m, 5 years, 5%, general use |
| **Corporate borrower** | Regal Hotels International (0078) | 30 April 2025 | Same |
| **Corporate borrower** | Tsui Wah (1314) | 31 July 2024 | HK$50m, 5 years, 6%, monthly, general use |
| **SME borrower** | Echo International (8218) | 29 August 2025 | HK$3m, 5 years, 6%, monthly, general use |
| **SME borrower** | Rongzun International | 31 July 2025 | Same |
| **SME borrower** | Kinetix Systems (IT services) | 30 April 2026 | Same |
| **Bank borrower** | Shanghai Commercial Bank | 30 April 2025 | n/a |
| **Bank borrower** | The Co-operative Bank (UK) | 28 April 2017 | n/a |
| **Insurer borrower** | Hiscox (Bermuda) | 31 March 2026 | n/a |
| **Shares** | Genting Singapore (G13) | 30 April 2024 | n/a |
| **Shares** | Singapore Airlines (C6L) | 28 June 2024 | n/a |
| **Shares** | JD Sports (UK) | 30 May 2025 | n/a |
| **Shares** | CK Hutchison (0001) | 30 April 2025 | n/a |
| **Shares** | CNOOC (0883) | 30 April 2025 | n/a |
| **Shares** | Midea (0300) | 30 April 2026 | n/a |
| **Shares, bank** | China Construction Bank (0939) | 30 April 2025 | n/a |
| **Shares, insurer** | AIA (1299) | 30 April 2025 | n/a |
| **Start-up** | Oxford Nanopore, 425p offer price | September 2021 | n/a |
| **Start-up** | Made.com, 200p offer price | June 2021 | n/a |
| **Start-up** | Raspberry Pi, offer price in the prospectus | June 2024 | n/a |
| **Bond** | Meituan 4.5% US dollar bond due 2028 | Issue, September 2024 | Professional investor, held to maturity |
| **Bond** | Vedanta Resources 10.875% US dollar bond due 2029 | Issue, September 2024 | Same |
| **ETF** | Global X China Electric Vehicle and Battery ETF (2845) | December 2026 | n/a |
| **Active fund** | Schroder Asian Asset Income Fund | Latest factsheet | n/a |
| **Cash** | livi bank, 3 months | December 2026 | HK$1,000,000, full protection not needed |
| **Cash** | Shanghai Commercial Bank, 3 months | December 2026 | Same |
| **Gold** | Hang Seng Gold ETF (3170) | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target |
| **Gold** | CMB Wing Lung Bank gold passbook | December 2026 | Same |
| **Private fund, never closes** | Blue Owl Credit Income | Latest report | Professional investor |
| **REIT** | Prosperity REIT (0808) | 30 December 2026 | Same |

**Peers, fixed now**

| Company | Peers |
|---|---|
| **Genting Singapore** | Las Vegas Sands, Sands China, Galaxy, MGM China, Wynn Macau, MGM Resorts, Genting Malaysia |
| **Singapore Airlines** | Cathay Pacific, Qantas, ANA, Japan Airlines, Lufthansa, IAG |
| **JD Sports** | Dick's, Foot Locker, Frasers, Next, Nike, adidas |
| **CK Hutchison** | Jardine Matheson, Swire Pacific, CITIC, Fosun, Itochu, Samsung C&T |
| **CNOOC** | PetroChina, Sinopec, ConocoPhillips, Woodside, EOG, Inpex |
| **Midea** | Haier Smart Home, Gree, Hisense Home Appliances, Whirlpool, Electrolux, LG Electronics |
| **China Construction Bank** | ICBC, Agricultural Bank, Bank of China, Bank of Communications, China Merchants Bank, Postal Savings Bank, all Hong Kong shares |
| **AIA** | Prudential, China Life, Ping An, Manulife, Sun Life, China Pacific Insurance |
| **Oxford Nanopore** | Illumina, Pacific Biosciences, 10x Genomics, Bio-Techne, Quanterix |
| **Made.com** | Wayfair, Westwing, home24, Zalando, ASOS |
| **Raspberry Pi** | Nordic Semiconductor, Logitech, Garmin, Lattice, Ambarella |

**Rules for this round**
- It is judged by the pass standard in C5.
- A separate AI agent does the second check from the same documents and rules. It isn't told the first answer. It is the same kind of AI, so it isn't independent in the way a person would be.
- A company is replaced only if its documents can't be opened at all. No rule changes until the round ends. HKEX sites and mirror copies aren't opened.

**Limits known in advance:** the later history of Made.com, Co-operative Bank, Oxford Nanopore and Raspberry Pi is partly known. Search results showed a few headline figures before this list was written: revenue for the three SMEs, the net loss for Regal, capital and liquidity for Shanghai Commercial Bank, debt for Vedanta, and gearing for Prosperity REIT. The plan isn't published.

**Fingerprint (SHA-256) of this plan:** `15e3de4f5bfcb4746db12086a13c979d840721e1dbeda9caee71b2a4696e650e`, recorded 2026-12-30 19:35 HKT.

**Correction, recorded 2026-12-30 19:36 HKT, before any ratios were worked out.** Echo, Rongzun and Kinetix are listed, and A3.10 says an SME isn't listed. For this test, treat them as unlisted, as round 6 did with companies about to list. Their staff numbers and sales then decide if they are SMEs or large companies. The loan stays the same.

## Checks finished before round 7

- **Rule 119 on a wider list:** it applies to 10 of 38 companies screened, and changes only Galaxy (Sell to Hold).
- **Rule 120 on 18 share values:** it changes only AXA, where the two methods now disagree (Hold). **Rule 123** changes no decision.
- **Version 9 file check:** no undefined checks, table errors or long dashes. Source [A119] is listed but not used.

## Round 7 results (rule version 9, no rule changed)

**Round 7 did not pass.** The count of passed rounds stays at zero. Only round 8 is left, so two passed rounds are no longer possible under C5. Testing stops here.

| Pass standard (C5) | Result | Met? |
|---|---|---|
| At least 25 of 30 are full tests | **26 on a strict count.** Not full: Schroder (F6), CK Hutchison (no second valuation method), Co-operative Bank (K3), 2845 (F4 rests on one fund). The second check counted 29 | Yes |
| A case with a missing crucial figure ends in Hold or "for now" | **Two didn't.** Co-operative Bank is No lend without K3. My first check gave Schroder a Buy with an estimated F6, which C5 doesn't allow | **No, read strictly** |
| No wrong decision caused by a rule | **CK Infrastructure is a No lend because of a rule.** AIA is probably a wrong Sell because of a rule | **No** |
| Two separate checks agree in at least 27 of 30 | **29 of 30.** Only Schroder differs | Yes |

**How it was done.** The first check was finished and locked before the second was read (SHA-256 `f62b9be0abf60eda7b64533800016da89ab5052639a8931e2d31c0b0974763e7`). A separate AI agent did the second check from the same documents and rules, in a folder without the first answers. It is the same kind of AI, so shared mistakes are possible.

### Decisions

| Case | First check | Second check | Main reason |
|---|---|---|---|
| **CK Infrastructure** | No lend | No lend | L16 and L17 below 1.00x without joint venture and associate income |
| **Regal Hotels** | No lend | No lend | L16 0.31x to 0.36x, L17 0.08x |
| **Tsui Wah** | Lend | Lend | L16 12.1x, lowest T3 1.07x |
| **Echo** | No lend | No lend | Negative EBITDA, L17 0.46x |
| **Rongzun** | Lend with conditions | Lend with conditions | L16 below 1.00x, L17 above 9x, L18 High |
| **Kinetix** | Lend with conditions | Lend with conditions | L9 74% High, L16 11.9x to 13.8x |
| **Shanghai Commercial Bank** | Lend with conditions | Lend with conditions | K4 4.79% High, K1 25.1% |
| **Co-operative Bank** | No lend | No lend | Capital guidance not met, £477m loss, going concern uncertainty. K2 213.5%, K3 not found |
| **Hiscox** | Lend | Lend | N1 233%, N2 87.8%, N3 17.1% |
| **Genting Singapore** | Hold | Hold | The December 2023 fine isn't shown to be fixed |
| **Singapore Airlines** | Hold | Hold | The two methods disagree |
| **JD Sports** | Buy | Buy | DCF about 138p against 84.12p, peers agree |
| **CK Hutchison** | Hold | Hold | Only three valid peers |
| **CNOOC** | Buy | Buy | DCF about HK$43 against HK$16.76, peers agree |
| **China Construction Bank** | Hold | Hold | The two methods disagree |
| **AIA** | Sell | Sell | Both methods well below HK$58.10 |
| **Midea** | Hold | Hold | The two methods disagree |
| **Oxford Nanopore** | Don't invest | Don't invest | Operating loss, High in two or more families |
| **Made.com** | Don't invest | Don't invest | Operating loss, L9 99% |
| **Raspberry Pi** | Invest with conditions | Invest with conditions | Only three valid peers |
| **Meituan bond** | Buy | Buy | Baa2/BBB+/BBB, B1 8.7x |
| **Vedanta bond** | Sell | Sell | Distressed exchange, January 2024 |
| **Global X 2845** | Hold | Hold | BYD is 20.49% across two share lines |
| **Schroder Asian Asset Income** | **Buy** | **Hold** | F6 not found. **Hold is right under C5** |
| **livi deposit** | Deposit with conditions | Deposit with conditions | HK$200,000 above the protection limit |
| **Shanghai Commercial deposit** | Deposit with conditions | Deposit with conditions | Same |
| **Hang Seng Gold ETF** | Buy | Buy | G3 1.44x, 5% is on target |
| **CMB Wing Lung gold** | Buy | Buy | Same |
| **Blue Owl Credit Income** | Don't invest | Don't invest | Net debt 0.88x of NAV, withdrawals capped |
| **Prosperity REIT** | Invest with conditions | Invest with conditions | 67% discount to NAV |

### Did the rules work?

- **CK Infrastructure (A3.2): wrong because of a rule.** EBITDA leaves out associates and joint ventures, where this company earns most of its money. It received HK$5,448m of cash dividends from them, against HK$19,241m of borrowings, and was rated A/Stable. With those dividends, L16 is about 6.5x to 7.2x and L17 about 1.13x to 1.15x: Lend, or Lend with conditions. A3.2 says to show this second figure, but not that it can change the decision.
- **AIA (A4.9): probably wrong because of a rule.** The fair P/B method uses past accounting profit and book value, and leaves out future profit on policies already sold. The share traded at about 1.12x embedded value. On operating profit, the first method gives a return of about 6% a year: Hold.
- **Oxford Nanopore: strict, not counted as wrong.** The second check doubted it, because an operating loss sets off two families. Earlier loss-making offers were treated the same way.
- **The weak names were caught:** Regal, Echo, Co-operative Bank, Made.com, Vedanta and Blue Owl.

### Differences in figures that changed no decision

- **CK Hutchison:** the second check's DCF (HK$43) left out interest paid, which A4.7 says to add back. The first check's value is about HK$86.
- **CK Infrastructure:** the checks found different own EBITDA (about HK$0.5bn and -HK$0.2bn), partly from how loan interest income is taken out. Not resolved. Both fail the core test.
- **Vedanta's L17** wasn't worked out in either check. Added after comparing them: about 0.83x, from (1,959 + 4,718 - 351 - 1,840) / (3,378 + 2,019) in US$ million, without undrawn lines. It doesn't change the Sell.

### Share prices afterwards

Price only, to 30 December 2026. This doesn't decide if a result was right.

| Share | Decision | From | To | Dividends per share |
|---|---|---|---|---|
| **Genting Singapore** | Hold | S$0.915 | S$0.55 | 0.12 |
| **Singapore Airlines** | Hold | S$6.90 | S$6.81 | 1.22 |
| **JD Sports** | Buy | 84.12p | 78.20p | 2.27p |
| **CK Hutchison** | Hold | HK$43.80 | HK$64.85 | 4.57 |
| **CNOOC** | Buy | HK$16.76 | HK$22.44 | 2.88 |
| **China Construction Bank** | Hold | HK$6.38 | HK$10.67 | 0.90 |
| **AIA** | Sell | HK$58.10 | HK$73.75 | 3.78 |
| **Midea** | Hold | HK$89.70 | HK$105.00 | 4.95 |
| **Oxford Nanopore** | Don't invest | 425p offer | 222.8p | 0 |
| **Raspberry Pi** | Invest with conditions | 280p offer | 584.5p | 0 |

### Known limits after seven rounds

No rule was changed. Each line says what the agent should show a person until the team decides.

| # | Limit | Where | What to do for now |
|---|---|---|---|
| **1** | **Holding companies** that earn through associates and joint ventures can get a wrong No lend, and an unstable DCF | A3.2, A4.7 | Show the figure with cash dividends beside it, and send the case to a person |
| **2** | **Life insurers** can get a wrong Sell, because future profit on policies already sold is left out | A4.9 | Show price to embedded value and operating ROE, and send any Sell to a person |
| **3** | **Loss-making growth companies** nearly always get Don't invest, even with no loans | A2.2, A5.4 | Say that an operating loss is the cause |
| **4** | **An active fund whose benchmark isn't published clearly** can't be judged | A8.2, F6 | Hold |
| **5** | **One company held through two share lines:** F3 doesn't say to add them | A8.2, F3 | Add them, and say so |
| **6** | **Former managers under investigation:** A2.5 doesn't say if they count (CNOOC, CCB). CNOOC would become Hold | A2.5 | Show the event and both results |
| **7** | **A finished distressed exchange** has no date after which it stops being Critical | A7.5 | Critical, with the date shown |
| **8** | **A small regulator's fine** can hold a share at Hold | A2.5 | Look for an official statement that the fault is fixed |
| **9** | **Private credit funds and Hong Kong REITs** may often be High on borrowing or discount, because of how these markets work. Two cases, so not proven | A10.2 | Say that it may be common for the type |
| **10** | **Paper gold** is a claim on the bank and isn't covered by deposit protection. No level catches this | A9 | State it as a risk |
| **11** | **Customer advances** count as liabilities in L9 (Kinetix) | A3.3 | Show L9 with and without them |

The limits listed after rounds 5 and 6 still apply.

### Limits of this round

- **The same kind of AI wrote the rules and did both checks.** 29 of 30 shows that the rules give a repeatable answer, not that the answers are right. No person has checked the figures.
- **Easy documents.** Companies were chosen partly because their reports are open, which favours large ones.
- **Not fully blind.** The later history of some names was partly known, and a script printed later prices before the first check was final.
- **The second check was started twice.** The first run was stopped early and isn't used.
- **Estimates:** the Singapore 10-year yields, part of Raspberry Pi's cash flow, and October 2025 US inflation, which wasn't published.
- **Thin news checks** for funds, deposits and gold. Some news items come from search extracts only.
- **Details added while writing version 9** that weren't in the approved wording: an audited report counts as proof, only one closed year is left out, and a negative average means Hold. Rule 119 wasn't triggered in this round, so it has no fresh test.

### Sources

- **Company documents:** [CK Infrastructure](https://www.cki.com.hk/english/PDF_file/annualReport/2024/cki_ar24_full.pdf), [Regal](https://www.regal.com.hk/regal/annual/2024/E_78_24AR.pdf), [Tsui Wah](https://www.tsuiwah.com/images/report/eng_report/annual/2024_annual.pdf), [Echo](http://www.echogroup.com.hk/pdf/20250822224933E.pdf), [Rongzun](https://api.aconnect.com.hk/Attachment/Web/0acc9b76-c0f2-4e5b-8139-69ef404951be), [Kinetix](https://www.kinetix.com.hk/ir_files/2026/0421/2026042100269.pdf), [Shanghai Commercial Bank](https://vpr.hkma.gov.hk/statics/assets/doc/100074/ar_24/ar_24_eng.pdf), [Co-operative Bank](https://www.co-operativebank.co.uk/pdfs/bank/investorrelations/annualreports/2016-Annual-Report.pdf), [Hiscox](https://cdn.bma.bm/documents/2026-07-16-21-20-40-Hiscox-Ltd-2025-Financial-Statement-Group.pdf), [Genting Singapore](https://gentingsingapore.listedcompany.com/newsroom/20240327_061002_G13_82KNL3FSP6IJY2HS.1.pdf), [Singapore Airlines](https://www.singaporeair.com/content/dam/sia/web-assets/pdfs/about-us/information-for-investors/financial-results/AuditedFS-fy2324.pdf), [JD Sports](https://www.jdplc.com/wp-content/uploads/2026/07/24467_JD_Sports_AR25_Web.pdf), [CK Hutchison](https://www.ckh.com.hk/upload/attachments/en/pr/e_CKHH_AR_2024_full_20250320.pdf), [CNOOC](https://www.cnoocltd.com/english/investorrelations/reports/annualreport/202504/P020250408585333246566.pdf), [China Construction Bank](https://en.ccb.com/eng/attachDir/2025/04/2025042816375133571.pdf), and the annual reports of AIA (2024) and Midea (2025) from their own websites.
- **Offers and bonds:** [Oxford Nanopore](https://nanoporetech.com/api/assets/f/196663/x/6a2805c20b/prospectus.pdf), [Made.com](https://lexismarkettracker.lexisnexis.com/documents/0035/35688/169381/MT_Made.com%20Group_prospectus_16%20June%202021.pdf), [Raspberry Pi](https://data.fca.org.uk/artefacts/NSM/Portal/NI-000098822/NI-000098822.pdf), [Meituan](https://media-meituan.todayir.com/20241003121601732511393121_en.pdf), [Vedanta report](https://vedantaresources.com/uploads/investor-overview/financial-results/Vedanta_Resource_Integrated_Annual_Report_Final_Website_Version.pdf), [Vedanta prospectus](https://links.sgx.com/1.0.0/prospectus-circulars/53248).
- **Funds, cash, gold and alternatives:** [2845](https://www.globalxetfs.com.hk/funds/china-electric-vehicle-etf/), [Schroder](https://api.schroders.com/document-store/HKUT-Asian-Asset-Income-Fund-PKFSAPAC-HKEN.pdf), [livi](https://www.livibank.com/pdf/Annual-Report-English.pdf), [deposit rates](https://www.stashaway.hk/r/best-hkd-time-deposit-interest-rates-and-offers), [Hang Seng Gold ETF](https://fsm.global/sg/fsm/admin/etf/factsheet/factsheet_HKEX_3170.pdf), [CMB Wing Lung gold](https://www.cmbwinglungbank.com/wlb_corporate/files/UserFiles/File/pdf/En/EnProductKeyFactsStatement.pdf), [Blue Owl](https://www.sec.gov/Archives/edgar/data/0001812554/000119312526411315/d136475dex991.htm), [Prosperity REIT](https://prosperityreit.com/storage/media/5317/e-Interim-Results-Announcement-2026.pdf).
- **News:** [Genting's fine](https://www.ggrasia.com/gra-cancels-an-rws-employee-licence-fines-op-us1-7mln/), [Vedanta's selective default](https://www.bloomberg.com/news/articles/2024-01-12/vedanta-cut-to-selective-default-by-s-p-after-debt-extension), [Co-operative Bank sale](https://www.rte.ie/news/business/2017/0213/852204-co-operative-bank-for-sale/), [Panama and CK Hutchison](https://www.yahoo.com/news/panamas-attorney-general-opens-investigation-194621018.html), [CNOOC's former manager](https://m.jiemian.com/article/10922440.html).
- **Prices and peer figures:** Yahoo Finance. **Risk premiums and betas:** Damodaran. **UK yield:** Bank of England, 4.59% on 30 May 2025. **US inflation:** [Bureau of Labor Statistics](https://www.bls.gov/news.release/cpi.t01.htm).

# Before version 10 (31 December 2026)

**Dixon asked for testing to go on until at least 27 of 30 cases pass (90%).** C5 had said that testing stops after round 8, so this changes the stopping rule after a failed round. Every round is reported, also the ones that fail.

**How round 7 counts.** A case passes if both checks agree, the evidence supports the decision, and the rule on crucial figures is met (C5). CK Infrastructure, AIA and Schroder don't pass, which gives 27 of 30. Under the older wording, Co-operative Bank doesn't pass either: 26. This count was written after round 7, so it doesn't make round 7 a pass.

**Version 10 has seven changes, 124 to 130** (C1). Each was screened on other companies first. The lists and figures are in [test_records/version_10/screens.md](test_records/version_10/screens.md).

- **124, groups that earn through associates:** changes 14 of 253 company-years, at eight groups. All troubled developers still fail.
- **125, life insurers:** moves three of 19 insurers from Sell to Hold.
- **126, customers' advances in L9:** changes the level for eight of 63 companies.
- **127 to 130** settle open questions from round 7. They weren't screened on a list of companies.

**Not fixed, still known limits:** loss-making growth companies, the DCF of holding companies, a small regulator's fine, paper gold, private credit funds and REITs with a deep discount.

**Two AI reviews of the draft found 17 different points.** All were corrected before the freeze.

# Round 8 (31 December 2026, rule version 10)

The [plan](test_records/round_8/plan.md) was pushed to GitHub before any ratio was worked out. Full records: [first check](test_records/round_8/first_check.md), [second check](test_records/round_8/second_check.md).

**Round 8 did not pass. 21 of 30 cases pass, against a target of 27.** The count of passed rounds stays at zero.

| Standard (C5) | Result | Met? |
|---|---|---|
| 1. Crucial figures | SMIC and Phoenix had no usable valuation, but the figures found already gave Sell. China Shenhua and the Allianz fund ended in Hold | Yes |
| 2. At least 25 full tests | 26 on the strict count. Not full: SMIC, China Shenhua, Phoenix, Allianz | Yes |
| 3. No wrong decision caused by a rule | **Direct Line and Phoenix are wrong because of rules.** Five more are doubted by both checks: DFI, WH Group, Swiss Life, Reddit and Baidu | **No** |
| 4. The same decision in at least 27 | 28. Chinese Estates and BYD Electronic differ | Yes |
| **Cases that pass, target 27** | **21** | **No** |

| # | Case | First check | Second check | Evidence supports it? | Passes? |
|---|---|---|---|---|---|
| 1 | Yuexiu | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 2 | Chinese Estates | Lend with conditions | No lend | yes / yes | **No** |
| 3 | DFI Retail | Lend with conditions | Lend with conditions | doubtful / doubtful | **No** |
| 4 | K-Tech | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 5 | MasterBeef | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 6 | Skyline Builders Group | No lend | No lend | yes / yes | Yes |
| 7 | OCBC Bank (Hong Kong) | Lend | Lend | yes / yes | Yes |
| 8 | Silvergate Capital Corporation | No lend | No lend | yes / yes | Yes |
| 9 | Direct Line Insurance Group | No lend | No lend | doubtful / no | **No** |
| 10 | Hang Lung Properties (0101) | Sell | Sell | doubtful / yes | Yes |
| 11 | Alibaba Health (0241) | Sell | Sell | yes / yes | Yes |
| 12 | BYD Electronic (0285) | Buy | Hold | doubtful / yes | **No** |
| 13 | WH Group (0288) | Hold | Hold | doubtful / doubtful | **No** |
| 14 | SMIC (0981) | Sell | Sell | yes / yes | Yes |
| 15 | China Shenhua (1088) | Hold | Hold | yes / yes | Yes |
| 16 | China Minsheng Bank (1988.HK) | Hold | Hold | yes / yes | Yes |
| 17 | Swiss Life (SLHN.SW) | Sell | Sell | doubtful / doubtful | **No** |
| 18 | Phoenix Group (now Standard Life plc) | Sell | Sell | no / doubtful | **No** |
| 19 | Reddit | Don't invest | Don't invest | doubtful / doubtful | **No** |
| 20 | Deliveroo | Don't invest | Don't invest | yes / yes | Yes |
| 21 | Ibotta | Invest with conditions | Invest with conditions | yes / yes | Yes |
| 22 | Baidu | Hold | Hold | doubtful / doubtful | **No** |
| 23 | eHi Car Services 12% notes due 2027 | Sell | Sell | yes / yes | Yes |
| 24 | iShares Core MSCI China ETF (2801) | Buy | Buy | yes / yes | Yes |
| 25 | Schroder ISF Hong Kong Equity | Hold | Hold | yes / doubtful | Yes |
| 26 | Allianz Income and Growth (AM USD) | Hold | Hold | yes / yes | Yes |
| 27 | DBS Bank (Hong Kong) | Deposit with conditions | Deposit with conditions | yes / yes | Yes |
| 28 | Value Gold ETF (3081) | Buy | Buy | yes / yes | Yes |
| 29 | Blackstone Real Estate Income Trust (BREIT) | Invest with conditions | Invest with conditions | yes / yes | Yes |
| 30 | Hui Xian REIT (87001) | Invest with conditions | Invest with conditions | yes / doubtful | Yes |

## What went wrong, by cause

| Cause | Cases in this round | Seen before |
|---|---|---|
| **One loss counts in two families** | Direct Line, Phoenix, Reddit | Klaviyo, Figma, Oxford Nanopore |
| **A small fine or inquiry is High, whatever its size** | WH Group, Baidu, partly SMIC and BYD Electronic | China Mobile, Genting Singapore |
| **L8 and L9 use property levels and count shop leases** | DFI | Not seen before |
| **The 8% floor in a currency with very low interest rates** | Swiss Life | Not seen before |
| **A director's undrawn loan: is it a bank line?** | Chinese Estates | Not seen before |
| **A value only 0.2% above the price counts as support** | BYD Electronic | AXA |

**Known limits, no wrong decision:** the DCF recipe treats a landlord's building costs as permanent (Hang Lung), growth bought with an acquisition is faded over ten years (BYD Electronic), a contractor's unbilled work isn't covered by the trade loan rule (Skyline), nothing tests falling payouts at a listed REIT (Hui Xian), and A3 doesn't say if a REIT's assets are at cost or fair value (BREIT).

No rule was changed during the round.

# Round 9 (31 December 2026, rule version 11)

The [plan](test_records/round_9/plan.md) was pushed to GitHub before any ratio was worked out. Full records: [first check](test_records/round_9/first_check.md), [second check](test_records/round_9/second_check.md). The screens and the review before version 11 are in [screens.md](test_records/version_11/screens.md).

**Round 9 did not pass. 24 of 30 cases pass, against a target of 27.** The count of passed rounds stays at zero. The counting rule was the same as in round 8.

**Correction, same day: one case wasn't new.** WellChange (case 5) was already a test case in round 3, with the same request, and change 66 was written partly from it. The plan said that none was a test case before. That was wrong: the name check missed a different spelling, "Wellchange". WellChange passes, so **without it the result is 23 of 29.** The round fails either way. Also related, but not the same case: Regal REIT's parent Regal Hotels (round 7), and Chong Hing Bank and China CITIC Bank International (tested earlier as borrowers). From now on, the check ignores capital letters, spaces and punctuation.

| Standard (C5) | Result | Met? |
|---|---|---|
| 1. Crucial figures | CK Asset had only one usable valuation method, but the figures found already gave Sell | Yes |
| 2. At least 25 full tests | 29. Not full: CK Asset | Yes |
| 3. No wrong decision caused by a rule | **The Las Vegas Sands bond is wrong because of rules** (both checks). CK Asset is wrong in one check and doubtful in the other. Studio City and WuXi Biologics are doubted by both | **No** |
| 4. The same decision in at least 27 | 28. The CSI 300 ETF and Regal REIT differ | Yes |
| **Cases that pass, target 27** | **24** | **No** |

| # | Case | First check | Second check | Evidence supports it? | Passes? |
|---|---|---|---|---|---|
| 1 | Hongkong Land | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 2 | HK Electric Investments | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 3 | Studio City International | Lend with conditions | Lend with conditions | doubtful / doubtful | **No** |
| 4 | Ming Shing Group | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 5 | Wellchange Holdings | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 6 | Raytech Holding | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 7 | China Construction Bank (Asia) | Lend | Lend | yes / yes | Yes |
| 8 | HomeStreet, Inc. (US) | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 9 | QBE Insurance Group (Australia) | Lend with conditions | Lend with conditions | doubtful / yes | Yes |
| 10 | CK Asset (1113) | Sell | Sell | doubtful / no | **No** |
| 11 | Sino Biopharmaceutical (1177) | Buy | Buy | yes / yes | Yes |
| 12 | China Hongqiao (1378) | Buy | Buy | yes / yes | Yes |
| 13 | WuXi Biologics (2269) | Sell | Sell | doubtful / doubtful | **No** |
| 14 | ZTO Express (2057) | Hold | Hold | yes / yes | Yes |
| 15 | Shenzhou International (2313) | Hold | Hold | yes / yes | Yes |
| 16 | DBS Group (Singapore) | Hold | Hold | yes / yes | Yes |
| 17 | Aflac Incorporated (US) | Hold | Hold | yes / yes | Yes |
| 18 | Admiral Group (UK) | Hold | Hold | yes / yes | Yes |
| 19 | Rubrik, US$32 offer price | Don't invest | Don't invest | yes / doubtful | Yes |
| 20 | Klarna, US$40 offer price | Don't invest | Don't invest | yes / yes | Yes |
| 21 | Zeekr, US$21 offer price | Don't invest | Don't invest | yes / yes | Yes |
| 22 | Las Vegas Sands 5.900% bond due 2027 | Sell | Sell | no / no | **No** |
| 23 | AMC Entertainment 10.500% bond due 2025 | Sell | Sell | yes / yes | Yes |
| 24 | ChinaAMC CSI 300 Index ETF (3188) | Buy | Hold | doubtful / yes | **No** |
| 25 | BlackRock World Mining Fund | Hold | Hold | yes / yes | Yes |
| 26 | FSSA China Growth Fund | Hold | Hold | yes / yes | Yes |
| 27 | China CITIC Bank International, 3 months | Deposit with conditions | Deposit with conditions | yes / yes | Yes |
| 28 | Chong Hing Bank Paper Gold Scheme | Buy | Buy | yes / yes | Yes |
| 29 | Ares Strategic Income Fund | Don't invest | Don't invest | yes / yes | Yes |
| 30 | Regal REIT (1881) | Invest with conditions | Don't invest | doubtful / yes | **No** |

## What went wrong, by cause

| Cause | Case in this round | Seen before |
|---|---|---|
| **The DCF takes off all spending on new plants, for ever, but gives no extra growth for it** | WuXi Biologics | Hang Lung (building costs) |
| **The DCF leaves out large joint ventures but takes off the debt behind them** | CK Asset | Not seen before in shares |
| **A covenant waiver stays High for 12 months after it ended**, and a subsidiary's waiver isn't covered | Las Vegas Sands | Not seen before |
| **Nothing tests if a REIT can renew its debt** | Regal REIT | Hui Xian is a different gap (falling payouts) |
| **F4 doesn't say how many similar funds are needed, or which count** | CSI 300 ETF | "Similar" was unclear in round 7 |
| **T3 ignores planned building, so a loss-making borrower with much cash can pass** | Studio City | Not seen before |

**Not fully blind.** Several searches in both checks showed news from after the test dates. The checkers say they didn't use it. In the second check, the four checkers wrote to one shared folder and saw each other's file names, but not the first check, which was locked elsewhere.

**One document was cut off.** The annual report behind case 25 (BlackRock World Mining) was only partly downloaded: the text stops after page 1,370 of 2,390. Both checks had read the audit opinion on page 1,368, so the result stands. The download script now rejects half files.

**Locks.** First check SHA-256 `49945b13...`, pushed before the second started. Second check SHA-256 `09392d6bbc43d78f2e3713045970e955e24715752e7070b3a72cc50d01c6a0c7`.

No rule was changed during the round.

# Round 10 (31 December 2026, rule version 12)

The [plan](test_records/round_10/plan.md) was pushed to GitHub before any ratio was worked out. Full records: [first check](test_records/round_10/first_check.md), [second check](test_records/round_10/second_check.md). Before the round started, Hans approved changes 124 to 140 and the three changes to the pass standard in C5.

**Round 10 did not pass. 25 of 30 cases pass, against a target of 27.** The count of passed rounds stays at zero. The counting rule was the same as in rounds 8 and 9.

| Standard (C5) | Result | Met? |
|---|---|---|
| 1. Crucial figures | The JPMorgan fund had no five-year index figure and ended in Hold. Carvana had no B1, but the figures found already gave Sell | Yes |
| 2. At least 25 full tests | 29. Not full: JPMorgan Pacific Technology Fund | Yes |
| 3. No wrong decision caused by a rule | No case was called wrong. **Four are doubted by both checks because of rules or gaps in them,** and under our counting rule that means the evidence doesn't support them: Junee, Top Wealth, the Boeing bond and the JPMorgan fund | **No** |
| 4. The same decision in at least 27 | 29. Only the ChinaAMC Digital Gold ETF differs | Yes |
| **Cases that pass, target 27** | **25** | **No** |

| # | Case | First check | Second check | Evidence supports it? | Passes? |
|---|---|---|---|---|---|
| 1 | CTF Services | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 2 | Hang Lung Group | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 3 | Mandarin Oriental | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 4 | Junee | Lend with conditions | Lend with conditions | doubtful / doubtful | **No** |
| 5 | Neo-Concept | No lend | No lend | yes / yes | Yes |
| 6 | Top Wealth Group | Lend with conditions | Lend with conditions | doubtful / doubtful | **No** |
| 7 | Chiyu Banking Corporation | Lend with conditions | Lend with conditions | yes / yes | Yes |
| 8 | Republic First Bancorp | No lend | No lend | yes / yes | Yes |
| 9 | Chubb Limited | Lend | Lend | yes / yes | Yes |
| 10 | Sunny Optical (2382) | Hold | Hold | yes / yes | Yes |
| 11 | Haidilao (6862) | Hold | Hold | yes / yes | Yes |
| 12 | New Oriental (9901) | Buy | Buy | yes / doubtful | Yes |
| 13 | Trip.com (9961) | Hold | Hold | yes / yes | Yes |
| 14 | NetEase (9999) | Hold | Hold | yes / yes | Yes |
| 15 | JD.com (9618) | Buy | Buy | yes / doubtful | Yes |
| 16 | KB Financial Group | Hold | Hold | yes / yes | Yes |
| 17 | Primerica | Hold | Hold | yes / yes | Yes |
| 18 | Travelers | Hold | Hold | yes / yes | Yes |
| 19 | Hinge Health (offer price US$32.00, May 2025) | Invest with conditions | Invest with conditions | yes / yes | Yes |
| 20 | CoreWeave (offer price US$40.00, March 2025) | Don't invest | Don't invest | yes / yes | Yes |
| 21 | StubHub (offer price US$23.50, September 2025) | Don't invest | Don't invest | yes / yes | Yes |
| 22 | Boeing bond due 2034 | Sell | Sell | doubtful / doubtful | **No** |
| 23 | Carvana bond due 2030 | Sell | Sell | yes / yes | Yes |
| 24 | iShares Core Hang Seng Index ETF (3115) | Buy | Buy | yes / yes | Yes |
| 25 | JPMorgan Pacific Technology Fund, (acc) USD | Hold | Hold | doubtful / doubtful | **No** |
| 26 | Franklin Technology Fund, A (acc) USD | Hold | Hold | yes / yes | Yes |
| 27 | China Construction Bank (Asia), time deposit | Deposit with conditions | Deposit with conditions | yes / yes | Yes |
| 28 | ChinaAMC Digital Gold ETF (3418) | Hold | Buy | yes / doubtful | **No** |
| 29 | Apollo Debt Solutions BDC | Don't invest | Don't invest | yes / doubtful | Yes |
| 30 | Spring REIT (1426) | Invest with conditions | Invest with conditions | yes / doubtful | Yes |

## What went wrong, by cause

| Cause | Case in this round | Seen before |
|---|---|---|
| **One open investigation plus weak payer ratios gives Sell for a bond,** whatever the spread, rating and cash say (A2.2, A2.6) | Boeing. Both checks would say Hold | Similar: Las Vegas Sands in round 9 also became Sell because of one event |
| **F6 has no answer for an index that is younger than five years** (A8.2) | JPMorgan Pacific Technology. One missing month blocks a Buy | F6 was unclear in round 7 (Schroder) |
| **A fee from one related company counts as normal EBITDA** (A3.2, A3.10). Without it, Junee's core test fails | Junee | No |
| **Profit held in stock and unpaid bills passes L16, L17 and T3.** L18 is only a Warning after one bad year | Top Wealth | Yes. Masonglory led to L18 (change 65), but L18 wasn't enough here |
| **The rules don't say if the fund checks (A8) apply to a gold ETF** (A2.6, A9). With them, the small size is High and the answer is Hold. Without them it is Buy | ChinaAMC Digital Gold ETF | Open for every gold ETF. Earlier ones all ended in Buy |

**Rule questions that changed no decision here:**
- **N1 for US insurers:** Chubb and Travelers publish no group ratio. Chubb is Lend only if N1 may be worked out from two published totals. Otherwise it is No lend for now.
- **Growth in the DCF (A4.7):** New Oriental is a Buy with last year's growth of 18.7%, but a Hold with the company's own guidance of 10% to 13%. The rules don't say if "last year" means the last full year or the last 12 months.
- **Long-term deposits as net cash (A4.7):** JD.com is a Buy with them and a Hold without them.
- **E6 and new shares in an offer:** the two checks read this in different ways for Hinge Health.
- **The 30% borrowing line (A10.2, A3):** Apollo is the third US private credit fund that is High, after Blue Owl and Ares. Nearly all funds of this type would be.
- **Peer price-to-book:** it can hardly ever support a Buy for Primerica or a Korean bank.

**Differences between the checks**
- **Gold (G3):** 1.62x in the first check and 1.45x in the second. We worked it out again: 1.44x on 30 December and 1.45x on 31 December. **The first figure is wrong.** It is close to the 1.64x you get without adjusting old prices for inflation. It adds a Warning, but doesn't change the decision.
- **New Oriental:** the first check took one old sales figure (US$860.6m) from memory. It isn't in the kit. The second check worked out the same growth rate.

**Not fully blind.** Several searches in both checks showed news from after the test dates. The checkers say they didn't use it. One second checker also saw one entry of another group in the same check, not in the first check. Some searches ran without the list of blocked sites, so a few summaries quoted them. None of those sites was opened.

**One document was too new.** Carvana's report for the first quarter of 2022 came out a few days after the test date, and both checks used its figures. The second check says the 2021 report alone gives the same decision.

**No auditor's report** was in the kit for cases 24, 27 and 28.

**Locks.** First check SHA-256 `2d9d0eae03b002fe650a189194ab0930d73867fdbb472336dec89807d64d0417`, pushed at 16:55 before the second started. Second check SHA-256 `0352a20aae463dd07476528f6a7f3c7badf55c15ac0ac0cb736d0f9b960e5289`, locked at 17:05.

No rule was changed during the round.
