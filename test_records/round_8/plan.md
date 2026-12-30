# Round 8

## Fixed before looking at ratios (31 December 2026, 03:33 Hong Kong time, rule version 10)

**Rules frozen.** SHA-256 of the rules file: `7caa1e90259df3a19b90045d1fabf4a86ff92309e853ea7de311a20c52055733`. This plan is pushed to GitHub before any ratio is worked out.

**How the cases were chosen.** None was a test case before.
- **The six ordinary shares** weren't picked by hand. They are the lowest stock codes in the Hang Seng Index (list from memory, not checked) that were never a test case or a peer, and whose own website lets us open the reports. Skipped because the documents were blocked: Tingyi, Zhongsheng, Kuaishou, Hengan.
- **SMEs:** the next most recent first-time US listings of Hong Kong companies.
- **Weak names added on purpose:** Chinese Estates, Silvergate, Direct Line, Deliveroo, eHi.
- **Changes tested on new names:** 124 (Yuexiu Transport, Chinese Estates, DFI), 125 (Swiss Life, Phoenix), 126 (all companies paid in advance), 128 (two active funds).
- Only one deposit and one gold product are included, because those are easy cases.

| # | Goal | Entity | Test date | Invented request |
|---|---|---|---|---|
| 1 | **Corporate borrower** | Yuexiu Transport Infrastructure (1052) | 30 April 2025 | HK$500m, 5 years, 5%, general use |
| 2 | **Corporate borrower** | Chinese Estates Holdings (0127) | 30 April 2025 | Same |
| 3 | **Corporate borrower** | DFI Retail Group (Hong Kong retailer, listed in Singapore and London) | 30 April 2025 | HK$1,000m, 5 years, 5%, general use |
| 4 | **SME borrower** | K-Tech Solutions | Final US prospectus, 2025. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| 5 | **SME borrower** | MasterBeef Group | Same | Same |
| 6 | **SME borrower** | Skyline Builders Group | Same | Same |
| 7 | **Bank borrower** | OCBC Hong Kong | 30 April 2025 | n/a |
| 8 | **Bank borrower** | Silvergate Bank's parent, Silvergate Capital (US) | 31 January 2023 | n/a |
| 9 | **Insurer borrower** | Direct Line (UK) | 31 March 2023 | n/a |
| 10 | **Shares** | Hang Lung Properties (0101) | 30 April 2025 | n/a |
| 11 | **Shares** | Alibaba Health (0241) | 30 April 2025 | n/a |
| 12 | **Shares** | BYD Electronic (0285) | 30 April 2025 | n/a |
| 13 | **Shares** | WH Group (0288) | 30 April 2025 | n/a |
| 14 | **Shares** | SMIC (0981) | 30 April 2025 | n/a |
| 15 | **Shares** | China Shenhua (1088) | 30 April 2025 | n/a |
| 16 | **Shares, bank** | China Minsheng Bank (1988) | 30 April 2025 | n/a |
| 17 | **Shares, life insurer** | Swiss Life (Switzerland) | 30 April 2025 | n/a |
| 18 | **Shares, life insurer** | Phoenix Group (UK) | 30 April 2025 | n/a |
| 19 | **Start-up** | Reddit, US$34 offer price | March 2024 | n/a |
| 20 | **Start-up** | Deliveroo, 390p offer price | March 2021 | n/a |
| 21 | **Start-up** | Ibotta, US$88 offer price | April 2024 | n/a |
| 22 | **Bond** | Baidu 2.375% US dollar bond due 2031 | Issue, August 2021 | Professional investor, held to maturity |
| 23 | **Bond** | eHi Car Services 12% US dollar bond due 2027 | Issue, March 2024 | Same |
| 24 | **ETF** | iShares Core MSCI China ETF (2801) | December 2026 | n/a |
| 25 | **Active fund** | Schroder ISF Hong Kong Equity | Latest factsheet | n/a |
| 26 | **Active fund** | Allianz Income and Growth | Latest factsheet | n/a |
| 27 | **Cash** | DBS Bank (Hong Kong), 3 months | December 2026 | HK$1,000,000, full protection not needed |
| 28 | **Gold** | Value Gold ETF (3081) | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target |
| 29 | **Private fund, never closes** | Blackstone Real Estate Income Trust (BREIT) | Latest report | Professional investor |
| 30 | **REIT** | Hui Xian REIT (87001) | 30 December 2026 | Same |

**Peers, fixed now**

| Company | Peers |
|---|---|
| **Hang Lung Properties** | Hysan, Wharf REIC, Swire Properties, Sun Hung Kai Properties, Sino Land, CapitaLand Investment |
| **Alibaba Health** | JD Health, Ping An Healthcare, Yifeng Pharmacy, DaShenLin, Laobaixing Pharmacy, Sinopharm |
| **BYD Electronic** | Luxshare, GoerTek, Foxconn Industrial Internet, Lens Technology, Jabil, Flex |
| **WH Group** | Tyson, Hormel, Pilgrim's Pride, JBS, Maple Leaf Foods, NH Foods |
| **SMIC** | Hua Hong Semiconductor, UMC, GlobalFoundries, TSMC, Vanguard International, Tower Semiconductor |
| **China Shenhua** | China Coal Energy, Yankuang Energy, Shaanxi Coal, Peabody, Whitehaven Coal, New Hope |
| **China Minsheng Bank** | China CITIC Bank, China Everbright Bank, China Merchants Bank, Bank of Communications, Postal Savings Bank, China Zheshang Bank, all Hong Kong shares |
| **Swiss Life** | Zurich, Allianz, AXA, Generali, NN Group, Helvetia, Baloise |
| **Phoenix Group** | Legal & General, Aviva, M&G, Prudential plc, Aegon, NN Group |
| **Reddit** | Meta, Alphabet, Pinterest, Snap, Match Group, Bumble |
| **Deliveroo** | DoorDash, Uber, Just Eat Takeaway, Delivery Hero, Grubhub, Ocado |
| **Ibotta** | Criteo, Cardlytics, The Trade Desk, Digital Turbine, DoubleVerify, Integral Ad Science |

**Replacements made before the freeze, because documents or prices were blocked:** Giordano (then Texwinca, Pacific Textiles, Nameson and Chow Sang Sang) became DFI. Tingyi and Zhongsheng became SMIC and China Shenhua. The Xiaomi bond became the Baidu bond. PAObank became DBS. Yuexiu REIT became Hui Xian REIT. Alibaba Health's date moved from June to April 2025, because its newest results are only on a blocked site. eHi's date was corrected to March 2024.

**Rules for this round**
- It is judged by C5. A case passes if both checks agree, the evidence on the test date supports the decision, and the rule on crucial figures is met. **The target is 27 of 30.** The four points of C5 are reported beside it.
- Two separate AI checks. Neither sees the other's answers. They are the same kind of AI, so they aren't independent in the way people would be.
- The first check is locked with a fingerprint before the two are compared.
- If the checks differ, the documents decide which one is right, but the case still counts as "not the same".
- No rule changes until the round ends. No company is replaced after this point.
- HKEX sites and mirror copies aren't opened.

**Limits known in advance:** the later history of Silvergate, Direct Line, Deliveroo, Reddit, Ibotta, Hang Lung and some others is partly known. While looking for documents, search summaries showed a few headline figures, for example for DFI, SMIC and China Shenhua. Case selection favours companies with open documents.

**Added 31 December 2026, 03:47 Hong Kong time, after the first check was locked and before any result of the second check was seen.**
- Fingerprint of the first check (SHA-256): `873c0c88f2049292498f3c7e7a52cc258c47651caac363727d0cc7da6b33c330`.
- How "supported by the evidence" is counted: each check says yes, doubtful or no for every case. A case is **not** supported if one check says no, or if both say doubtful. One doubtful is listed, but still passes.
