# Backend: Goal-Based Due Diligence Agent

A FastAPI server that plans, researches, calculates and writes a cited due diligence report for three goals: lender, listed equity and start-up. The [PRD](../PRD_Goal_Based_Due_Diligence_Agent.md) says what it does, the [technical specification](../TECH_SPEC.md) how the parts fit, and the [finance reference](../due_diligence_agent_finance_reference_1.md) holds every formula. The rules follow **Rule Version 6**. PRD 1.13 and the third draft of the technical specification describe this backend as it is built.

> Every verdict is a **draft recommendation. Not advice. A person decides.** The warning levels are **draft levels, not yet reviewed**. Dixon approved the five fixes of version 6. Hans still has to confirm them.

## Start it

You need Python 3.13. Run these from the `backend` folder, one at a time.

The environment goes in a short path in your home folder. Inside a deeply nested project folder, Windows can't load one of the compiled packages ("The filename or extension is too long").

```powershell
py -3.13 -m venv $HOME\.venvs\finerint
```

```powershell
& $HOME\.venvs\finerint\Scripts\python -m pip install -r requirements-dev.txt
```

```powershell
Copy-Item .env.example .env
```

Fill in `.env`, then start the server:

```powershell
& $HOME\.venvs\finerint\Scripts\python -m uvicorn app.main:app --port 8000
```

The server is at <http://localhost:8000>, and its description is at `/docs` and `/openapi.json`. Without the master key in `.env`, no owner's data can be read, so keep a copy of it somewhere safe.

**If a login answers with the code `old_data`,** that account's cases were saved by an older build. Stages, verdict names and figure names have changed since, so those cases can't be opened, and the server leaves the file alone. Register a new account, or delete the `var` folder if you don't need any of the data in it.

## Set up signing in

People sign in with an email address and a password, or with Google. The password way works without any setup. For Google, one person does this once, for free:

1. Open <https://console.cloud.google.com/auth/clients> and make a project.
2. Google asks for an app name and a contact email first. Choose **External**.
3. Choose **Create client**, then **Web application**.
4. Under **Authorized JavaScript origins**, add these:
   - `http://localhost`
   - `http://localhost:8000`
   - `http://localhost:5173`
   - the web app's real address, once it has one
5. Copy the **Client ID** into `backend/.env` as `GOOGLE_CLIENT_ID`. The client secret isn't needed.
6. While the app is in **Testing** at Google, add each person under **Audience**, **Test users**.

Restart the server and open <http://localhost:8000/login>. After signing in there, `/docs` works too.

To let only some people in, list their addresses in `ALLOWED_EMAILS`. They then sign in with Google first, because that proves the address is theirs. Every run costs search and model credits, so do this before the server is public.

**"Forgot password?" needs an email account to send from.** Until it is set up, the app says so. With Gmail:

1. Turn on 2-Step Verification, then make an app password at <https://myaccount.google.com/apppasswords>.
2. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `MAIL_FROM` in `backend/.env`. The lines are in `.env.example`.

The link in the email opens `/reset-password` on the web app (`FRONTEND_ORIGIN`). Until the web app has that page, set `FRONTEND_ORIGIN=http://localhost:8000` to use the plain one.

Accounts from the Google-only build carry over. Accounts from the first builds, with a username, can't be opened any more, and their files are left alone.

## Test it

```powershell
& $HOME\.venvs\finerint\Scripts\python -m pytest
```

These tests need no network. The live ones call the model platform, SEC EDGAR, GLEIF and Tavily, and cost model credit:

```powershell
& $HOME\.venvs\finerint\Scripts\python -m pytest -m live -s
```

To check only the four models:

```powershell
& $HOME\.venvs\finerint\Scripts\python -m app.agents.smoke
```

## Where things are

| Folder | What it holds |
|---|---|
| `config` | `settings.yaml` has every threshold, limit and model name. `figures.yaml` lists the figure names, `events.yaml` the warning events, `checklists` the questions |
| `app/data` | Encryption, the owner database, logins and sessions, the document reader, search and guarded web access |
| `app/rules` | The calculators and the decision table. Exact decimals, no AI |
| `app/tools` | The 21 tools, and which agent gets which |
| `app/agents` | The model client, the prompts, each agent's step and the LangGraph run order |
| `app/api`, `app/export` | The routes, live progress, and PDF and Word export |

## How a run goes

1. `POST /api/cases`, then upload any files, then `POST /api/cases/{id}/runs`.
2. Follow `GET /api/cases/{id}/progress`. At `awaiting_approval`, confirm the company with `PUT /plan` and call `POST /plan/approve`.
3. At `finished`, read `GET /report` and download `GET /export`. There is nothing to confirm.

The stage is saved after every step. After a server restart, a run continues when its owner next logs in, because only then can their key be unlocked.

**Approving the company and the plan is the only step for a person.** If the three decision runs disagree, code uses the most cautious verdict. An unclear finding counts in full. If no run is usable, the decision table sets the verdict. The report says so each time (`settled_because`). A missing intake answer becomes a stated assumption.

## Models in use

| Role | Specified | In use | Why |
|---|---|---|---|
| `research` | Qwen3.8-Flash | Qwen3.8-Flash | Passes every check |
| `check` | Qwen3.8-Max | DeepSeek-V4.1-Flash-1017 | The key isn't authorised for Qwen3.8-Max (HTTP 430) |
| `decide` | Kimi-K3.1-Pro | DeepSeek-V4.1-Flash-1017 | The key isn't authorised for Kimi-K3.1-Pro (HTTP 430) |
| `write` | DeepSeek-V4.1-Flash-1017 | DeepSeek-V4.1-Flash-1017 | Passes every check |

If the platform authorises the other two, change the two lines in `config/settings.yaml` and run the smoke test.

## Safeguards added after live runs

Real models on real filings made mistakes that no offline test had shown. Code now handles each of them:

- **Debt** is added up from its parts and checked against the company's stated totals. A line for "borrowings" alone can't hide leases or bonds, and the part of a long loan that is due this year is never counted twice.
- **Standard figures** that the researchers missed are filled in from the company's XBRL data at the SEC, each with its page and quote.
- **Adjusted EBITDA**, which sets L3, L4 and the core tests when a company publishes it, is read by code from the company's own reconciliation table if the researchers miss it. The column is found by the year's depreciation and net profit.
- **One date for the balance sheet.** Figures from two dates are never mixed, and one stray figure can't change which year the accounts are for. A start-up's runway uses its newest cash, with the prepaid money and the burn of the same date.
- **Covenants** count only while their loan is shown to be outstanding.
- **Warning events** need a quote that says so: a "breach" has to mention a breach, a default or a waiver. A second model then reads each passage before it counts, and another one steps in if that answer can't be used. A risk factor or "in compliance" isn't an event.
- **A percentage** is never saved as an amount, and an unfinished note is never saved as a fact. "Cost efficiency ratio (%) | 50.2" is 50.2%, not 5,020%.
- **A tax charge** printed in brackets stays a charge. Read as a credit, it would add to the cash that repays a loan. A real tax credit isn't counted as cash either.
- **Pre-tax profit** is net profit + tax where the reported line leaves out associates, as in A13.1.
- **Capital spending** is never taken from "net cash used in investing activities", where sales are netted off. That would make the core tests look better than they are.
- **A bank's deposits** at each date are read by code from its own reports, for the quarterly change in K7. A figure counts only if a second page confirms it.
- **Two columns of a PDF table** are never read as one long number, so correct quotes aren't refused.
- **A bank's capital requirement** always includes its buffers. K1 isn't graded against the bare 4.5% or 5% minimum.
- **Hidden text** in web pages and filings is skipped, but a page that sets its text size line by line, such as HSBC's annual report, is read in full.
- **The newest figure leads.** A bank's capital, liquidity and bad loan ratios are taken at their newest date, with the year-end figure beside them. The ratio table shows each date. Ratios over a period, such as cost-to-income, stay on full years.
- **A capital requirement that is about to change,** and shares sold since the last report, are shown beside K1. They don't set its level.
- **K8** is read by code from the note on fair values: book value less fair value of the bonds held at cost. Bonds worth more than their book value hide no loss.
- **A fact in words** has to be shown by its own quote. A model checks each one, and code moves it to the passage that shows it. If two models find no such passage, the fact is left out.
- **Events that weren't over,** such as a planned share sale, are followed up in round 2. So are results and company statements that were saved only from news. The company's own figure then replaces the one from the news.
- **A share price** is compared with the accounts only after a conversion into one currency. So are book value per share, earnings per share and dividends. Without a rate, the result is "Hold", marked as missing information, never 1 to 1.
- **Sources** are short links, made in one place (`app/export/citations.py`) for the PDF, the Word file and the web app. Initials such as ICBC are used only if the evidence uses them.
- **Total net profit** and the part that belongs to shareholders are two figures. A sentence that mixes them is refused.
- **Two columns of prose** on a PDF page are read one after the other. Read straight across, no sentence could be quoted.
- **A line of the liquidity coverage table** is never saved as wholesale funding, because it includes business customers' deposits.
- **Unsupported sentences** are rewritten once, then removed (PRD 7.2). The report says how many were left out.
- **A researcher that only reads** is told halfway to save what it has found. If a figure that the decision turns on is still missing after round 1, round 2 looks for it by name (`key_figures` in `settings.yaml`).
- **A record with a different name**, such as a parent company, never replaces the company the user typed.

## What rule version 6 changed

| Fix | In the code |
|---|---|
| **63** Banks | K7 also reads the latest quarter. A loss there is a Warning, or High with a dividend cut of half or more. One-off gains are left out of K6 and K7, and the reported K6 is shown beside it |
| **64** Rating reviews | A review for downgrade at BBB- or Baa3 is a High event. A rating agency's own page confirms its own action, and nothing else |
| **65** L18 | Operating cash before interest. High only if both of the last two years are below zero |
| **66** Loans repayable on demand | L1, L5, L17 and T3 use the agreed schedule. A second L17 shows what happens if the bank asks for everything, as a Low finding |
| **67** Funds that never close | Not built, because funds aren't in version 1 |

The technical specification changed too: the verdict names (`no_lend_for_now`, `no_lend`, `invest`, `dont_invest`…), `missing_information`, `company_type`, four borrower types, two more share questions (EQ-7 and EQ-8), a finding's `family`, and the figure names. The Decision agent can now lower a finding on L1, but never one on a failed core test.

`tests/test_v6_rules.py` checks these rules against the real cases in the team's [test log](../test_log.md). The inputs for WellChange and Masonglory come from their SEC filings.

**Version 7 isn't built.** The finance reference in this repository is already version 7, with 27 changes (68 to 94). This code still follows version 6. The [list of code changes for version 9](../RULES_V9_CODE_CHANGES.md) also covers version 7. Two of the changes are prepared for:
- **68, stress on a loss:** set `stress.losses_grow` to `true` in `settings.yaml`.
- **69 and 72, changes to T3:** all of T3 is in `_check_cover` and the two short functions above it, in `app/rules/loans.py`.

**Where our numbers differ from the test log,** with the same decision each time:
- **L5 for WellChange** is 0.09x, not 0.20x. We count the lease payments due in 12 months, as A13.1 does for GDS.
- **T3 for WellChange** is 8.9x, not 4.6x. It meets the refinancing exception, so A3.10 leaves out repayments to other lenders.
- **T3 for Masonglory** is 0.84x on the log's figures. With its total equity added, it meets the strong borrower exception, and T3 becomes 19x. The finance reviewers may want to look at this one.

## Known limits

- A live run takes about 10 to 20 minutes, and longer when several run at once. Research differs a little each time, so the wording, the sources and some gaps differ too. The rules, levels and limits don't.
- The checker and the decision agent now use the same model, because two of the four specified models aren't available to this key.
- L7, L12 and L14 often show "Not found" for GDS, because the figures weren't found or don't exist. They are never guessed.
- **Banks:** an annual report often leaves out the bank's own capital requirement and its latest quarter, so K1's level and K7 can be "Not found". Upload the Pillar 3 report and the latest quarterly results. The report lists what is missing.
- **K6 without a cost of equity** is an estimate with a beta of 1, because there is no free source for beta. It never counts as a finding. The interest rates and premiums behind it are in `cost_of_equity_estimate` in `settings.yaml`. Refresh them each month, or enter the cost of equity at intake.
- **Company announcements** are often listed by a script that the app can't run, so it needs web search to find new ones. Without search credits, upload the latest announcements.
- **Web search costs credits.** A full run makes 20 to 30 searches, so about 50 Tavily credits at the default depth. When the plan has none left, a run goes on with stored documents and says so. `search_depth: basic` in `settings.yaml` halves the cost.
- An SEC filing above 80 MB isn't read (`filing_mb`).
- T3 doesn't yet leave out old debt that the new loan repays (A3.10, step 4), because nothing in the intake says how much that is. The result is too strict for a refinancing loan.
- Listed equity needs a share price with its currency, an exchange rate if the accounts are in another one, and either target prices or enough history for the default DCF. Without them the result is "Hold", marked as missing information, or "Sell".

## Choices made where the documents were open

- **Critical questions** are counted by their number in A2.3, so COM-1 and LEN-7 are one question. The technical specification marks COM-4 as critical for every goal, but it isn't for a start-up here, because A2.3 doesn't list it.
- **A missing core ratio** (L16 or L17 can't be calculated) gives "No lend for now". A2.4 has no row for it, so this follows the rule in A2.6.
- **Warnings in K4 and K8** count towards "three families", because the finance reference puts no asterisk on those columns.
- **A missing cost of equity** uses the 8% floor as a labelled estimate, and the result can't be Buy.
- **The verdict line, coverage table and source list** are written by code, so the writer can't change them.
- **Figures in a sentence** are checked by code against the cited evidence before a model reads it.
- **A loan in another currency** than the accounts is converted first, at the peg for HK and US dollars or at a closing rate from the documents. Without a rate, T3 is "not found".
- **Other debt in T3** is repaid once. A repayment list by year is used as it is only if it adds up to all the debt. If not, T3 assumes at least this year's repayment every year until the debt is gone.
- **L18 without interest paid:** if adding it back could turn the figure positive, L18 stays a Warning.
- **Without a loan request,** the plan leaves out LEN-1, LEN-6 and LEN-7 (A2.3), and the headline says "covers the borrower only, not a specific loan".
- **"One Tier A source with nothing against it"** (PRD section 8) is read strictly. If a weaker source contradicts it, the question is "single source" even when the conflict is explained, so confidence is Medium at best.
- **Rules that wait for a reviewer,** such as the latest quarter in K7 (fix 63), say so beside the ratio (`awaiting_confirmation` in `settings.yaml`).
- **Not in version 1:** comparing runs (R13), custom templates (R15), Traditional Chinese reports, later goals and rule version 7.
