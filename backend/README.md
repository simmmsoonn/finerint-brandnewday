# Backend: Goal-Based Due Diligence Agent

A FastAPI server that plans, researches, calculates and writes a cited due diligence report for three goals: lender, listed equity and start-up. The [PRD](../PRD_Goal_Based_Due_Diligence_Agent.md) says what it does, the [technical specification](../TECH_SPEC.md) how the parts fit, and the [finance reference](../due_diligence_agent_finance_reference_1.md) holds every formula. The rules follow **Rule Version 13**, the final version for the submission. PRD 1.13 and the third draft of the technical specification describe this backend as it is built.

> Every verdict is a **draft recommendation. Not advice. A person decides.** The warning levels are **draft levels, not yet reviewed**. Hans and Dixon approved version 13 on 1 January 2027. It isn't signed off by a qualified person. The last test round, on version 12, gave 25 of 30 against a target of 27. That round tested the rules file, not this app, so never present it as the app's accuracy.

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
& $HOME\.venvs\finerint\Scripts\python -m uvicorn app.main:app --port 8000 --timeout-keep-alive 75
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

The link in the email opens `/reset-password` on the web app (`FRONTEND_ORIGIN`).

**What keeps the login safe.** Well-known libraries do the sensitive parts, and the limits are in `config/settings.yaml` under `sign_in_limits`:

- **Passwords** are stored only as Argon2id hashes (`argon2-cffi`). A new one needs 10 characters or more, and `zxcvbn` refuses one that is easy to guess, such as "password123" or the person's own name.
- **Guessing** is slowed down by `limits`, for each email address and for each computer.
- **Google's** signed token is checked by Google's own library (`google-auth`), and works once.
- **The cookie** can't be read by scripts, and holds a random code of 256 bits. The server keeps only its fingerprint. A new password ends every other session.
- **Another website** can't use the cookie: a request that changes something is refused if the browser says it comes from a page that isn't ours.

**Why not Better Auth?** It runs only on a JavaScript server. Here the Python server checks the login, and only then unlocks that person's own encryption key. With Better Auth, a second server would decide who gets in, with a second database for names and email addresses. PRD 7.7 says that these are encrypted, and [its docs](https://www.better-auth.com/docs/reference/security) describe no encryption for them. FastAPI Users, the usual choice for FastAPI, is [in maintenance mode](https://github.com/fastapi-users/fastapi-users).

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

## Look inside a run (internal only)

### Local evaluation logs

Every run writes one file, one JSON object on each line, and each line is saved at once:

`backend/logs/eval/20261231T102655Z_lender_case_aa6c43138775_run_a189c55f9e16.jsonl` (start in UTC, goal, case, run)

| Event | What it holds |
|---|---|
| `run_start`, `run_resume` | The request, uploaded files (names and types only), models, limits and rule version. `run_resume` follows the approval |
| `node_start`, `node_end` | A step of the graph, its counts before and after, the next step and why |
| `agent_start`, `agent_step`, `agent_end` | An agent's role, notes, steps, tokens, and why it ended |
| `thinking` | The model's reasoning, if the platform returns it |
| `llm`, `llm_error` | Agent, model, step, seconds, seconds spent waiting for a free place, the thinking level that was really used (`off`, `low`, `high` or `model default`), room for the answer, tokens (input, output, total, reasoning, cached), a short view of the prompt, the reply and the tools it asked for. An error has its type, status code and message |
| `tool`, `tool_error` | Tool, arguments, seconds, result, and the IDs of the evidence |
| `run_pause`, `run_end` | Status, total time, tokens in total and for each agent, models and thinking levels of each agent, tool calls and refused tool calls by name. The parts before and after the approval are added up |

Chat questions and scanned uploads use models too, so they get a file of their own (`_chat_`, `_upload_`).

```powershell
& $HOME\.venvs\finerint\Scripts\python -m app.observe list
```

```powershell
& $HOME\.venvs\finerint\Scripts\python -m app.observe show
```

- **Nobody but the team sees them.** No route, page or progress event reads these files, and Git ignores the folder.
- **They aren't encrypted,** unlike the database. They hold company names, the answers given at the start and short pieces of public pages. **Text from uploaded files, pictures and keys is never written.** Deleting a case deletes its logs.
- **On a server that others use,** set `EVAL_LOG_ENABLED=false`, or keep the folder on an encrypted disk.
- `EVAL_LOG_FULL=true` keeps whole prompts and results. Files then get large.

### Langfuse

Langfuse shows the same runs on a website: steps, agents, model calls and tool calls inside each other, with times, errors and tokens.

1. Sign up at the region you want. **Japan is closest to Hong Kong:** <https://jp.cloud.langfuse.com>. Others are the EU (<https://cloud.langfuse.com>) and the US (<https://us.cloud.langfuse.com>). An account belongs to one region only.
2. Make an organisation and a project, then open **Settings**, **API Keys**, and create a key. The secret key is shown once. **The public key is the project ID,** the part after `/project/` in the address of your project. Older accounts have a `pk-lf-...` key instead.
3. Put them into `backend/.env`:

   ```
   LANGFUSE_ENABLED=true
   LANGFUSE_PUBLIC_KEY=your-project-id
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_BASE_URL=https://jp.cloud.langfuse.com
   ```

4. Install the package, then check the keys. This sends one small test trace:

   ```powershell
   & $HOME\.venvs\finerint\Scripts\python -m pip install -r requirements.txt
   ```

   ```powershell
   & $HOME\.venvs\finerint\Scripts\python -m app.observe check
   ```

5. Restart the server and run a case. In Langfuse, **Tracing** has one trace for each run, and **Sessions** groups them by case.

- **By default only names, times, tokens and error types leave this computer.** `LANGFUSE_SEND_CONTENT=true` also sends short pieces of prompts, answers and tool results. Text from uploaded files is never sent.
- **Without keys, or with `LANGFUSE_ENABLED=false`,** the server says so once and runs work as before. A Langfuse failure never stops a run.
- **Costs** stay empty until you add a price for each model under **Settings**, **Models**, because Langfuse doesn't know SCNet's prices.
- The agents call the model platform directly, not through LangChain. So the traces are made in `app/observe`, at the two places that every model call and every tool call goes through, and not with Langfuse's LangGraph handler, which would show the steps without tokens.

## Where things are

| Folder | What it holds |
|---|---|
| `config` | `settings.yaml` has every threshold, limit and model name. `figures.yaml` lists the figure names, `events.yaml` the warning events, `checklists` the questions |
| `app/data` | Encryption, the owner database, logins and sessions, the document reader, search and guarded web access |
| `app/rules` | The calculators and the decision table. Exact decimals, no AI |
| `app/tools` | The 21 tools, and which agent gets which |
| `app/agents` | The model client, the prompts, each agent's step and the LangGraph run order |
| `app/api`, `app/export` | The routes, live progress, and PDF and Word export |
| `app/observe` | Internal evaluation logs and Langfuse traces. Users never see them |

## How a run goes

1. `POST /api/cases`, then upload any files, then `POST /api/cases/{id}/runs`. For listed shares, the user gives the share price with its date: the app never collects prices.
2. Follow `GET /api/cases/{id}/progress`. Code already fetches the company's newest reports in this step. At `awaiting_approval`, `GET /needs` lists what is crucial and still missing: a report, the share price, or a file of the wrong kind (`PATCH /documents/{id}` corrects it). The user adds it or goes on without it, and the report then says so at the top. Then confirm the company with `PUT /plan` and call `POST /plan/approve`.
3. At `finished`, read `GET /report` and download `GET /export`. There is nothing to confirm.
4. Optional: `GET /update` lists what is still missing, and `POST /update` works the report out again with those answers and any new files. It keeps the stored facts and doesn't search the web, so it takes about 3 minutes instead of 15. What a person types is Tier D and shown as "not checked".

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

### How much each step thinks

Set in `config/settings.yaml`: `model_options` for a role, and `agent_options` for one agent. Tested on 2 January 2027 with 30 sentences that held small mistakes, three pages of accounts, 12 gap questions and ten runs of the financial researcher.

| Steps | Before | Now | Why |
|---|---|---|---|
| Planning, handing out questions, legal and business research, reading scans, chat | low | low | Finding and copying. Code checks every quote and number |
| Financial researcher, goal specialist, quick update | low | **high** | At low it once saved operating profit as EBITDA, and borrowings without notes as all debt. At high it didn't |
| Comparing sources, events, passages, gaps, citations | low | **high** | These decide what the report may say |
| Decision | the model's own (high) | **high** | The same, but now written down |
| Report writing | low | **high** | It costs no time, see below |
| Any of them after running out of room | off | rare | Answers now have room for 32,000 tokens instead of 16,000 |

- **Qwen** thinks alike at low and medium, and about 40% more at high.
- **DeepSeek** thinks the same at every level on this platform. Its maker says that low stays low and that medium means high, so the level is set to what we want if the platform starts to follow it.
- **Thinking off** made both models miss things that they otherwise got right, so no step has it off.
- **Steps mattered more than the level.** Every test run of the financial researcher used up its 24 steps with time left, so it now has 32.

## Safeguards added after live runs

Real models on real filings made mistakes that no offline test had shown. Code now handles each of them:

- **Debt** is added up from its parts and checked against the company's stated totals. A line for "borrowings" alone can't hide leases or bonds, and the part of a long loan that is due this year is never counted twice.
- **Standard figures** that the researchers missed are filled in from the company's XBRL data at the SEC, each with its page and quote.
- **A company that doesn't file with the SEC** has its reports on its own website. Intake finds that site by the company's name and shows it on the approval screen. If the web search finds none or has no credits left, Wikidata is asked by stock code or LEI, and usual addresses such as `ir.` are tried. Before the first research round, code stores the newest annual, interim and quarterly reports from it (`app/tools/own_site.py`) and reads the standard lines of the statements (`app/tools/statements.py`). A statement counts only if its heading, currency, scale and both dates are clear, and if it adds up. A file that the company's own site forwards or links to counts as the company's own.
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
- **Totals that a company doesn't print,** such as the change in working capital or depreciation with amortisation, are added up by code from every row of the note. Nothing is saved unless all rows together give the printed cash from operations.
- **Two figures on one page** never count as a contradiction. They are rows of one table, such as two segments.
- **A ratio of another company** counts only if it rests on past earnings. The label of the number itself decides, not a "Fwd P/E" beside it.
- **A long list of questions** is shared by two researchers of the same kind in round 1. What one of them saved is checked while the others still work.
- **A decimal comma** ("0,75") is read as a decimal point.
- **A record with a different name**, such as a parent company, never replaces the company the user typed.

## What rule version 13 changed

| Change | In the code |
|---|---|
| **141** A trend compares the same kinds of debt | `same_debt_parts` in `rules/lender.py`. Bonds that the accounts show as new still count as a rise |
| **142** Part-year figures only if they are complete | `_last_twelve_months` in `rules/figures.py` takes the newest complete period. Newer figures stand beside the ratios (`rules/changes.py`), with L8 and L9 at the date of a newer balance sheet. A new loss or negative free cash flow is a listed risk |
| **143** The share price comes from the user | `rules/prices.py`, and `check_price` in `api/cases.py`. The report shows what the whole company is worth at that price |
| **144** Crucial documents are asked for once | `agents/crucial.py`, `GET /needs` |
| **145** Two earlier years of a smaller borrower's accounts | Asked for with the accounts |
| **147** What the return means after 1, 2 and 3 years | `yearly_tables` in `rules/equity.py`. Display only |

## What rule version 12 changed

All 74 changes of the [finance team's list](../RULES_CODE_CHANGES.md) are built. The main ones:

| Area | What the code does now |
|---|---|
| **Second runs** | If a loan fails its core test or T3, it is tested again without money owed to its owners, as trade loans if the papers don't say, or with cash dividends from associates and joint ventures. The best result is then "Lend with conditions". Both sets of figures are shown |
| **T3** | Tests every whole number of years that T1 and T2 allow, counts lease payments, and lets a bank line cost interest and end |
| **Stress test** | A loss gets bigger, and the rate rise applies to all borrowings except leases |
| **No debt, no profit** | A business without interest that loses cash is High, and counts as below 1.00x |
| **EBITDA** | One-off gains come out, impairments go back in, and US rent is counted once |
| **One loss counts once** | One loss that makes several families High counts as one High, within limits |
| **Shares** | A value supports a Buy only if it beats the price by more than 5% after costs. Peers count at the lower value. A second look comes before a Sell for companies that are still building and for life insurers. A 12-month target price is shown, and never changes the decision |
| **Banks** | Uninsured deposits count towards three Warnings. Mainland banks have a 5% legal minimum. Smaller banks use their own liquidity ratios |
| **Events** | Fines, investigations, waivers and renewals have their own codes. Code applies the size test for fines and the test for ended waivers |
| **Sector levels** | Decide only if a stored document shows the sector case |
| **The report** | "Analysis result:" stands before the decision, and each page ends with a short note. "With conditions" always names a condition with a figure and a date |

- **`tests/test_v12_rules.py`** checks every example of the finance team's list, and each change by its number. `tests/test_v6_rules.py` keeps the real cases of the [test log](../test_log.md).
- **Loosening rules need proof.** If a figure that they rest on isn't found, such as the money paid into joint ventures, the stricter first result stands.
- **Choices of ours,** where the rules left something open: L13 and L16 also use EBITDA after rent under US rules. If the accounts don't say whether a one-off gain sits inside operating profit, it is taken out. If they don't say whether an owner's loan is inside the debt, it is added.
- **Known limits of version 12** aren't fixed in code, as the finance team asked: a fee from one related company counts as normal profit, and profit stuck in stock and unpaid bills passes the lending ratios.

**Where our numbers differ from the test log,** with the same decision each time:
- **L5 for WellChange** is 0.09x, not 0.20x. We count the lease payments due in 12 months.
- **T3 for WellChange** is higher than in the log. It meets the refinancing exception, so A3.10 leaves out repayments to other lenders.
- **L5 and L17 for GDS** are 3.92x and 2.13x, not the 3.81x and 2.10x that A13.1 still shows. GDS reports under US rules, where rent is already taken off EBITDA, so A3.3 leaves its operating leases out of the debt due. No level changes. Dixon and Hans should correct A13.1.
- **T3 for Masonglory** is 0.84x on the log's figures. With its total equity added, it meets the strong borrower exception, and T3 becomes 19x. The finance reviewers may want to look at this one.

## Known limits

- A live run takes about 10 to 20 minutes, and longer when several run at once. Research differs a little each time, so the wording, the sources and some gaps differ too. The rules, levels and limits don't.
- The checker and the decision agent now use the same model, because two of the four specified models aren't available to this key.
- L7, L12 and L14 often show "Not found" for GDS, because the figures weren't found or don't exist. They are never guessed.
- **Banks:** an annual report often leaves out the bank's own capital requirement and its latest quarter, so K1's level and K7 can be "Not found". Upload the Pillar 3 report and the latest quarterly results. The report lists what is missing.
- **K6 without a cost of equity** is an estimate with a beta of 1, because there is no free source for beta. It never counts as a finding. The interest rates and premiums behind it are in `cost_of_equity_estimate` in `settings.yaml`. Refresh them each month, or enter the cost of equity at intake.
- **Company announcements** are often listed by a script that the app can't run, so it needs web search to find new ones. Without search credits, upload the latest announcements.
- **Web search costs credits.** A full run makes 20 to 30 searches, so about 50 Tavily credits at the default depth. When the plan has none left, a run goes on with stored documents and says so. `search_depth: basic` in `settings.yaml` halves the cost.
- A report above 80 MB isn't read (`filing_mb`).
- **A company's website isn't always found.** It isn't when the address looks nothing like the name, or when the site refuses automatic visitors. Upload the annual and interim report then. The statement reader knows English statements with two columns.
- **With a cut-off date in the past,** a PDF without a publication date is dated by the file itself. It is refused if that is after the cut-off date or in the week before it.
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
- **Rules that wait for a reviewer** can say so beside the ratio (`awaiting_confirmation` in `settings.yaml`). None does at the moment.
- **Not in version 1:** comparing runs (R13), custom templates (R15), Traditional Chinese reports and later goals.

## The report: content and design

Content and design are separate, as `OUTPUT_FORMAT_FIXES.md` asks.

- **What each type must show** is in `config/report_formats.yaml`: the sections, the facts and ratios each may use, the most points, the tables and the charts. The finance rules win if the two disagree.
- **Code fills every table, chart and cover number** (`app/export/record.py`, `app/rules/results.py`). The writer agent only explains them. Every other saved fact is in the appendix.
- **One record for each report.** It is saved once. The web page, the PDF and the Word file are drawn from the same sheets, so they have the same words, figures and order.
- **Designs** are in `app/export/designs.py` and `covers.py`, and `frontend/src/styles/designs.css` draws the same ones in the editor. A design never runs an agent and never changes a word.

| Address | What it does |
|---|---|
| `GET /api/cases/{id}/report/document/pdf?design=nightline`, or `/docx` | The report, with the person's own edits, in that design |
| `GET /api/cases/{id}/report?version=1`, also on `/report/document`, `/pdf` and `/docx` | An older version, as it was. It is saved whole just before an update or a new run. `versions` in the report lists them. Only the newest can be edited |

## The stock code

The New case screen finds a company in two steps (`app/tools/companies.py`):

1. **While the name is typed**, `GET /api/companies/suggest` offers listed companies, in a few milliseconds. They come from our own checked list and from OpenFIGI's list of every company listed in Hong Kong, about 2,900. No outside service is asked.
2. **When one is chosen**, `GET /api/companies/confirm` asks OpenFIGI for its stock code, and at the same time GLEIF for its official name and the SEC for its number.

OpenFIGI's list is read in the background once a week, slowly, and kept in `var/hong_kong_companies.json`. A new computer starts with the copy in `config/hk_companies.json`, so suggestions work at once. To renew that copy, replace it with the kept file. Companies that aren't listed are only in the public records. `GET /api/companies/lookup` searches those, which can take 8 seconds: for a typed stock code, for a start-up, if the list has nothing, or if the person asks.

The stock code comes from the first of these that has it:

1. **Our own checked list** of large companies, `config/hk_listed.yaml`.
2. **The company's SEC filing.**
3. **OpenFIGI** (`app/tools/openfigi.py`), a free service of Bloomberg that is open to automated use. Put `OPENFIGI_API_KEY` in `backend/.env`: https://www.openfigi.com/user/signup. It also works without a key, with 5 name searches a minute instead of 20.

OpenFIGI shortens names and doesn't promise that they are right. So its code is only added to a company with the same name, never to a subsidiary, and the person confirms the company. Only the typed name or code is sent. HKEX's own sites are never read.

## The share price

The app fills in the share price by itself, with its date and source. The person can always change it.

1. **Yahoo Finance first**, at one address and without a key. While shares are being traded it is the price so far, otherwise the last closing price. For an older date it is the closing price on or before that date.
2. **Marketstack is the backup**, if Yahoo doesn't answer or changed its old prices after a share split. Put `MARKETSTACK_API_KEY` in `backend/.env`: https://marketstack.com/signup/free, 100 requests a month, for non-commercial use.
3. **If both fail,** the person types the price.

Yahoo's terms forbid automated collection, and nobody promises that this address keeps working. The project owner decided to use it on 1 January 2027. To stop, empty `yahoo_url` in `config/settings.yaml`. Agents still can't open Yahoo Finance or StockAnalysis.
