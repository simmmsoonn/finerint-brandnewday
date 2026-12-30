# Screens run before version 10

31 December 2026. Yahoo Finance figures, worked out by a script. **These are rough screens, not full tests.** Nobody checked each figure against a report, and Yahoo sometimes misses items such as developers' pre-sale deposits.

## Change 124: groups that earn through associates and joint ventures

**64 groups, 253 company-years:** CK Infrastructure, CK Hutchison, Swire Pacific, Power Assets, NWS/CTFS, Shenzhen Intl, Beijing Enterprises, Shanghai Industrial, CM Port, COSCO Ports, Guangdong Inv, First Pacific, Fosun, New World, Wharf, Wharf REIC, Hang Lung Grp, Kerry Prop, Sino Land, Henderson, Hysan, Shangri-La Asia, Road King, Sino-Ocean, Hopson, CIFI, Country Garden, Shimao, Lai Sun Dev, Emperor Intl, SEA Holdings, Shun Tak, HKR Intl, K Wah, CITIC, CR Beer, Kunlun Energy, China Gas, HK China Gas, ENN, CR Gas, Jiangsu Expressway, Shenzhen Expwy, Bay Area Dev, Zhejiang Expwy, Jardine Matheson, Jardine C&C, Keppel, Sembcorp, Itochu, Mitsui, Exor, SoftBank, Icahn, Brilliance China, GAC, BAIC, Minth, Tianjin Dev, CR Cement, China Power, CR Power, Longyuan, Huaneng.

**Method.** EBITDA is operating profit plus depreciation. L16 and L17 are worked out without bank lines, first without and then with all dividends received from other companies in the latest year. The screen doesn't leave out special dividends, doesn't use the three-year average, and doesn't compare the dividends with money paid into the same companies. The rule does all three, so it is stricter than this screen. Investor AB, Everbright Limited and Dongfeng gave no usable data.

The core test failed in 57 company-years:

| Group | Year end | L16 | L17 | L16 with dividends | L17 with dividends | Core test |
|---|---|---|---|---|---|---|
| CK Infrastructure | 2025-12-31 | 0.07x | 0.73x | 7.30x | 1.37x | **Changes** |
| CK Infrastructure | 2024-12-31 | 0.74x | 0.71x | 6.47x | 1.19x | **Changes** |
| Shenzhen Intl | 2025-12-31 | 0.53x | 0.35x | 1.09x | 0.37x | **Changes** |
| Shenzhen Intl | 2024-12-31 | 0.53x | 0.39x | 0.93x | 0.42x | Still fails |
| Shenzhen Intl | 2022-12-31 | 0.72x | 0.41x | 1.34x | 0.44x | **Changes** |
| Beijing Enterprises | 2024-12-31 | 0.79x | 0.78x | 2.58x | 0.88x | **Changes** |
| Beijing Enterprises | 2023-12-31 | 0.44x | 0.68x | 2.02x | 0.78x | **Changes** |
| Beijing Enterprises | 2022-12-31 | 0.98x | 0.90x | 2.80x | 1.00x | **Changes** |
| Fosun | 2025-12-31 | 0.03x | 0.81x | 0.67x | 0.87x | Still fails |
| New World | 2026-06-30 | 0.34x | 0.50x | 0.34x | 0.50x | Still fails |
| New World | 2024-06-30 | 0.49x | 0.52x | 0.59x | 0.52x | Still fails |
| Kerry Prop | 2024-12-31 | 0.70x | 0.64x | 0.88x | 0.66x | Still fails |
| Henderson | 2024-12-31 | 0.60x | 0.64x | 1.24x | 0.77x | **Changes** |
| Henderson | 2023-12-31 | 0.82x | 0.54x | 1.52x | 0.64x | **Changes** |
| Shangri-La Asia | 2022-12-31 | 0.03x | 0.65x | 0.64x | 0.74x | Still fails |
| Road King | 2025-12-31 | -7.01x | 0.14x | -6.51x | 0.15x | Still fails |
| Road King | 2024-12-31 | -2.40x | 0.59x | -2.22x | 0.61x | Still fails |
| Road King | 2023-12-31 | -1.49x | 0.38x | -1.19x | 0.39x | Still fails |
| Road King | 2022-12-31 | 0.03x | 0.66x | 0.40x | 0.71x | Still fails |
| Sino-Ocean | 2025-12-31 | -5.76x | 0.03x | -5.55x | 0.03x | Still fails |
| Sino-Ocean | 2024-12-31 | -1.83x | 0.03x | -1.77x | 0.03x | Still fails |
| Sino-Ocean | 2023-12-31 | -0.56x | 0.03x | -0.54x | 0.03x | Still fails |
| Sino-Ocean | 2022-12-31 | -0.37x | 0.12x | -0.33x | 0.13x | Still fails |
| Hopson | 2022-12-31 | 0.97x | 0.58x | 0.97x | 0.58x | Still fails |
| CIFI | 2025-12-31 | -0.45x | 0.29x | -0.43x | 0.29x | Still fails |
| CIFI | 2024-12-31 | 0.81x | 0.15x | 0.81x | 0.15x | Still fails |
| CIFI | 2022-12-31 | -0.56x | 0.25x | -0.55x | 0.25x | Still fails |
| Country Garden | 2025-12-31 | -9.52x | 0.07x | -9.52x | 0.07x | Still fails |
| Country Garden | 2024-12-31 | -2.94x | 0.06x | -2.82x | 0.06x | Still fails |
| Country Garden | 2023-12-31 | -11.90x | 0.06x | -11.56x | 0.06x | Still fails |
| Shimao | 2025-12-31 | -3.49x | 0.03x | -3.48x | 0.03x | Still fails |
| Shimao | 2024-12-31 | -1.22x | 0.03x | -1.21x | 0.03x | Still fails |
| Shimao | 2023-12-31 | -0.50x | 0.07x | -0.48x | 0.07x | Still fails |
| Shimao | 2022-12-31 | -1.08x | 0.11x | -1.07x | 0.11x | Still fails |
| Lai Sun Dev | 2026-07-31 | 0.35x | 0.38x | 0.38x | 0.38x | Still fails |
| Lai Sun Dev | 2025-07-31 | -0.38x | 0.19x | 0.17x | 0.20x | Still fails |
| Lai Sun Dev | 2024-07-31 | -0.07x | 0.62x | -0.02x | 0.63x | Still fails |
| Lai Sun Dev | 2023-07-31 | -0.93x | 0.41x | -0.91x | 0.42x | Still fails |
| Emperor Intl | 2026-03-31 | 0.42x | 0.56x | 0.42x | 0.56x | Still fails |
| Emperor Intl | 2025-03-31 | 0.26x | 0.04x | 0.26x | 0.04x | Still fails |
| Emperor Intl | 2024-03-31 | 0.51x | 0.20x | 0.51x | 0.20x | Still fails |
| Emperor Intl | 2023-03-31 | 0.42x | 0.26x | 0.42x | 0.26x | Still fails |
| SEA Holdings | 2023-12-31 | 0.48x | 0.97x | 0.49x | 0.97x | Still fails |
| HKR Intl | 2026-03-31 | -0.33x | 0.45x | -0.33x | 0.45x | Still fails |
| HKR Intl | 2025-03-31 | 0.12x | 0.47x | 0.12x | 0.47x | Still fails |
| HKR Intl | 2024-03-31 | 0.57x | 0.36x | 0.57x | 0.36x | Still fails |
| Keppel | 2022-12-31 | 0.62x | 0.24x | 1.78x | 0.31x | **Changes** |
| Exor | 2024-12-31 | -0.71x | 0.11x | 8.22x | 0.84x | **Changes** |
| SoftBank | 2026-03-31 | -0.94x | 0.77x | -0.94x | 0.77x | Still fails |
| SoftBank | 2025-03-31 | 0.91x | 0.92x | 0.91x | 0.92x | Still fails |
| SoftBank | 2024-03-31 | -0.04x | 0.78x | -0.04x | 0.78x | Still fails |
| Brilliance China | 2025-12-31 | -153.83x | 0.46x | 625.66x | 0.90x | **Changes** |
| Brilliance China | 2024-12-31 | -432.08x | 0.36x | 1645.55x | 0.60x | **Changes** |
| GAC | 2025-12-31 | -12.49x | 0.94x | -12.49x | 0.94x | Still fails |
| CR Cement | 2024-12-31 | 0.84x | 0.48x | 0.95x | 0.49x | Still fails |
| CR Cement | 2023-12-31 | 0.79x | 0.66x | 1.03x | 0.68x | **Changes** |
| Huaneng | 2022-12-31 | 0.02x | 0.20x | 0.02x | 0.20x | Still fails |

**Reading it.** The change reaches eight groups. We know of no default at any of them (from memory, not searched). The troubled developers all still fail.

**CK Infrastructure, checked in its 2024 report:** dividends received HK$5,448m in 2024 and HK$4,800m in 2023. New money paid into joint ventures and associates was HK$1,837m and HK$633m. So the money coming back is its own earnings, not its own capital.

## Change 125: life insurers

Fair price-to-book on reported ROE at 30 April 2025, average of the last two or three years that Yahoo shows.

| Insurer | Expected yearly return | | Insurer | Expected yearly return |
|---|---|---|---|---|
| **AIA** | -1.5% | | Sun Life | 23.7% |
| Prudential plc | 3.6% | | Genworth | Formula can't be used, ROE 3% or less |
| Manulife | 11.2% | | Lincoln | 42.5% |
| China Life | 77.7% | | Brighthouse | Formula can't be used |
| Ping An | 31.7% | | **MetLife** | -6.9% |
| China Pacific | 60.8% | | Prudential Financial | 0.6% |
| New China Life | 60.1% | | **Legal & General** | -49.5% |
| China Taiping | 16.8% | | Aegon | Formula can't be used |
| Dai-ichi | 24.6% | | **Great Eastern** | -1.6% |
| Samsung Life | 5.3% | | | |

**The second look, for the four below 0%**

| Insurer | Operating profit after tax | Rough operating return | Result |
|---|---|---|---|
| **AIA** | US$6,605m in 2024 | About 16% in 2024 | Hold. Round 7 found about 6% a year this way |
| **MetLife** | US$5,796m in 2024, US$5,525m in 2023 | About 20% | Hold |
| **Legal & General** | Core operating EPS 20.23p in 2024, 19.04p in 2023 | About 30% | Hold |
| **Great Eastern** | Not found | n/a | Sell stands |

**Weak point:** no troubled life insurer in this list had a result below 0%, so the change isn't proven on one.

**Sources:** [MetLife](https://investor.metlife.com/news/news-details/2025/MetLife-Announces-Full-Year-and-Fourth-Quarter-2024-Results/default.aspx), [Legal & General](https://group.legalandgeneral.com/en/newsroom/press-releases/2024-full-year-results-core-operating-profit-up-6-executing-our-growth-strategy-with-a-sharper-focus-and-enhanced-returns-with-a-500m-buyback), [AIA](https://www.aia.com.sg/en/about-aia/media-centre/press-releases/2025/aia-delivers-excellent-financial-results-for-2024). Read as search extracts.

## Change 126: L9 without customers' advances

63 companies: developers, airlines, education, software, retailers, carmakers, casinos, contractors and others. The level changes in at least one year for eight:

| Company | Year | Plain L9 | Without advances |
|---|---|---|---|
| **Vanke** | 2022, 2023 | 77%, 73%: High | 69%, 66%: Warning |
| **Gaotu** | 2025 | 80%: High | 65%: Warning |
| **Gaotu** | 2024 | 67%: Warning | 48%: Healthy |
| **Tianli International** | August 2025 | Just above 70%: High | 70%: Warning |
| **Adobe** | 2025 | 61%: Warning | 48%: Healthy |
| **HubSpot** | 2022 | 61%: Warning | 50%: Healthy |
| **Snowflake** | January 2026 | 79%: High | 67%: Warning |
| **Snowflake** | January 2025 | 67%: Warning | 53%: Healthy |
| **ServiceNow** | 2022 | 62%: Warning | 41%: Healthy |
| **ChowChow Cloud** | 2024 | 71%: High | 54%: Healthy |

**Weak point:** Vanke moves from High to Warning before its trouble became clear.
