# Round 9

## Fixed before looking at ratios (31 December 2026, 08:20 Hong Kong time, rule version 11)

**Rules frozen.** SHA-256 of the rules file: `83e15cae91e7faf8d0c6ec3b025ee446889625cb1389d8daff8689c623031b04`. This plan is pushed to GitHub before any ratio is worked out.

**How the cases were chosen.** None was a test case before.

> **Correction added after the round (31 December 2026):** this is wrong for case 5. WellChange was a test case in round 3. See the test log.

- **The six ordinary shares** follow the same rule as in round 8: the next stock codes in the Hang Seng Index (from memory) that were never a test case or a peer, and whose own website or US filings open. Skipped because the documents were blocked: CSPC, China Resources Land, China Resources Mixc.
- **SMEs:** the next most recent first-time US listings of Hong Kong companies.
- **Weak names added on purpose:** Studio City, HomeStreet, Rubrik, Zeekr, AMC, Regal REIT.
- **Changes tested on new names:** 131 (Rubrik, Klarna, Zeekr, HomeStreet), 132 (any fine that turns up), 133 and 136 (Aflac, Admiral), 134 (all shares).
- Only one deposit and one gold product are included.

| # | Goal | Entity | Test date | Invented request |
|---|---|---|---|---|
| 1 | **Corporate borrower** | Hongkong Land (listed in Singapore) | 30 April 2025 | HK$1,000m, 5 years, 5%, general use |
| 2 | **Corporate borrower** | HK Electric Investments (2638) | 30 April 2025 | Same |
| 3 | **Corporate borrower** | Studio City International (Macau casino resort) | 28 April 2022 | HK$500m, 5 years, 8%, general use |
| 4 | **SME borrower** | Ming Shing Group | Final US prospectus, November 2024. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| 5 | **SME borrower** | Wellchange Holdings | Final US prospectus, October 2024. Same | Same |
| 6 | **SME borrower** | Raytech Holding | Final US prospectus, May 2024. Same | Same |
| 7 | **Bank borrower** | China Construction Bank (Asia) | 30 May 2025 | n/a |
| 8 | **Bank borrower** | HomeStreet (US) | 29 March 2024 | n/a |
| 9 | **Insurer borrower** | QBE Insurance (Australia) | 31 March 2025 | n/a |
| 10 | **Shares** | CK Asset (1113) | 30 April 2025 | n/a |
| 11 | **Shares** | Sino Biopharmaceutical (1177) | 30 April 2025 | n/a |
| 12 | **Shares** | China Hongqiao (1378) | 30 April 2025 | n/a |
| 13 | **Shares** | WuXi Biologics (2269) | 30 April 2025 | n/a |
| 14 | **Shares** | ZTO Express (2057) | 30 April 2025 | n/a |
| 15 | **Shares** | Shenzhou International (2313) | 30 April 2025 | n/a |
| 16 | **Shares, bank** | DBS Group (Singapore) | 30 April 2025 | n/a |
| 17 | **Shares, life and health insurer** | Aflac (US) | 30 April 2025 | n/a |
| 18 | **Shares, general insurer** | Admiral Group (UK) | 30 April 2025 | n/a |
| 19 | **Start-up** | Rubrik, US$32 offer price | April 2024 | n/a |
| 20 | **Start-up** | Klarna, US$40 offer price | September 2025 | n/a |
| 21 | **Start-up** | Zeekr, US$21 offer price | May 2024 | n/a |
| 22 | **Bond** | Las Vegas Sands 5.900% US dollar bond due 2027 | Issue, May 2024 | Professional investor, held to maturity |
| 23 | **Bond** | AMC Entertainment 10.500% US dollar bond due 2025 | Issue, April 2020 | Same |
| 24 | **ETF** | ChinaAMC CSI 300 Index ETF (3188) | December 2026 | n/a |
| 25 | **Active fund** | BlackRock World Mining Fund | Latest factsheet | n/a |
| 26 | **Active fund** | FSSA China Growth Fund | Latest factsheet | n/a |
| 27 | **Cash** | China CITIC Bank International, 3 months | December 2026 | HK$1,000,000, full protection not needed |
| 28 | **Gold** | Chong Hing Bank Paper Gold Scheme | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target, no gold held yet |
| 29 | **Private fund, never closes** | Ares Strategic Income Fund | Latest report | Professional investor |
| 30 | **REIT** | Regal REIT (1881) | 30 December 2026 | Same |

**Peers, fixed now**

| Company | Peers |
|---|---|
| **CK Asset** | Sun Hung Kai Properties, Henderson Land, New World, Sino Land, Wharf REIC, Swire Properties |
| **Sino Biopharmaceutical** | CSPC, Hengrui, Hansoh, Shanghai Fosun Pharmaceutical, Dr Reddy's, Sun Pharmaceutical |
| **China Hongqiao** | Chalco, Alcoa, Norsk Hydro, Hindalco, Rusal, Shandong Nanshan Aluminium |
| **WuXi Biologics** | Samsung Biologics, Lonza, WuXi AppTec, Asymchem, Pharmaron, Divi's Laboratories |
| **ZTO Express** | SF Holding, YTO Express, STO Express, JD Logistics, UPS, FedEx |
| **Shenzhou** | Crystal International, Eclat Textile, Makalot, Yue Yuen, Stella International, Gildan |
| **DBS Group** | OCBC, UOB, HSBC, Standard Chartered, BOC Hong Kong, Hang Seng Bank |
| **Aflac** | MetLife, Prudential Financial, Unum, Globe Life, Lincoln National, Principal Financial |
| **Admiral** | Direct Line, Aviva, Sabre, Progressive, Allstate, Hiscox, Beazley |
| **Rubrik** | Snowflake, Datadog, CrowdStrike, Zscaler, Commvault, Palo Alto Networks, Varonis |
| **Klarna** | Affirm, PayPal, Block, Adyen, Sezzle, Synchrony |
| **Zeekr** | Tesla, BYD, Li Auto, XPeng, NIO, Geely |

**Rules for this round:** the same as in round 8.
- A case passes if both checks give the same decision, the evidence on the test date supports it, and the rule on crucial figures is met (C5). **The target is 27 of 30.** The four points of C5 are reported beside it.
- A case isn't supported if one check says "no", or if both say "doubtful".
- Two separate AI checks of the same kind of AI. Neither sees the other's answers. The first is locked with a fingerprint before the second starts.
- No rule changes until the round ends, and no company is replaced after this point. HKEX sites and mirror copies aren't opened.

**Limits known in advance:** the later history of Studio City, HomeStreet, Rubrik, Klarna, Zeekr, AMC and some shares is partly known. Search summaries showed a few headline figures while documents were collected. DBS and QBE block automated access, so public copies from the Singapore exchange and a US regulator are used. The deposit rate rests on one comparison page.

## First check locked

31 December 2026, 08:35 Hong Kong time, before the second check started. SHA-256 of all 30 first answers: `49945b132645e156b31712c2ed94b7ca796477979b4601cb2cf576becd814dd6`.
