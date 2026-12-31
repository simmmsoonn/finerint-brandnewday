# Round 10

## Fixed before looking at ratios (31 December 2026, 09:13 Hong Kong time, rule version 12)

**Rules frozen.** SHA-256 of the rules file: `b1a50572a014604f4707e48d5cf07abddfa8bc813745e4382e53511e17a38378`. This plan is pushed to GitHub before any ratio is worked out.

**How the cases were chosen.** Every name was searched in the whole test log, the rules file and all test records, ignoring capital letters, spaces and punctuation. This was added because round 9 repeated a company by mistake.
- **No case is a repeat of an earlier one.** Related: China Construction Bank (Asia) was a borrower in round 9 and is now a deposit. Hang Lung Group is the parent of Hang Lung Properties (round 8).
- **The search caught two repeats before the freeze:** a 3-month deposit at Shanghai Commercial Bank and the Hang Seng Gold ETF, both from round 7. They were replaced.
- **The six ordinary shares** are the next Hang Seng Index members (list from memory) that were never a test case or a peer, weren't shown in the screens for version 12, and whose own website or US filings open. Blocked: Orient Overseas, China Resources Power. JD.com took the free place.
- **SMEs:** first-time US listings of Hong Kong companies in April 2024.
- **Weak names added on purpose:** Mandarin Oriental in 2021, Republic First, CoreWeave, StubHub, Carvana.
- **Changes tested on new names:** 137 (all shares), 138 (Hang Seng Index ETF, two active funds, gold), 139 (Mandarin Oriental, if a waiver turns up), 140 (Spring REIT).

| # | Goal | Entity | Test date | Invented request |
|---|---|---|---|---|
| 1 | **Corporate borrower** | CTF Services (0659), formerly NWS Holdings | 30 April 2025 | HK$1,000m, 5 years, 5%, general use |
| 2 | **Corporate borrower** | Hang Lung Group (0010) | 30 April 2025 | Same |
| 3 | **Corporate borrower** | Mandarin Oriental International (hotels, listed in Singapore) | 30 April 2021 | HK$500m, 5 years, 8%, general use |
| 4 | **SME borrower** | Junee Limited | Final US prospectus, April 2024. Treated as still unlisted | HK$3m, 5 years, 6%, monthly, general use |
| 5 | **SME borrower** | Neo-Concept International | Same | Same |
| 6 | **SME borrower** | Top Wealth Group | Same | Same |
| 7 | **Bank borrower** | Chiyu Banking Corporation | 30 May 2025 | n/a |
| 8 | **Bank borrower** | Republic First Bancorp (US) | 30 December 2022 | n/a |
| 9 | **Insurer borrower** | Chubb Limited | 31 March 2025 | n/a |
| 10 | **Shares** | Sunny Optical (2382) | 30 May 2025 | n/a |
| 11 | **Shares** | Haidilao (6862) | 30 April 2025 | n/a |
| 12 | **Shares** | New Oriental (9901) | 30 April 2025 | n/a |
| 13 | **Shares** | Trip.com (9961) | 30 April 2025 | n/a |
| 14 | **Shares** | NetEase (9999) | 30 April 2025 | n/a |
| 15 | **Shares** | JD.com (9618) | 30 April 2025 | n/a |
| 16 | **Shares, bank** | KB Financial Group (South Korea) | 30 April 2025 | n/a |
| 17 | **Shares, life insurer** | Primerica (US) | 30 April 2025 | n/a |
| 18 | **Shares, general insurer** | Travelers (US) | 30 April 2025 | n/a |
| 19 | **Start-up** | Hinge Health, at the offer price | May 2025 | n/a |
| 20 | **Start-up** | CoreWeave, at the offer price | March 2025 | n/a |
| 21 | **Start-up** | StubHub, at the offer price | September 2025 | n/a |
| 22 | **Bond** | Boeing US dollar senior bond due 2034 | Issue, 1 May 2024 | Professional investor, held to maturity |
| 23 | **Bond** | Carvana 10.250% US dollar bond due 2030 | Issue, May 2022 | Same |
| 24 | **ETF** | iShares Core Hang Seng Index ETF (3115) | December 2026 | n/a |
| 25 | **Active fund** | JPMorgan Pacific Technology Fund | Latest factsheet | n/a |
| 26 | **Active fund** | Franklin Technology Fund | Latest factsheet | n/a |
| 27 | **Cash** | China Construction Bank (Asia), 3 months | December 2026 | HK$1,000,000, full protection not needed |
| 28 | **Gold** | ChinaAMC Digital Gold ETF (3418) | December 2026 | HK$100,000 of a HK$2,000,000 portfolio, 5% target, no gold held yet |
| 29 | **Private fund, never closes** | Apollo Debt Solutions BDC | Latest report | Professional investor |
| 30 | **REIT** | Spring REIT (1426) | 30 December 2026 | Same |

**Peers, fixed now**

| Company | Peers |
|---|---|
| **Sunny Optical** | Largan Precision, AAC Technologies, Genius Electronic Optical, LG Innotek, Q Technology, OFILM |
| **Haidilao** | Yum China, Jiumaojiu, Xiaocaiyuan, Cafe de Coral, Darden Restaurants, Texas Roadhouse |
| **New Oriental** | TAL Education, Gaotu Techedu, China Education Group, Adtalem Global Education, Strategic Education, Grand Canyon Education |
| **Trip.com** | Booking Holdings, Expedia, Airbnb, Tongcheng Travel, MakeMyTrip, TripAdvisor |
| **NetEase** | Tencent, Electronic Arts, Take-Two, Nexon, Krafton, Kingsoft |
| **JD.com** | Alibaba, PDD, Vipshop, Amazon, eBay, Walmart |
| **KB Financial** | Shinhan Financial, Hana Financial, Woori Financial, Industrial Bank of Korea, BNK Financial, Mitsubishi UFJ |
| **Primerica** | Globe Life, Unum, Principal Financial, MetLife, Prudential Financial, Corebridge |
| **Travelers** | Chubb, Allstate, Progressive, Hartford, Cincinnati Financial, W. R. Berkley |
| **Hinge Health** | Teladoc, Doximity, Omada Health, Hims & Hers, Progyny, GoodRx |
| **CoreWeave** | Oracle, Nebius, DigitalOcean, Microsoft, Equinix, Digital Realty |
| **StubHub** | Live Nation, Vivid Seats, CTS Eventim, Eventbrite, Booking Holdings, eBay |

**Rules for this round:** the same as in rounds 8 and 9.
- A case passes if both checks give the same decision, the evidence on the test date supports it, and the rule on crucial figures is met (C5). **The target is 27 of 30.** The four points of C5 are reported beside it.
- A case isn't supported if one check says "no", or if both say "doubtful".
- Two separate AI checks of the same kind of AI. Neither sees the other's answers. The first is locked with a fingerprint before the second starts.
- No rule changes until the round ends, and no company is replaced after this point. HKEX sites and mirror copies aren't opened.

**Limits known in advance:** the later history of Republic First, Carvana, CoreWeave, StubHub, Boeing and some shares is partly known. Search summaries showed a few headline figures while documents were collected, among them the yearly charges of the gold ETFs. Sunny Optical's report is dated 30 April 2025, so its test date is one month later. This is the third round in a row after a failed one, so a pass is weaker proof than a pass at the first try.

## First check locked

31 December 2026, 16:55 Hong Kong time, before the second check started. SHA-256 of all 30 first answers: `2d9d0eae03b002fe650a189194ab0930d73867fdbb472336dec89807d64d0417`.
