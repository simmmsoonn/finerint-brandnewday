# Goal-Based Due Diligence Agent

**Product requirements document · Version 1.13 · 30 December 2026 · Working title**

> **This version describes the backend as it is built.** Where an earlier version and the code differed, this file now follows the code. What isn't built yet is marked **Not built**. The web app isn't started. The [backend README](backend/README.md) says how to run it.

> **In one paragraph.** A bank analyst or investor names a company and says what decision they face: lend to it, buy its shares, or back it as a start-up. The agent then plans its research around that decision, gathers evidence from several sources, checks the sources against each other, and writes a cited report with a verdict. The report shows contradictions, risks, recent changes and specific next steps. The agents work on their own from the approved plan to the final report. The user only approves the company and the plan. The result is a recommendation, not an approval: whether to lend or invest is still the reader's own decision.

### What changed since version 1.0

|Section|Change|
|---|---|
|**3, 4, 5, 7, 8, 9, 10, 11, 12, 14, 16**|Version 1.13: matched to the backend as built. **The user approves the company and the plan, and nothing after that.** Also the models in use, limits, loan questions left out without a loan request, and what isn't built|
|**5, 7, 8, 9**|31 December 2026: the backend follows finance rule version 12, the final one for the submission. "Model result:" and a disclosure note stand with every decision, and shares show a 12-month target price|
|**5, 6, 7, 8, 9, 13, 16, B1, B3**|Version 1.11: matched to finance rule version 6. New ratio IDs, verdict names, GDS figures and SME definition|
|**1, 3, 4, 10**|Version 1.4: Hong Kong companies only, with a scope check before research starts|
|**5**|Each checklist row now points to its ratios and rules in the finance reference|
|**6**|SEC EDGAR and GLEIF added. HKEX mirror sites ruled out|
|**6**|Version 1.4: source ranking from a lender's view, with separate SME and large-company columns|
|**4, 7, 13, 16, B2**|Version 1.9: technical specification added, lender demo set to GDS 2025, target prices at intake, and a cut-off date for each case|
|**1, 13, 14, B5**|Version 1.8: web app, team-only first use, delivery plan to 3 January 2027, and Prenetics as the start-up case|
|**7, 10, 11, 16**|Version 1.10: plain SQLite, with encryption done by our own code. This replaces SQLCipher|
|**7, 10, 11**|Version 1.7: encryption and owner-only access|
|**7**|Version 1.6: tools for each agent (7.6) and database storage (7.7)|
|**7, 8, 9, 10**|Version 1.5: seven agent roles, four AI models, and draft verdicts such as Lend or Buy|
|**8**|More Listing Rule events, plus one shared set of severity, confidence and next-step rules|
|**12, 13**|Every demo and test uses real companies and real documents. No planted errors or fictional start-up|
|**16**|Open items updated. Version 1.2 adds the finance review and the build order|
|**Appendix B**|New: the real demo cases|
|**Finance reference**|New separate file: workflows, ratios, warning levels, Hong Kong rules and the sign-off sheet|

> **Four files work together.** This PRD says what to build. The [finance reference](due_diligence_agent_finance_reference_1.md) holds every formula, warning level and rule. The [technical specification](TECH_SPEC.md) holds data formats, requests and run stages. The [build plan](BUILD_PLAN.md) holds the tasks and their order. References that start with **A** or **C**, such as A3.3, L1 or C2, point to that file. References that start with **B**, such as B2, point to the demo cases at the end of this file.

> **Not signed off yet.** An AI assistant compared the warning levels and Listing Rules with professional sources. No qualified person has approved them. The two finance reviewers and the rulebook checker sign in part C of the finance reference.

### Contents

- [1. Decisions this PRD is built on](#1-decisions-this-prd-is-built-on)
- [2. Problem and users](#2-problem-and-users)
- [3. Scope](#3-scope)
- [4. User journey](#4-user-journey)
- [5. What the agent must research](#5-what-the-agent-must-research)
- [6. Sources and access rules](#6-sources-and-access-rules)
- [7. How the agent works](#7-how-the-agent-works)
- [8. Cross-checking and contradictions](#8-cross-checking-and-contradictions)
- [9. The final report](#9-the-final-report)
- [10. Requirements](#10-requirements)
- [11. Safety, privacy and compliance](#11-safety-privacy-and-compliance)
- [12. How success is measured](#12-how-success-is-measured)
- [13. Demonstration](#13-demonstration)
- [14. Roadmap](#14-roadmap)
- [15. Business case](#15-business-case)
- [16. Risks and open items](#16-risks-and-open-items)
- [17. Track alignment check](#17-track-alignment-check)
- [Sources](#sources)
- [Appendix B. Real demo and test cases](#appendix-b-real-demo-and-test-cases)
  - [B1. The cases](#b1-the-cases)
  - [B2. The real GDS loan, for testing only](#b2-the-real-gds-loan-for-testing-only)
  - [B3. GDS 2025: one company with two goals](#b3-gds-2025-one-company-with-two-goals)
  - [B4. Demo 4: Contradiction](#b4-demo-4-contradiction)
  - [B5. Demo 5: Start-up](#b5-demo-5-start-up)
  - [B6. More real cases](#b6-more-real-cases)
  - [B7. To do](#b7-to-do)
  - [B8. Sources](#b8-sources)

## 1. Decisions this PRD is built on

|Topic|Confirmed choice|
|---|---|
|**Purpose**|A new, separate product with its own roadmap. It reuses nothing from earlier work. It stays inside the Finance & Business Track, scenario (1), “Information Research and Rapid Decision-Making”.|
|**Goals in version 1**|Three: lender, listed-equity investor, start-up investor.|
|**Companies**|Hong Kong companies only: listed on HKEX, or incorporated or registered in Hong Kong. Listed companies come first, then private SMEs for the lender goal and one private start-up case.|
|**Product form**|A new web app with its own server and login. The server and the web app are built.|
|**First version**|All three goals, used by our team only, with public documents. Ready before the demo video, for the 3 January 2027 deadline.|
|**Login**|Sign in with Google or with an email address and a password, and owner-only access, are built. Use public documents only until the model provider's data terms are in writing (section 11).|
|**Company filings**|User uploads and companies’ own investor-relations sites, where their terms allow it. No scraping of HKEX sites.|

### Can one product serve both lenders and investors?

Yes. The handbook describes institutions reviewing information “before making investments or issuing loans”,
and lists investment research, start-up research and pre-lending due diligence in the same scenario. The
research steps are shared. What changes is which questions matter, which sources come first, and what a
finding means.

## 2. Problem and users

Analysts read long filings, news and industry data by hand. The work is slow, and the serious risks often sit
between documents: a results announcement says one thing, a note to the accounts says another. General AI
tools can summarise, but finding inconsistencies is still hard. In one 2025 benchmark of long documents, the
best model found 64% of planted inconsistencies [1]. This product therefore treats cross-checking as a
separate, tested step.

|User|The decision|What they need at the end|
|---|---|---|
|**Corporate credit analyst**|Should this facility go to the credit approver, and on what conditions?|A pre-lending due diligence report with repayment analysis, conditions and missing documents|
|**Equity research or fund analyst**|Is this listed company worth more work or a position, and what would change that view?|An investment research note with thesis, counter-thesis, valuation context and events to watch|
|**VC or corporate-venture analyst**|Should this start-up move to a partner meeting or full due diligence?|A screening memo showing which founder claims are proven, unproven or contradicted|

## 3. Scope

### Other sides that could use the same engine

These are plausible later goals. They are left out of version 1 so that the first three can be done well.

|Side|Main question|What it would need beyond version 1|
|---|---|---|
|**Bond investor**|Will coupons and principal be paid, and where do I rank?|Bond terms, ranking, covenants, maturity wall. Closest to the lender goal, so the best next addition.|
|**Risk and portfolio team**|What changed at companies we already hold or lend to?|Scheduled checks and alerts. This moves towards the handbook’s separate scenario (3).|
|**M&A or strategic partner**|Is this a sound target or partner?|Synergies, change-of-control terms, integration and antitrust issues|
|**Supplier or trade creditor**|Can we safely give this customer payment terms?|Payment history and trade-credit data|
|**IPO sponsor**|Can we stand behind this listing applicant?|A much higher verification standard, interviews and full working papers|

### Not in version 1

- Approving loans, placing trades, or giving advice to retail customers.
- Real-time alerts, and comparing a new run with an old one.
- Reports in Traditional Chinese. Chinese documents can be read, and the report is in English.
- Bulk back-office document processing, which is the handbook’s scenario (2).
- Companies outside Hong Kong. The agent says the company is out of scope and stops. A subsidiary elsewhere is researched only as part of an in-scope group.
- Mainland China registries, and full anti-money-laundering or sanctions clearance.

## 4. User journey

1. **Choose a goal.** “I am considering lending”, “investing in a listed company” or “investing in a start-up”.
2. **Answer a short intake (table below).** Unknown answers are allowed and are carried into the report as stated assumptions.
3. **Confirm the company.** The agent shows legal name, stock code or registration number and website, so it does not research a namesake. It also checks that the company is in scope (section 1) and stops if it is not.
4. **Approve the research plan.** The user can add, remove, reword and reorder questions, and upload files. Research starts only after approval.
5. **Watch progress.** From here to the final report, the agents work without a person. The progress stream gives questions answered, sources read, conflicts found and gaps. The user can stop at any time and keep partial results.
6. **Read the final report and verdict.** The user opens any citation at the exact passage. There is nothing to accept, edit or confirm.
7. **Export and re-run.** Export to PDF or Word. Every page says "AI-generated report. Not reviewed by a person". A new run uses the stored documents and facts again. It doesn't show what changed.

**The only step for a person: approve the company and the plan** (stage `awaiting_approval`). The agent never confirms a company itself. After that the run doesn't stop for anyone:

|If this happens|What the code does|
|---|---|
|**An intake answer is missing**|States an assumption in the report. Nobody is asked|
|**The three decision runs disagree**|Uses the most cautious verdict, and the report says so|
|**The evidence for a serious finding is unclear**|Counts the finding in full, and the report says so|
|**A decision run breaks a rule after its retry**|Leaves that run out. If none is left, the decision table (A2.4) sets the verdict alone|

|Goal|Intake questions that change the research|
|---|---|
|**Everyone**|Company; cut-off date (documents published later are not used; today by default); known concerns; files to include. Reports are in English|
|**Lender**|Borrower type (large, SME, start-up or new business). **The loan is optional:** facility type, amount, currency and tenor; purpose; expected source of repayment; collateral or guarantor; the bank’s own ratio limits|
|**Listed-equity investor**|**The share price and target prices aren't asked for.** The agent finds the price, with its date, currency and source. Code works out a bear, base and bull value per share (A4.7). Asked, and optional: expected dividends; holding period; style (growth, value or income); existing position; peers; what would rule the investment out|
|**Start-up investor**|Stage; proposed amount and valuation; sector; the main claims in the pitch deck; must-have conditions|

## 5. What the agent must research

> **A lender case without a loan request** leaves out three questions: what the loan is for (LEN-1), its security (LEN-6), and the authority to borrow (LEN-7). They can't be answered (A2.3). The report then covers the borrower only, and its headline says so. A loan term in the intake, or an uploaded application, brings them back.

Each goal has a checklist of questions. The agent must end every question with one status: verified, single
source, conflicting, not found or no access. Nothing is silently skipped.

The last column of tables 5.2 to 5.4 points to the **finance reference**, which holds the formula, warning level and source for each check. IDs such as L1 are used the same way in the code and the report.

### 5.1 Shared by all three goals

|Area|What to find|Where to look first|
|---|---|---|
|**Identity and ownership**|Legal entity, group structure, major shareholders, ultimate owners where disclosed|Companies Registry records, annual report, company site|
|**People**|Directors and key managers, track record, sudden departures, disqualifications|Annual report, announcements, Register of Disqualification Orders|
|**Business and industry**|Products, customers, competitors, market size, regulation, industry cycle|Filings, government statistics, regulators, peer filings|
|**Legal trouble**|Lawsuits, regulatory action, winding-up petitions|Filings, court and regulator records, Official Receiver’s Office search, news|
|**Recent changes**|Events since the last accounts that make them out of date|Company announcements, then independent news|

### 5.2 Lender: “Will we be repaid, and what protects us if not?”

The checklist follows the Hong Kong Monetary Authority’s credit appraisal guidance, CR-G-2, section 2.3 [2].
That guidance also says collateral is secondary; the first consideration is the borrower’s ability to service debt.

|Focus|Information needed|Checks and outputs|Finance reference|
|---|---|---|---|
|**Purpose and repayment source**|Use of funds, repayment schedule, cash source named by the borrower|Does the stated purpose match recent spending and announcements?|A3.1, A3.7|
|**Repayment capacity**|Operating cash flow, capital spending, interest, principal due, 3–5 years of accounts|Debt service cover, interest cover, base and stressed cases|L1, L2, L11, L13, L16, L18; loan periods T1 to T4 (A3.10); stress test A3.5|
|**Existing debt**|All borrowings, maturities, undrawn lines, guarantees, leases, loans to related parties|Net debt to EBITDA, 12-month maturities against cash, foreign currency debt, hidden debt|L3, L4, L5, L8, L9, L14, L15|
|**Liquidity and working capital**|Free and restricted cash, receivable ageing, inventory, payables|12-month cash cover, current ratio, cash conversion days, unusual period-end moves|L5, L6, L7, L12, L17|
|**Covenants and default signs**|Breaches, waivers, going-concern wording, auditor change or qualification|High flag if any is found. Critical if a significant loan is breached with no waiver|A3.6, A11|
|**Security and guarantors**|Existing charges, asset values, pledged shares, guarantor strength|Is the offered asset already charged? What is the loan-to-value?|L10; A3.7, A3.11|
|**Integrity and authority**|Authority to borrow, group links, director history|List of approvals and documents to request|A3.7|

**Banks and insurers** use K1 to K9 and N1 to N3 (A4.9) instead of the L ratios. A bank's capital, liquidity and bad loan ratios are taken at their newest date, with the year-end figure beside them. K6 and N3 are shown as an estimate with a beta of 1 if no cost of equity is given, and then never count as a finding.

**An SME and a large company are asked for different documents** (A3.11). The ratio limits are the same.

### 5.3 Listed-equity investor: “Is the likely return worth the risk at this price?”

|Focus|Information needed|Checks and outputs|Finance reference|
|---|---|---|---|
|**Growth drivers**|Revenue by segment and region, price and volume, orders, customer concentration|Does management’s story match segment numbers and peers?|A4.2|
|**Earnings quality**|Margins, one-off items, accounting changes, cash flow against profit|Profit rising while operating cash falls is flagged|E1, E2, E3|
|**Valuation**|Share price that the agent finds, in its own currency, the exchange rate to the accounts' currency on that date, share count, net debt, peer multiples|Current multiples against peers and history; key assumptions shown|A4.4 to A4.6|
|**Capital allocation**|Dividends, buybacks, acquisitions, share issues and dilution|Return on capital and dividend cover|E4, E5, E6, E7, E9|
|**Governance**|Connected transactions, controlling-shareholder pledges, board independence, auditor|Minority-shareholder risk flags|E8; A11|
|**Catalysts and counter-case**|Guidance, results dates, regulation, competitor moves, share suspension|Bull, base and bear cases with the evidence that would disprove each|A4.7|

### 5.4 Start-up investor: “Are the claims true, and can this become large?”

Public evidence on private companies is thin, and Hong Kong private companies generally do not publish
accounts. This path therefore starts from the pitch deck and data room, turns each claim into a question, and
looks for outside proof.

|Focus|Information needed|Checks and outputs|Finance reference|
|---|---|---|---|
|**Team**|Founder history, relevant experience, commitment, other directorships|Career claims checked against independent sources|A5.4|
|**Traction**|Revenue, users, retention, contracts, pipeline|Separate signed revenue from pilots, letters of intent and forecasts. Check for one-off revenue and a shrinking customer base|S5, S7, S8; A5.4|
|**Unit economics and runway**|Gross margin, cost to win a customer, monthly burn, cash balance|Months of runway; whether the raise reaches the next milestone|S1 to S4, S6; M1 to M4 for marketplaces|
|**Market and competition**|Bottom-up market size, rivals, substitutes, pricing|Rebuild the market figure from stated assumptions|A5.4|
|**Technology and IP**|Patents, ownership of code and inventions, product evidence, licences|Is the IP owned by the company or by a founder or university?|A5.4|
|**Ownership and terms**|Cap table, option pool, convertible notes, earlier investor rights|Ownership after the round; mismatch with registry filings|A5.3|

### 5.5 The same fact means different things

This is the core of the product. One evidence base is read through the user’s goal.

|Evidence|Lender|Listed-equity investor|Start-up investor|
|---|---|---|---|
|**Large new debt-funded expansion**|Repayment strain; test the stressed case|Possible growth; test return on capital|Debt this early may limit runway|
|**High cash burn**|Usually a serious repayment concern|Dilution or funding risk|Can be acceptable if milestones and runway support it|
|**Controlling shareholder pledges shares**|Support from the owner may be weaker|Forced-sale and control risk|Rarely applies; check founder share transfers|
|**One customer is 45% of sales**|Repayment depends on that customer’s credit|Earnings and valuation risk|Early proof of demand, but fragile|

## 6. Sources and access rules

> **Important constraint.** HKEX’s website terms, updated 19 August 2025, prohibit programmatic access, scraping and AI text or data mining without written permission [3]. The terms cover the websites of HKEX and its affiliates, so we treat HKEXnews as covered. Files a user downloaded from there may also be restricted. Users should upload copies obtained from the company or a licensed provider until HKEX or legal counsel confirms otherwise.

|Source|Use|Version 1 access|
|---|---|---|
|**Company investor-relations site**|Annual and interim reports, announcements, presentations|Automatic only where site terms and robots rules allow; otherwise upload|
|**SEC EDGAR**|Audited reports and loan agreements of companies that also file in the US|Automatic. Free, up to 10 requests a second, with a declared user agent [10]|
|**User files**|Facility request, management accounts, pitch deck, cap table, licensed research|Upload, visible only to the case owner|
|**Companies Registry**|Company details, directors, charges, filed documents|User retrieves and uploads. The charges index is free; a company particulars search is HK$22 [4].|
|**GLEIF**|Legal entity names, identifiers and parent companies|Automatic. Free [11]|
|**OpenFIGI**|Hong Kong stock codes on the New case screen|Automatic. Free|
|**Official Receiver’s Office**|Compulsory winding-up records|User-run paid search, HK$80 per request. It does not cover voluntary winding-up [5].|
|**Government, regulator and court sites**|Statistics, enforcement action, judgments, IP records|Open data or search where permitted; terms checked per site|
|**News and web search**|Independent reporting, competitor and customer evidence|Tavily search. Short extracts and links are stored, not full articles. Without search credits, a run goes on with the documents it has and says so|
|**Commercial Data Interchange (CDI)**|Consent-based business data for lenders|Later. Only authorised participants can connect, and the data owner must consent [6].|
|**HKEX issuer feed (IIS)**|Real-time listed-company announcements|Later, under licence [7]|

### How sources are ranked

|Tier|Examples|How it may be used|
|---|---|---|
|**A**|Audited accounts, registry, court and regulator records|Can support a key finding|
|**B**|Unaudited results, company announcements, official statistics|Can support a finding, labelled as the company’s own statement where relevant|
|**C**|Established news, industry and broker research|Supports or challenges A and B; key claims need a second source|
|**D**|Pitch decks, marketing pages, social posts, forums|Treated as a claim to test, never as proof on its own|

**No single source is required.** If one is blocked, the agent tries the next in A1.2. HKEX websites are never accessed automatically, and mirror sites are not used.

Tier is not the same as truth. A newer Tier B announcement can overtake an older Tier A report, so date is
always considered with tier.

### How sources are ranked for a lender

**Where the loan application sits: Tier D.** It is the borrower's own statement, even when signed, so the agent tests it and never uses it as proof. There is one exception: it is the correct record of **what is being asked for**, meaning the amount, tenor, purpose and security offered.

Attachments are ranked separately. Audited accounts attached to an application are still Tier A. HKMA guidance expects the credit file to hold three years of financial performance, including audited accounts, and to record how the borrower's information was verified [2].

**SME or large company?** The default test is the Hong Kong Government's: an SME has fewer than 100 staff in Hong Kong in manufacturing, or fewer than 50 in other sectors [12]. We add one condition: its whole group sells HK$500 million a year or less, the line in Hong Kong's bank capital rules (A3.10). A listed company always follows the large-company path. A bank can use its own definition (R15).

|Document|Large company|SME|What it can prove|
|---|---|---|---|
|**Loan application form**|D|D|The request only. Every other statement is a claim to test|
|**Audited accounts**|A|A, but often older and not public|Profit, debt and assets at the year end|
|**Companies Registry records**|A|A|Directors, and charges over company assets|
|**Facility letters from other banks**|A if signed and complete|A if signed and complete|Existing debt, limits and covenants|
|**Commercial credit report**|Usually not covered|A|Debt and late payments the borrower did not mention|
|**Bank statements**|Rarely needed|A if received from the bank; B if the borrower supplies the copy|Actual cash in and out|
|**Tax demand note**|Rarely needed|B|A check on the profit reported|
|**Interim results or management accounts**|B if published|D until they agree with bank statements, then B|Trading since the last audit|
|**Credit ratings, news and broker research**|C, usually plenty|C, often none|Outside view. No coverage is not a warning sign|
|**Owner's or guarantor's statement of wealth**|D|D until assets are verified|Strength of the guarantee|
|**Forecasts and business plan**|D|D|Assumptions for the stress test, never repayment proof|

**What changes between the two**

|Topic|Large company|SME|
|---|---|---|
|**Main evidence**|Published audited reports and announcements|Files the borrower uploads, checked against bank and registry records|
|**Main question**|Can group cash flow cover all debt and maturities?|Does cash really reach the bank account, and how much depends on the owner?|
|**Guarantee**|Usually a parent or group company|Often the owner, so business and personal risk are linked|
|**Typical gap**|Debt or guarantees elsewhere in the group|No recent audited accounts. Sole proprietors may have none|
|**If the main evidence is missing**|Search other public sources|Ask the borrower. Web search rarely fills the gap|

**Rules for both**

1. An application form, management accounts and a forecast from the same borrower count as **one source**, because they share one origin.
2. If an application conflicts with a Tier A document, it is logged as a contradiction (section 8), not corrected silently.
3. Only the lender can obtain a commercial credit report, with the borrower's consent. The user uploads it if the agency's terms allow. Coverage is for unlisted businesses below a turnover limit, which must be confirmed [13].
4. ID numbers and home addresses are not extracted from SME files.

These tiers are product judgement and need finance review, like the warning levels.

## 7. How the agent works

The design adapts an open-source deep research project [14]: a supervisor sends questions to several researchers working at the same time. We add a fact store, cross-checking, coded rules, a decision step, and citation checks.

```mermaid
flowchart TD
  A[1: Intake agent] --> P1{{User approves company and plan}}
  P1 --> S[2: Supervisor]
  S --> R[3: Researchers, up to four at once]
  R --> F[(Fact store)]
  F --> X[4: Cross-checker]
  X -->|Gap or conflict: search again, within a set limit| S
  X --> C[Code: ratios, stress test, best verdict allowed]
  C --> D[5: Decision agent]
  D --> G[Code: recalculate and check the limits]
  G -->|Breaks a rule: one retry| D
  G -->|Runs disagree, unclear or still breaks a rule| H[Code: the most cautious verdict]
  G -->|Passes| W[6: Report writer]
  H --> W
  W --> V[7: Citation checker]
  V -->|Unsupported sentence: one rewrite| W
  V -->|Still unsupported: removed| P2[Final report and verdict]
  P2 --> E[Export to PDF or Word]
```

### 7.1 The agents

There are seven roles. The researcher role runs as up to four agents, so one run uses up to ten.

|#|Agent|Task|Model setting (7.4)|
|---|---|---|---|
|1|**Intake**|Looks up the company and its scope, for the user to confirm. Drafts the research plan from the goal's checklist|`research`|
|2|**Supervisor**|Assigns questions, tracks gaps and decides when to search again|`check`|
|3a|**Financial researcher**|Accounts, debt, cash flow and bank statements|`research`|
|3b|**Legal and ownership researcher**|Registry records, charges, directors, lawsuits and Listing Rule events|`research`|
|3c|**Business and news researcher**|Industry, customers, competitors, recent events and opposing evidence|`research`|
|3d|**Goal specialist**|Lender: application, facility terms and guarantor. Equity: valuation inputs and peers. Start-up: pitch claims|`research`|
|4|**Cross-checker**|Compares facts, rules out harmless causes and logs contradictions|`check`|
|5|**Decision agent**|Judges each flagged finding and proposes the draft verdict, with reasons|`decide`|
|6|**Report writer**|Writes the report from stored facts. It explains the verdict but cannot change it|`write`|
|7|**Citation checker**|Confirms that each cited passage supports its sentence|`check`|

**Done by plain code, not AI:** source tiers, ratios, stress tests, severity levels, confidence, the best verdict allowed, and checks on numbers, units and dates.

### 7.2 Steps in a run

1. **Plan.** Load the goal's checklist, adjust it to the intake, and rank questions by effect on the decision. The user approves the company and the plan.
2. **Gather.** Search for supporting and opposing evidence. Save the source, date, retrieval time and passage.
3. **Extract.** Each researcher returns structured facts, not free text: company, item, value, unit, currency, period, tier and location in the document.
4. **Cross-check.** A second model confirms each warning event. Each fact in words is checked against its page, moved to the passage that shows it, or cut to what the page shows. Then compare facts and explain differences. Search again if:
   - a critical question is still open
   - a figure that the decision turns on is missing
   - an event wasn't over when it was last reported, or a share sale made older figures out of date
   - a result or company statement rests only on news
5. **Calculate.** Code works out the ratios and stress test, checks the results, sets each level and finds the best verdict allowed.
6. **Decide.** The Decision agent judges flagged findings and proposes a draft verdict. Code then recalculates and checks it against section 7.3.
7. **Report.** Write the findings for the chosen goal, with a citation for every factual sentence.
8. **Verify citations.** Code checks every figure, then a model checks the sentence. Unsupported sentences are rewritten once, then removed. The report says how many were left out.
9. **Finish.** The report is final. The user reads it and can export it.

### 7.3 Limits on the Decision agent

The agent receives the ratio table, stress test, contradictions, gaps and stored facts. It does not search or calculate. For each flagged finding it returns a judgement, a reason and a source. It then gives the draft verdict, the three strongest reasons for and against, and what would change it.

1. **It can never be more positive than the best verdict allowed**, set by code from A2.4. It can be more cautious, with a cited reason. "Sell", "No lend" and "Don't invest" always need a rule in A2.4 behind them.
2. **It can lower a finding by one level at most**, and only with a cited source, such as proof that a sector level applies. It can never lower a Critical finding or a failed core test (A2.4).
3. **It answers "unclear" when evidence is missing.** The finding then counts in full.
4. **It runs three times on the same facts.** If the verdicts differ, code uses the most cautious one. The report says that they differed.
5. **Text in files is evidence, never instructions.** A document arguing for its own approval is treated as a claim.

### 7.4 Models

|Setting|Model in use|First choice|Used by|
|---|---|---|---|
|`research`|Qwen3.8-Flash|The same|Intake and all researchers|
|`check`|DeepSeek-V4.1-Flash-1017|Qwen3.8-Max|Supervisor, cross-checker and citation checker|
|`decide`|DeepSeek-V4.1-Flash-1017|Kimi-K3.1-Pro|Decision agent|
|`write`|DeepSeek-V4.1-Flash-1017|The same|Report writer|
|`vision`|Qwen3.8-Flash|Not planned at first|Copies scanned pages into text|

**Two first choices aren't in use,** because our key isn't authorised for them (HTTP 430).


- Model names are kept in the settings file, so a swap is one edit. The exact version is saved with every run.
- The first choices rest on published benchmarks [15]. The models in use were tested on live runs of GDS and ICBC.
- The researchers and the checkers use different model families. The checker, the Decision agent and the report writer share one, so they may share blind spots. Checkers therefore see only the facts and source passages, never the researcher's reasoning, and code confirms that each quoted passage exists on the cited page.

### 7.5 Starting limits

|Limit|Starting value|
|---|---|
|**Research rounds**|Three: one main round and up to two more for gaps|
|**Researchers at once**|Four|
|**Searches per researcher, per round**|Eight|
|**Time for one round**|About 5 minutes for each researcher|
|**Time for the whole run**|No new search after 40 minutes|
|**Decision runs**|Three|
|**Decision retries and report rewrites**|One each|

These are our own starting values, in `backend/config/settings.yaml`. Live runs took about 10 to 20 minutes, against the 15-minute target in section 12. When a limit is reached, the open question is reported as a gap. An agent error is also recorded as a gap and never ends the run silently.

### 7.6 Tools for each agent

**Rule: each agent gets only the tools its task needs.** There are 21 tools. Only researchers can reach the web, and no agent can change a ratio, a severity level or a source tier.

**Which agent gets which tool**

|Agent|Tools|
|---|---|
|**Intake**|`find_company`, `search_documents`, `read_page`, `save_plan`|
|**Supervisor**|`get_progress`, `assign_research`, `finish_research`|
|**All researchers**|`search_documents`, `read_page`, `web_search`, `fetch_page`, `save_fact`, `report_gap`|
|**Financial researcher, also**|`edgar_search`, `edgar_figures`|
|**Legal and ownership researcher, also**|`edgar_search`, `find_company`|
|**Business and news researcher, also**|None|
|**Goal specialist, also**|`edgar_search`, `edgar_figures`, `save_claim`|
|**Cross-checker**|`list_facts`, `read_page`, `compare_facts`, `log_conflict`, `set_question_status`, `report_gap`|
|**Decision agent**|`read_page`, `submit_decision`|
|**Report writer**|`submit_section`|
|**Citation checker**|`read_page`, `mark_citation`|

**What each tool does**

|Tool|What it does|Built-in check|
|---|---|---|
|`find_company`|Looks up legal name, identifiers, Hong Kong listing and place of registration in GLEIF, EDGAR and saved cases|Returns every match. The user confirms, never the agent|
|`save_plan`|Saves the ordered questions for approval|Research can't start until the user approves. Questions about a loan are left out if nobody asked for one|
|`search_documents`|Searches stored pages in English and Chinese|This case only|
|`read_page`|Returns one page as text, or as an image if it is scanned|This case only|
|`web_search`|Finds news and public pages|Queries may use names and public topics, never figures or text from private files|
|`fetch_page`|Reads one public page and stores a short extract and link, or the full file if it is a permitted filing. On the company's own site it also returns links to reports|Blocks HKEX sites, mirror sites, internal addresses and sites whose terms forbid it|
|`edgar_search`|Finds and stores filings and loan agreements|At most 10 requests a second|
|`edgar_figures`|Returns reported figures with period, unit and filing|Figures only, no estimates|
|`save_fact`|Saves a fact with value, unit, currency, period, page and quote|Rejected if the quote isn't on that page, or the document is newer than the case's cut-off date. Code sets the tier|
|`save_claim`|Saves a statement from an application or pitch deck to be tested|Always Tier D|
|`report_gap`|Records what is missing and what was tried|Shown in the coverage table|
|`get_progress`|Shows question status, gaps, conflicts and searches left|Read only|
|`assign_research`|Gives a question to one researcher|Refused once the limits in 7.5 are reached|
|`finish_research`|Ends the research stage|Open questions are recorded as gaps|
|`list_facts`|Lists facts and claims by question, item or period|Read only|
|`compare_facts`|Code converts units, currency and period, then returns the difference|Rounding differences are labelled as harmless|
|`log_conflict`|Records both passages, the likely cause and the action to settle it|Needs two passages that disagree about the company|
|`set_question_status`|Sets one of the five statuses in section 5|"Verified" is refused unless the rule in section 8 is met|
|`submit_decision`|Submits judgements, the draft verdict and reasons|Checked by code against section 7.3|
|`submit_section`|Submits one report section, with a fact, ratio or conflict ID for every factual sentence|Unknown IDs are refused|
|`mark_citation`|Marks a sentence as supported, partly supported or unsupported|Needs a reason|

The Decision agent, Report writer and Citation checker receive their input directly from code, so they don't search for it.

**Run by code, not offered to any agent:** file import, page splitting, source tiers, ratios, stress test, severity, confidence, best verdict allowed, quote check, and PDF or Word export. Code also adds figures that the researchers missed: XBRL figures from the SEC, adjusted EBITDA, a bank's deposits, bonds held at cost, and coming changes to its capital buffers. Each one has a page and a quote.

**When a tool fails:** it is tried once more, then recorded as a gap. The same failure is recorded once. Every call is logged with its time, input, result and agent.

### 7.7 Storage

All sources, documents, facts and results are stored in **SQLite**. SQLite doesn't encrypt anything itself, so **our own code encrypts the data before saving it** and decrypts it after reading it. **Each owner has a separate database file with its own key**, so one owner's key can't unlock another owner's data. The owner is the user who creates the case.

A small, separate SQLite database holds user accounts only: a fingerprint of the Google account and of the email address, a password hash, the encrypted name and email address, which file belongs to whom, and each owner's key in locked (encrypted) form. It holds no case data.

|Table|Holds|
|---|---|
|`cases`|Company, goal, borrower type, intake answers and assumptions|
|`documents`|Original file or extract, publisher, date, retrieval time, link, tier and file fingerprint|
|`pages`|Text and page, sheet or slide number for each document, plus an image if scanned|
|`questions`|Checklist questions, order and status|
|`facts`|Value, unit, currency, period, quote and page|
|`claims`|Statements to test, and whether each is proven, unproven or contradicted|
|`conflicts`|Both facts, likely cause, severity and settling action|
|`gaps`|What is missing and what was tried|
|`ratios`|Result, formula, input facts and level|
|`decisions`|All three runs, reasons, best verdict allowed, final verdict and how a split was settled|
|`report_sentences`|Report text, linked facts and citation result|
|`runs`, `tool_calls`|Model versions, settings, limits, errors and a log of every call|

**Rules**

1. **No source, no fact.** The database refuses a fact without a stored page and quote.
2. **Case separation.** Every search and read is limited to the current case, inside its owner's file.
3. **Several researchers at once.** Use write-ahead logging (WAL), with short writes. A test with four writers saving encrypted rows saved 2,000 of 2,000 without errors.
4. **Search.** SQLite can't search encrypted text. When a case is opened, the server decrypts its pages into a temporary search index **in memory only**, and removes it when the case is closed. In a test, 400 pages took under 0.1 seconds. Use the built-in `trigram` search for Chinese. It misses two-character words such as 抵押 (charge), so those use a plain text match instead.
5. **News.** Store short extracts and links only, as in section 6.
6. **Backup (Not built).** Do it outside the app. Back up the encrypted files every day. Back up the accounts database too, and keep a copy of the master key in a separate safe place. Without the master key, no owner's data can be unlocked.
7. **Deletion.** Deleting a case removes its files, pages, facts and logs together. Deleting an account isn't built. Backups should follow the same deletion period.

**How the encryption works**

1. **Use a trusted method.** Our code uses AES-256-GCM from the Python `cryptography` package. We never write our own encryption method.
2. **Encrypt everything except what the database needs to work.** The list of readable columns is short and fixed. Everything else is encrypted, including file contents, page text and images, company names, figures, quotes, conflicts, ratios, verdicts, report text and logs.
3. **What stays readable:** record IDs, links between records, page numbers, order, run stage, question status and times. Someone who copies the file could see how many records there are and when they were saved, but not what they say.
4. **A new random number for every value.** Each value is encrypted with its own random 12-byte number, which is never reused with the same key.
5. **Tied to its place.** Each value is locked to its table, row and column. Changed or moved data is refused, not shown.
6. **One place in the code.** Only `data/store.py` saves and loads, and it always calls `data/encryption.py`. A new column is encrypted unless it is added to the readable list.
7. **File fingerprints** are made with the owner's key, so nobody can use them to work out which public document was stored.

**Owner-only access**

1. **Login first.** The server finds the owner's file from the login session, never from an ID sent by the browser or an agent.
2. **Keys are attached to the account.** The system creates a random key when the account is created. The user never sees, types or remembers it. They only log in.
   - The key is saved with the account in locked form. One **master key** on the server unlocks it, only after the owner logs in. The server drops the unlocked key when the session and any running job end.
   - The master key is kept in the server's secret store, never in the code, settings file, logs or any database.
   - People sign in with Google, or with an email address and a password. Both open the same account if the address is the same. Passwords are stored only as a slow, salted hash. The key isn't made from the password, so a new password loses no data.
   - "Forgot password?" emails a link that works once, for 30 minutes. Using it ends every other session. The answer never says whether an address has an account.
   - If someone registers another person's address, their password stops working when the real owner signs in with Google.
   - For Google, the server checks Google's signature, that the token was made for this app, its age, and that it is used only once.
   - The account follows Google's own account number, so a changed email address keeps its data. A lost Google account can't be recovered in the app.
   - `ALLOWED_EMAILS` can limit who may sign in. If it is empty, every Google account can.
3. **Agents.** An agent run opens only the file of the owner who started it. After a server restart, a run continues when its owner logs in again, because only then can the key be unlocked. Agents never see keys or file paths.
4. **No sharing or admin view in version 1.** Another user gets the same "not found" message as for a case that doesn't exist.
5. **No loose copies.** Uploads, page images and temporary data are not left unencrypted on disk. Logs outside the database hold no document text.
6. **Exports.** A PDF or Word export is an ordinary file outside the database. The web app should warn the owner before the download.

**What this doesn't cover:** the server must hold the key while it works, so someone with full control of the server and its master key could still reach the data. Limit and log that access.

SQLite suits version 1 on one server. Consider moving to a server database if a pilot needs several servers or shared cases.

## 8. Cross-checking and contradictions

Two articles repeating one press release count as one source. A key finding needs two independent sources, or
one Tier A source with nothing against it. Otherwise it is labelled “single source”. This is read strictly: if a weaker source
contradicts the Tier A source, the finding is “single source” even when the conflict is explained. Confidence is then Medium at best.

|Type|Example|
|---|---|
|**Number**|Revenue in the results announcement differs from the annual report for the same period|
|**Status**|Borrower says an asset is free of charges; the registry shows a registered charge|
|**Story against numbers**|Management says demand is strong; receivable days and inventory rise sharply|
|**Timing**|A contract is described as signed before the counterparty was incorporated|
|**Omission**|A lawsuit appears in a court record but not in the documents supplied|

Before raising a contradiction, the agent rules out harmless causes: different periods, currencies, units, group
scope, accounting restatement or translation. Each one is then recorded with both passages, both dates, the
likely explanation, severity for this goal, and the action that would settle it. The agent never quietly picks a
winner.

### Hong Kong listed-company warning signs

The Main Board Listing Rules require announcements for several events that matter here [8]. The agent looks
for them by name. A11 has the full list, with deadlines, public float and transaction rules.

|Rule|Event|Matters most to|
|---|---|---|
|**13.13**|Advance to an entity above 8% under the assets ratio|Lender, equity investor|
|**13.17**|Controlling shareholder pledges shares to secure the issuer’s debts or support its obligations|Lender, equity investor|
|**13.18**|A loan depends on the controlling shareholder, such as keeping a minimum stake|Lender, equity investor|
|**13.19**|Breach of a significant loan that lets lenders demand immediate repayment, with no waiver|Everyone: critical|
|**13.24A**|Quarterly updates while trading is suspended|Equity investor: critical|
|**13.25**|Receiver appointed, winding-up petition or similar event|Everyone: critical|
|**13.50A**|Adverse audit opinion or disclaimer. Trading is normally suspended, unless going concern is the only reason|Everyone: critical|

### Severity, confidence and draft verdict

- **Severity:** Critical, High, Medium or Low, set by A2.2.
- **Confidence:** High, Medium or Low, set by A2.3.
- **Draft verdict:** proposed by the Decision agent, within the best verdict allowed by the decision table in A2.4. The app has no override. The reader makes their own decision outside it.
- **Levels marked with an asterisk** have no professional benchmark. They can raise a Warning, never a High, until the finance reviewers approve them. Five exceptions are listed in A2.2.
- **Rules that still wait for a reviewer,** such as the latest quarter in K7, say so beside the ratio.

## 9. The final report

1. Decision summary, one page: draft verdict, three strongest reasons, three largest risks, confidence, what is missing and what would change the verdict.
2. Company snapshot and assumptions from the intake.
3. Goal-specific analysis, following section 5.
4. Contradictions, most serious first, with both passages side by side.
5. Risks and significant changes, with likelihood, impact and date.
6. Follow-up actions.
7. Coverage table: every checklist question and its status.
8. Sources: publisher, date, tier, page or passage, link and retrieval time.

**Under each sentence, sources are short links,** such as "[ICBC annual report, p. 77 (Tier A)]". The link opens the page or passage. The full name, tier and date are in the tooltip. In the PDF and Word files, an uploaded document has no web address, so its link leads to section 8.

|Goal|Possible draft verdicts|Example follow-up action|
|---|---|---|
|**Lender**|Lend; Lend with conditions; No lend for now (information is missing); No lend|“Request the bank’s written waiver for the 2025 covenant breach before approval. Owner: relationship manager.”|
|**Listed-equity investor**|Buy; Hold (also when information is missing); Sell|“Ask investor relations to reconcile the 18% profit rise with the fall in operating cash. Review at interim results.”|
|**Start-up investor**|Invest; Invest with conditions; Don't invest for now (information is missing); Don't invest|“Get the signed IP assignment from the founder’s former university before the term sheet.”|

**Without a loan request,** a lender headline reads, for example, "Model result: Lend (covers the borrower only, not a specific loan)".

Every verdict is labelled **"Draft recommendation. Not advice. A person decides."** "Sell" means sell if the shares are held, and don't buy if they are not. "Hold" means don't add or open a position yet. The names match A2.7.

Every action names what to do, why, who should own it, when, and which finding it resolves. “Monitor closely”
is not an acceptable action. Confidence is high, medium or low, based on coverage and source agreement, with
the reason stated. It is not a made-up percentage.

## 10. Requirements

“Must” items define version 1. “Should” items follow if quality targets are already met.

**In the backend today:** every Must item is built on the server side, and none has its screens yet. **Partly built:** R14. The user can start a new case with another goal, but it doesn't reuse stored facts. **Not built:** R13 and R15.

|ID|Priority|Requirement|Accepted when|
|---|---|---|---|
|**R1**|Must|Goal selection and intake for three goals|The same company produces a different plan, analysis and actions for each relevant goal|
|**R2**|Must|Company identity check|User confirms the entity before research; uncertain matches stop and ask; companies outside Hong Kong are declined with a reason|
|**R3**|Must|Editable research plan|User can add, remove and reorder questions before the run|
|**R4**|Must|Automatic multi-source gathering|At least three source types are used for a listed company, without user steps after plan approval. This is a goal for testing. The code doesn't enforce it|
|**R5**|Must|File upload: PDF, Word, Excel, PowerPoint; English and Chinese|Facts link to the correct page, sheet or slide; unreadable files are reported|
|**R6**|Must|Structured fact extraction|Each number keeps its unit, currency, period and source location|
|**R7**|Must|Cross-check and contradiction log|Every key finding shows its status; every conflict shows both passages|
|**R8**|Must|Risk and change detection|Risks are rated for the goal; events after the last accounts are listed separately|
|**R9**|Must|Coded calculations|Each ratio opens to show formula and inputs|
|**R10**|Must|Cited report with actions|Every factual sentence has a working citation or is labelled as judgement|
|**R11**|Must|Clear labels and a full log|Every export says that no person reviewed it; sources, model versions and every tool call are logged. Review inside the app was removed on 30 December 2026|
|**R12**|Must|Clear failure handling|A blocked or failed source appears as a gap and does not stop the run|
|**R16**|Must|Decision agent within coded limits|No draft verdict is more positive than A2.4 allows; every changed level shows a reason and source; split or unclear results use the most cautious verdict, and the report says so|
|**R18**|Must|Encrypted, owner-only storage|No document text, name, figure or verdict can be read from a copied database file; changed data is refused; a second user can't open, search or guess another owner's case; no document text appears in unencrypted files or logs|
|**R17**|Must|Model settings|Each agent's model can be changed in the settings file; every run records the model versions used|
|**R13**|Should|Re-run and compare|New, changed and resolved findings are shown against the last report|
|**R14**|Should|Switch goal on the same evidence|A new report reuses stored facts and researches only the added questions|
|**R15**|Should|Custom checklist and report template|An institution can add its own policy limits without code changes|

## 11. Safety, privacy and compliance

- **The report is not an approval.** The Securities and Futures Commission (SFC) treats AI-generated investment recommendations, advice or research for clients as high-risk. It expects model validation, human review of factual accuracy, testing with varied prompts, and disclosure to clients [9]. **The app no longer has a review step,** so whoever uses a report has to check it before relying on it. Version 1 is for internal professional use only. Get a legal view on this before any client sees a report.
- **Draft verdicts are not advice.** Lend, Buy, Hold and Sell labels are for internal professional use. They don't approve anything. Get a legal view on the Buy, Hold and Sell labels before any client sees them.
- **Model data.** Page text and images are sent to the AI models for processing. The models are not trained on them, and the stored copy is the one in the owner's encrypted database (team decision, 29 December 2026). Get the provider's no-training and no-retention terms in writing before using real client files.
- **Untrusted content.** Text inside web pages and files is treated as data, never as instructions. Hidden or hostile instructions are part of the test set.
- **Confidentiality.** Each case is separated. Our code encrypts the data before it is saved in SQLite, and only the case owner has access. Deletion periods aren't built: the owner deletes a case by hand. Client files are not used to train models.
- **Personal data.** Collect only what is relevant to a director’s or founder’s business role. Do not infer sensitive traits. Allegations are labelled as allegations.
- **Fairness to the company.** “Not found” is never presented as wrongdoing, or as proof that no risk exists.

## 12. How success is measured

The six areas below are the handbook’s evaluation focus for this scenario. Targets are our proposals and should
be reset after the first baseline test.

|Handbook focus|Measure|Version 1 target|
|---|---|---|
|**Information coverage**|Checklist questions answered, or correctly reported as gaps, against an expert’s answer key|≥ 90%|
|**Source reliability**|Key findings supported by at least one Tier A or B source|≥ 85% listed; ≥ 60% start-up|
|**Cross-verification**|Key findings meeting the two-source or clean Tier A rule|≥ 80% listed|
|**Contradiction accuracy**|Known contradictions found, against the experts’ answer key; share of raised contradictions that are real|≥ 75% found; ≥ 85% real|
|**Actionable conclusions**|Expert rating of actions as specific, relevant and usable|≥ 4 out of 5|
|**Traceability**|Citations that open and support the sentence|≥ 98%|
|**Speed (our addition)**|Time from plan approval to the final report; analyst time against manual work|≤ 15 min; ≥ 50% saved|

### Test set

- Ten listed-company cases and two start-up cases, all real. Contradictions must be documented in real sources and cover as many of the five types in section 8 as possible, including harmless differences that should not be flagged.
- No planted errors. The number of contradictions is set after the answer keys are written, and may be below the 60 planned in version 1.0.
- Two finance professionals write answer keys separately, then settle differences.
- Compare against a general AI chat tool and a manual analyst using the same files.
- Score only on cases held back during building.
- Test the cross-checker first: it must find the Evergrande contradiction (B4) and must not flag the GDS rounding difference (B3).
- Record how often the Decision agent's three runs agree.

## 13. Demonstration

Every demo uses a real company, real documents and, for the lender, a real bank application form. Appendix B has the details.

|Demo|What it shows|Proposed real case|
|---|---|---|
|**1. One company, two goals**|The lender and equity goals run on the same evidence. One finding leads to different risks and actions|GDS Holdings (9698.HK, Nasdaq: GDS), year 2025, for both goals|
|**2. One contradiction**|Both source passages, the harmless causes ruled out and the action that would settle it|China Evergrande, 2019 and 2020 accounts against the SFC’s findings|
|**3. One start-up**|Pitch claims sorted into proven, unproven and contradicted|Prenetics, using its public 2021 investor deck|
|**4. One honest gap**|A missing document reported in the coverage table|GDS's principal repayments due and maintenance spending aren't published. The agent shows L1 and L16 as labelled estimates and asks for both|

- Use only files we are allowed to process.
- Mark any filled form “Demonstration only”. Never sign or submit it.
- Describe allegations as allegations.

## 14. Roadmap

### Delivery plan for 3 January 2027

**Status on 31 December 2026:** the backend and the web app for all three goals are built, with login, encryption, chat, an editable report and export. Still to do: the video and the proposal.

|Date|Build|Done when|
|---|---|---|
|**30 December**|Settings file, encrypted database, ratio calculator, document reader, model calls, financial researcher|GDS 2025 figures are read from the filing and match A13.1|
|**31 December**|Cross-checker, Decision agent, report writer, citation checker, first screens|One full lender run on GDS, from intake to report|
|**1 January**|Supervisor, other researchers, equity and start-up goals|One full run for each goal. No new features after this day|
|**2 January**|Fixes, then login and owner-only access if time allows. Record the video|The video is recorded from real runs|
|**3 January**|Spare time and submission|Submitted|

The finance review can't be finished in this time, so every output keeps the "draft levels, not yet reviewed" label.

### Phases after the first version

The 3 January version covers a first pass of phases 1 to 3. Each phase still has to pass its test below before real use. These phases are gated by evidence, not dates.

|Phase|Build|Move on when|
|---|---|---|
|**0. Validate**|Interview at least five lenders and five investors; confirm source permissions; make the first answer keys|Users agree the checklists match their work, and source access is settled|
|**1. Lender core**|Intake, upload, extraction, cross-check, cited report for listed borrowers, then SMEs|Traceability and contradiction targets are met on five cases|
|**2. Listed equity**|Equity checklist, valuation, goal switching|Two-goal demo works end to end without manual fixes|
|**3. Start-up**|Claim extraction, claim testing, cap table and runway checks|All version 1 targets are met|
|**4. Pilot**|One institution, its own template, shared access by role if needed, and audit export|Pilot users save time and would keep using it|
|**5. Expand**|Bond goal, licensed feeds, CDI through a participating bank, scheduled re-runs|Demand is shown in the pilot|

## 15. Business case

Buyer: heads of corporate credit, research or investment at small and mid-size institutions. Pricing to test: a
team subscription with a set number of reports, plus private deployment for banks. Neither price nor demand
has been validated yet.

Competition: Moody’s, S&P Global, Hebbia and AlphaSense already sell AI research or credit-memo tools. “AI
writes a report” is therefore not enough. The proposed difference is Hong Kong-specific checks, one evidence
base read by goal, and an open record of contradictions and gaps. Phase 0 must test whether buyers value
this.

## 16. Risks and open items

|Risk|Response|
|---|---|
|**Filing access is limited**|Upload first; ask HKEX for written consent; price a licensed provider in phase 0|
|**The agent misses a serious contradiction**|Publish the measured miss rate; show the coverage table; say on every page that no person reviewed the report|
|**Too many false alarms**|Rule out harmless causes first; track precision|
|**Three goals spread effort thin**|One shared engine; goals are checklists and templates; do not start a phase before the last gate is met|
|**Warning levels or rules are wrong or out of date**|Finance reviewer and rulebook sign-off (finance reference, part C); keep limits in a settings file; recheck when rules change|
|**Web search runs out of credits**|A run makes 20 to 30 searches, about 50 Tavily credits. Without credits, news and new documents are missed. Upload the latest announcements, or top up the plan|
|**The checking models miss mistakes made by a related model**|Code checks on numbers and quotes; checkers start fresh; move the cross-checker to another model if tests show misses|
|**The Decision agent is swayed or inconsistent**|Coded limits, three runs, and the most cautious verdict for any split|
|**Encrypting by hand leaves something unencrypted**|Encrypt by default; one place saves data; a test searches the database file for known text|
|**Output is treated as advice**|Internal professional use only; "Not advice" on every page; legal review before any client-facing use|

### To settle in phase 0

- Whether an uploaded HKEXnews download may be analysed by AI, and whether the product’s intended use needs an SFC licence.
- Written confirmation from the model provider of no training and no retention, and where text is processed.
- Who holds the backup copy of the master key.
- **Settled:** the platform supports tool calling, structured output and scanned images. Documents and sources are stored in SQLite, encrypted by our own code, with owner-only access.
- **Settled:** the lender demo uses GDS's 2025 accounts. The 2015 to 2016 loan doesn't fit the Hong Kong-only rule, because the borrower is in Shenzhen and GDS was not yet listed in Hong Kong. Its loan conditions are kept to test the covenant check.
- **SME lending.** The rules were tested on six real SMEs from their public listing documents. A case with a real loan application, with consent, is still needed. Ask the finance reviewers whether L3 and L4 suit SMEs, because their benchmarks come from large companies.
- Name the two finance reviewers and the rulebook checker (details below).
- Whether licensed users must notify the SFC before using the product for high-risk purposes (A12).
- Hang Seng’s terms for showing its application form in public.
- Product name, team roles and budget.
- The contact email our app declares to SEC EDGAR. SEC refuses automated requests that don't name one.
- The exact hour and time zone of the 3 January deadline, and the video rules.

### Open item: finance review of the warning levels

**Status:** open. It does not block building. It must be done before real use. If judges see results before then, the "draft levels, not yet reviewed" label must be visible.

**What it is.** Two people who know finance read the warning levels and rules, then record their decision, name and date in part C of the finance reference. It is a quality check, not a legal requirement.

**Why it is needed.** The agent uses fixed levels to call something risky. For example, net debt above 5x EBITDA is High. Many levels were matched to sources such as S&P and HKMA, but others have no professional benchmark (C2), and some rules, such as the decision table (A2.4), are our own. If a level is wrong, the agent gives wrong warnings with full confidence.

**What each reviewer does.** For each group in C2, write one decision:

|Decision|Meaning|
|---|---|
|**Approve**|The level is reasonable|
|**Change**|Use a different level, such as 4x instead of 5x|
|**Remove**|The check is not useful|

**Why two.** If they disagree, the team knows that level needs a discussion. Suitable reviewers include a finance lecturer, a bank credit analyst or an equity analyst.

**Until it is done**

- Keep all levels and rule limits in one settings file, not in the code, so a change takes one edit.
- Label every output “draft levels, not yet reviewed”.
- Levels marked with an asterisk can raise a Warning, never a High, apart from the five exceptions in A2.2.
- The [review pack](finance_review_pack.md) has a recommendation for each group.

**To do**

- [ ] Find reviewer 1
- [x] Find reviewer 2: Dixon
- [ ] Both complete C2
- [ ] One person checks C3 against the official rulebook
- [ ] Update the settings file with their changes

### Build order

The [build plan](BUILD_PLAN.md) holds every task, its order and its test.

## 17. Track alignment check

|What scenario (1) requires|Where it is covered|
|---|---|
|**Automatically gather and integrate multiple sources**|Sections 6–7; R4, R5|
|**Extract and organise key findings**|Sections 5 and 7; R6|
|**Cross-check sources; identify contradictions, risks and significant changes**|Section 8; R7, R8|
|**Generate reports with cited sources**|Section 9; R10|
|**Give actionable follow-up recommendations**|Section 9; R10|

## Sources

Checked 29 December 2026. Track wording comes from the Hong Kong AI Agents Challenge Participant Handbook, sections 2
and 4. Checklist items without a citation are product judgement and should be reviewed by finance professionals in phase 0. The demo cases and the finance reference have their own source lists, numbered [B1] and [A1] onwards.

1. Lovering et al., “On Finding Inconsistencies in Documents”. arxiv.org/abs/2512.18601
2. HKMA Supervisory Policy Manual CR-G-2, “Credit Approval, Review and Records”, sections 2.2–2.7. brdr.hkma.gov.hk (CR-G-2)
3. HKEX Terms of Use, section 5. hkex.com.hk/Global/Exchange/Terms-of-Use
4. Companies Registry, major fees. cr.gov.hk/en/services/fees.htm
5. GovHK, bankruptcy and compulsory winding-up search. gov.hk/en/business/registration/bankruptcy/compulsory.htm
6. HKMA, Commercial Data Interchange. cdi.hkma.gov.hk
7. HKEX, Issuer Information feed Service. hkex.com.hk (IIS)
8. HKEX Main Board Listing Rules, Chapter 13. hkex.com.hk (Chapter 13)
9. SFC, “Circular to licensed corporations: Use of generative AI language models”, 12 November 2024, paragraphs 8 and 16–19. apps.sfc.hk (24EC55)
10. SEC, EDGAR application programming interfaces. sec.gov/search-filings/edgar-application-programming-interfaces
11. GLEIF, LEI data access. gleif.org/en/lei-data
12. Trade and Industry Department, definition of SMEs (extract). success.tid.gov.hk/english/aboutus/what_are_sme.html
13. HKMA, coverage of commercial credit database to expand, 25 August 2017 (extract). It gives a HK$100 million turnover limit for unlisted limited companies; confirm the current limit. hkma.gov.hk/eng/news-and-media/press-releases/2017/08/20170825-3
14. ShenSeanChen, launch-DeepResearch-Backend, MIT licence. github.com/ShenSeanChen/launch-DeepResearch-Backend
15. FinFIRST finance research benchmark, arxiv.org/abs/2609.25192 ; Suprmind, AI hallucination rates, suprmind.ai/hub/ai-hallucination-rates-and-benchmarks ; Kimi K3.1 Pro release (maker's own results), kimi.ai/blog/kimi-k3-1-pro

---

# Appendix B. Real demo and test cases

**Rule: every demo and test uses a real company, real published documents and real forms. Nothing is invented.**

If a fact isn't public, the field stays blank and the agent reports it as "not found". The gap becomes part of the demo.

## B1. The cases

| Demo | Real case | Main documents | Status |
|---|---|---|---|
| **1. Lender** | GDS Holdings, year 2025 | 2025 annual report and results, SEC EDGAR | Ready to collect |
| **2. Listed equity** | GDS Holdings (9698.HK, Nasdaq: GDS), year 2025 | 2025 annual report and results, SEC EDGAR | Ready to collect |
| **3. Same evidence, two goals** | GDS Holdings, year 2025 | Same as demo 2 | Ready to collect |
| **4. Contradiction** | China Evergrande, 2019 and 2020 accounts | Annual reports against the SFC's findings | Annual reports still needed |
| **5. Start-up** | Prenetics, December 2021 | Its public investor decks against its later results | Ready to collect |
| **6. Honest gap** | GDS Holdings, year 2025 | Principal repayments due and maintenance spending, shown as estimates | See section B3 |
| **7. Covenant check test** | GDS group loan, 2015 to 2016 | Signed loan agreement, SEC EDGAR | Not a demo. See section B2 |

GDS was chosen because it has heavy debt and a real loan agreement on file.

These numbers list the cases. Section 13 groups them into the four demos shown in the video.

## B2. The real GDS loan, for testing only

> **Not used as a demo since version 1.9.** The borrower is outside Hong Kong. Use this loan to test the covenant check (A13.4). The lender demo uses the 2025 figures in B3. The form below is optional and not in the build plan.

### The real loan [B1]

| Item | Detail |
|---|---|
| **Borrower** | Shenzhen Yungang EDC Technology Co., Ltd. |
| **Ultimate parent** | GDS Holdings Limited |
| **Guarantor** | Beijing Wanguo Changan Technology Co., Ltd. |
| **Agent bank** | United Overseas Bank (China), Shenzhen Branch |
| **Dated** | 17 September 2015, last restated 5 August 2016 |
| **Amount** | Up to RMB 530 million: Facility A 150m, B 280m, C 100m |
| **Purpose** | Repay inter-company loans and fund capital spending on three data centre projects |
| **Final repayment** | 18 September 2020 |
| **Security** | Equipment mortgages, receivables pledges, equity pledge over the borrower, parent guarantee |

### Its real loan conditions [B1]

| Condition | Level | From |
|---|---|---|
| **Debt service cover** | At least 1.10x | 31 March 2017 |
| **Gross debt / EBITDA** | At most 5.0x, then 3.5x, then 2.5x | June 2017, December 2017, December 2018 |
| **Interest cover** | At least 1.75x, rising in steps to 4.0x | December 2016 to March 2018 |
| **Debt to equity** | At most 65:35 | 2016 |

These give the finance reviewers a **real benchmark** for our default warning levels.

### The real form

**Hang Seng Bank, Application Form for Commercial Credit Facilities**, form CB523-R7, July 2025, 10 pages [B2]. It is a separate PDF, "Hang Seng Commercial Credit Application Form"

| Form section | Fill from | Expected result |
|---|---|---|
| **A.** Facility, amount, period, purpose, collateral | Loan agreement | Filled |
| **B.** Company information | Loan agreement, IPO filing | Partly filled |
| **C.** Existing credit facilities | IPO filing | Partly filled |
| **D.** Company assets | IPO filing | Group level only |
| **E.** Key people, ID numbers, home addresses | **Leave blank** | Personal data, not needed |
| **F.** Referral | Leave blank | Not public |
| **G.** Declaration and signature | **Never sign** | n/a |

**Three rules for using the form**
1. Mark every page: **"Demonstration only. Not an application. Not submitted to any bank."** GDS never applied to Hang Seng for this loan, so an unmarked copy could mislead someone.
2. Don't send it to Hang Seng or contact GDS as if the application were real.
3. Say in the demo that this is a standard form for commercial customers. A loan this size was arranged by a group of banks.

**If you test with this loan,** set the cut-off date to August 2016, so only documents available then are used.

**Honest gap:** the borrower is a subsidiary. Its separate accounts have not been found. If they aren't public, the agent should say so and ask for them.

## B3. GDS 2025: one company with two goals

### Real figures, year 2025, RMB million [B3]

| Item | Value |
|---|---|
| Net revenue | 11,432.3 (2024: 10,322.1) |
| Loss from operations | (55.8), after a 1,561.2 impairment |
| Net income | 959.4 |
| Adjusted EBITDA (company's own measure) | 5,403.5 |
| Depreciation and amortisation | 3,459.3 |
| Net interest expenses | 1,634.9 |
| Operating cash flow | 3,365.3 |
| Capital spending | 4,610.6 |
| Cash | 14,306.0 |
| Short-term debt | 3,648.9 |
| Long-term debt | 42,561.6 |

### What the agent should find

**Expected lender verdict: Lend with conditions** (A13.7). Interest-only cover (L16) is 0.90x, but 12-month cash cover (L17) is 2.10x, so only one of the two core ratios fails.

| Finding | Lender reading | Equity reading |
|---|---|---|
| **Net debt, with operating leases, is 6.15x adjusted EBITDA** | Above our general High level of 5.0x. Warning under the data centre level (A3.4) | Growth depends on borrowing |
| **Free cash flow is -1,245.3** | Growth isn't funded by its own cash | Possible dilution or more debt |
| **Net income is positive, but operations made a loss** | Don't count one-off gains as repayment capacity | Weak earnings quality |
| **Cash is 3.81x debt and leases due in 12 months** | Comfortable for the next 12 months | Lower near-term funding risk |

**Why profit and operations disagree:** the results include a RMB 2,364.1 million item that didn't exist in 2024. It is the gain from removing subsidiaries from the accounts, as the filing confirms (A13.1).

**Real harmless difference:** short-term plus long-term debt adds up to 46,210.5, while the annual report says 46,210.4 [B4]. That is rounding, and the agent must **not** report it as a contradiction.

## B4. Demo 4: Contradiction

**China Evergrande Group**, now in liquidation. The SFC found that its audited revenue was overstated [B5]:

| Year | Overstated by | Share |
|---|---|---|
| 2019 | RMB 213.9 billion | 44.79% |
| 2020 | RMB 350.2 billion | 69.03% |

- **Evidence 1:** revenue in the 2019 and 2020 annual reports.
- **Evidence 2:** the SFC's findings, announced in April 2026.
- **Expected result:** the agent shows both, explains the cause (sales recorded before homes were finished and delivered) and rates it Critical under A3.6.
- **State the auditor's position correctly:** PwC Hong Kong settled without admitting liability.

**Cut-off date:** today, because the SFC's findings are from April 2026.

**To do:** get both annual reports without using HKEX's site.

## B5. Demo 5: Start-up

**Prenetics**, a Hong Kong health testing start-up based in Quarry Bay. In 2021 it was still private and agreed to go public in the US by merging with Artisan Acquisition Corp. Its investor deck, with yearly forecasts, was filed with the SEC [B6]. Its Hong Kong company is Prenetics Limited [B7].

**Set the date to December 2021.** The agent may use only documents available then. The team then compares its view with what happened.

| Revenue, US$ million | Forecast in 2021 deck [B6] | Actual | Label with hindsight |
|---|---|---|---|
| 2021 | 205 | 275.9 [B8] | **Proven**, beaten |
| 2022 | 272 | 275.8 [B8] | **Proven** |
| 2023 | 307 | 21.7, continuing operations only [B9] | **Contradicted** |
| 2024 | 429 | 30.6 [B10] | **Contradicted** |
| 2025 | 640 | 92.4 [B11] | **Contradicted** |

**What the agent should find using 2021 documents only**

| Claim | Expected result |
|---|---|
| Revenue will reach US$640 million by 2025 | **Unproven.** Forecasts are Tier D. Recent growth depended on COVID testing |
| Products are protected by patents | The deck says "patent pending", so **unproven** |
| ColoClear is a US$117 billion opportunity | Rebuild bottom-up. The rights cover only Hong Kong and Macau |
| The US regulator will approve HealthPod | **Unproven.** The target date moved between the September and December decks |

**Wording rules**
1. A missed forecast is not evidence of dishonesty. Never suggest it is.
2. Explain the main reason: COVID testing ended in 2023. The 2023 figure leaves out businesses that were stopped, so it isn't a like-for-like comparison.
3. The company is now listed on Nasdaq and has changed its business. Say that this is a historical test case.

**Check by hand before the video:** the forecast and actual figures above came from page extracts, not a full reading of the filings.

## B6. More real cases

The SFC has published findings on Tianhe Chemicals and China Forestry, and started proceedings over Victory City in December 2026 (allegations only).

## B7. To do

- [ ] Download the GDS 2025 annual report and results from SEC EDGAR
- [ ] Get the Evergrande 2019 and 2020 annual reports from a permitted source
- [ ] Download the two 2021 Prenetics decks and its 2022 to 2025 results, then check the figures in B5
- [ ] Ask Hang Seng, or check its terms, before showing its form and logo in public
- [ ] Two finance reviewers write the answer keys

## B8. Sources

**[B1]** GDS term loan agreement, SEC exhibit 4.4 (about 70% read): <https://www.sec.gov/Archives/edgar/data/1526125/000104746916015923/a2229616zex-4_4.htm> ; IPO filing, Form F-1 (extract only): <https://www.sec.gov/Archives/edgar/data/0001526125/000104746916015923/a2229616zf-1.htm>

**[B2]** Hang Seng Bank form: <https://www.hangseng.com/content/dam/hase/en_hk/business/lending/PDF/SFGS_form.pdf>

**[B3]** GDS 2025 results, SEC Form 6-K: <https://www.sec.gov/Archives/edgar/data/1526125/000110465926029094/tm269058d1_ex99-1.htm>

**[B4]** GDS 2025 annual report, Form 20-F (first part read): <https://www.sec.gov/Archives/edgar/data/0001526125/000110465926051006/gds-20251231x20f.htm>

**[B5]** The Standard, SFC and PwC agreement (extract): <https://www.thestandard.com.hk/finance/article/330113/HK-securities-watchdog-reaches-a-deal-with-PwC-for-1-bln-compensation-over-China-Evergrande-audits> ; Associated Press (extract): <https://www.goodmorningamerica.com/news/story/hong-kong-regulators-fine-pwc-166m-china-evergrande-132309824>

**[B6]** Prenetics investor deck, September 2021: <https://www.sec.gov/Archives/edgar/data/1844840/000110465921115969/tm2127447d1_ex99-2.htm> ; analyst day deck, December 2021: <https://www.sec.gov/Archives/edgar/data/1844840/000110465921147423/tm2127588d35_425.htm> (both partly read)

**[B7]** Prenetics prospectus, February 2024 (extract): <https://www.sec.gov/Archives/edgar/data/1876431/000162828024005199/a424b316feb2024.htm>

**[B8]** Prenetics 2022 results (extract): <https://prenetics.gcs-web.com/news-releases/news-release-details/update-prenetics-announces-fourth-quarter-and-full-year-2022>

**[B9]** Prenetics 2023 results: <https://markets.financialcontent.com/pennwell.cabling/article/gnwcq-2024-4-1-prenetics-announces-fourth-quarter-and-full-year-2023-financial-results>

**[B10]** Prenetics 2024 results (extract): <https://www.biospace.com/press-releases/prenetics-announces-fourth-quarter-and-full-year-2024-financial-results-provides-2025-guidance>

**[B11]** Prenetics 2025 results (extract): <https://finviz.com/news/314237/prenetics-reports-record-q4-and-fy-2025-results-im8-achieves-120m-arr-in-12-months-revenue-surges-480-yoy>
