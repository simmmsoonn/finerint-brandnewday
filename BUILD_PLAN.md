# Build Plan

**Deadline: 3 January 2027 · Two people · Follows [PRD](PRD_Goal_Based_Due_Diligence_Agent.md) version 1.13. The backend follows finance rule version 6**

> **Where we are, 30 December 2026.** The backend is built for all three goals. **The web app isn't started, and it is the next big task.** A tick means the backend part is built and its automatic tests pass. Tasks with a screen stay open.

### Start here: the web app

1. **Run the server** with the [backend README](backend/README.md). You need your own `backend/.env`, with the same `GOOGLE_CLIENT_ID` as the team. Ask for the keys privately, never through GitHub.
2. **Open** <http://localhost:8000/docs>. It lists every request, and you can try them there.
3. **Read** sections 3 and 4 of the [technical specification](TECH_SPEC.md): the run stages, and what each screen calls.
4. **Change the design first.** The backend has one step for the user: approving the company and the plan. Remove the screens "When a person must decide" and "Review and finish". The table [Changes the web app design needs](TECH_SPEC.md#changes-the-web-app-design-needs) goes through all eight screens.
5. **Build in this order:** login, new case (1.8), plan approval, progress (2.8), then the final report with citations and export (2.9, 3.9).

**The user's path:** sign in with Google or a password → `POST /cases` → upload files → `POST /runs` → approve at `awaiting_approval` → watch `/progress` → at `finished`, read `/report` → `/export`.

**Work without waiting for a run:** a real run takes 10 to 20 minutes and uses search credits. Save one answer of `GET /report` as sample data and build the report screen on that.

**Search credits:** one run uses about 50 of the 1,000 a month. Use your own Tavily key, so test runs don't use up the ones for the demo.

**Read first:** the [technical specification](TECH_SPEC.md) has the data formats, requests, figure names and agent inputs that these tasks use.

## How to use this plan

1. Write a name in every **Owner** cell.
2. Work from top to bottom. Start a task only when everything under **Needs** is done.
3. Tick a task only when its **Done when** is true.
4. Stop at every checkpoint and test together before moving on.

**Size:** S = small, M = medium, L = large. Use it to balance the split.

**Tracks:** each task belongs to one of four tracks, with its own folder. Giving a whole track to one person keeps you out of each other's files.

|Track|Covers|Folder|
|---|---|---|
|**Data**|Database, document reader, search and SEC tools|`backend/app/data`, `backend/app/tools`|
|**Rules**|Settings, ratios, stress test, verdict limits|`backend/config`, `backend/app/rules`|
|**Agents**|Model calls, the seven agents, the run order|`backend/app/agents`|
|**App**|Web screens, export, login|`frontend`, `backend/app/api`, `backend/app/export`|

**Technology:** Python with FastAPI for the server, LangGraph for the agents, SQLite for storage with encryption done in our own code, and React for the web app.

## Step 0. Set up together (30 December, first thing)

Do these before splitting up. Everything else depends on them.

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**0.1**|Make the GitHub repository private. **It is public today,** and only its owner can change that. Block keys, databases and client files from being uploaded|App|S|None|Both can push and pull||[ ]|
|**0.2**|Get the search key and choose the SEC contact email. Each person puts the keys in their own local file|Data|S|None|Keys are on both computers and not in GitHub||[ ]|
|**0.3**|Send a test call to all four models: a tool call, a structured answer and a scanned page|Agents|S|0.2|A pass or fail is recorded for each model||[x]|
|**0.4**|Read the [technical specification](TECH_SPEC.md) together, change what you disagree with, then turn its formats into `backend/app/schemas` and one sample case|All|M|0.1|You both agree, and the formats and sample case are saved in GitHub||[x]|
|**0.5**|Read the submission rules below. Ask the organiser for the deadline hour and the video length, which the handbook doesn't give|All|S|None|Both answers are written in this file||[ ]|
|**0.7**|**Register the team today** with the online form. The application number can take five working days, and the submission email needs it|All|S|None|The confirmation email has arrived||[ ]|
|**0.6**|Collect the documents: GDS 2025 report and results, Evergrande 2019 and 2020 reports, Prenetics 2021 decks and later results|Data|M|None|All files are in a shared folder, none from HKEX sites||[ ]|

**Step 0.4 matters most.** Once the formats are fixed, one person can build screens with sample data while the other builds the agents.

### Submission rules

From the Participant Handbook, section 5. **Deadline: 3 January 2027.**

|Item|Rule|
|---|---|
|**Register**|Online form: <https://shorturl.at/8kt2m>. The application number comes by email within five working days|
|**Send to**|aiagent_contest@cyberport.hk, with the subject "[Application Number] - AI Agent Challenge Proposal Submission"|
|**Must include**|A **project proposal in PPT format**, and a **demo video**. An online link is accepted|
|**Proposal content**|1. Name, overview, team and roles. 2. Problem, target customers, user journey and scenarios. 3. Architecture, workflow, tools, interaction design and what is new. 4. Expected value, measurable results and next steps|
|**Optional**|Link to a working agent, past projects, a list of models, data, code and tools used, and the code repository|
|**Not stated**|The deadline hour, the time zone and the video length|

If the number hasn't arrived by 3 January, ask the organiser how to submit without it.

## Step 1. Foundation (30 December)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**1.1**|Settings file: warning levels, verdict rules, model names and limits from the finance reference|Rules|M|0.4|Every version 1 level (L, T, E, S, K, N, M) is in one file||[x]|
|**1.2**|SQLite database with the tables in PRD 7.7, and our own encryption|Data|L|0.4|A fact without a page and quote is refused. Known text can't be found in the database file. Another key and changed data are refused||[x]|
|**1.3**|Lender ratios L1 to L18, loan checks T1 to T4, the stress test and the covenant check (TECH_SPEC 7, finance reference A2.2 and A3.10). Keep T3 and the stress test easy to edit (A14, items 68 and 72)|Rules|L|1.1|Results match A13.1, A13.7 and the loan example in A3.10. The real loan limits in A13.4 replace our default levels||[x]|
|**1.4**|Severity, confidence and best verdict allowed (A2.2 to A2.4)|Rules|M|1.3|GDS gives "Lend with conditions", CLP gives "Lend with conditions" and New World gives "No lend" (A13.7)||[x]|
|**1.5**|Document reader for PDF, Word, Excel and PowerPoint, with page numbers and scanned pages|Data|L|1.2|A GDS filing is stored page by page. English and Chinese search work, and the index is never saved to disk||[x]|
|**1.6**|One shared way to call the models, with a retry and a log|Agents|S|0.3, 1.2|All four models work through it and each call is logged||[x]|
|**1.7**|Tools: `search_documents`, `read_page`, `save_fact`, `report_gap`|Data|M|1.5|`save_fact` refuses a quote that isn't on the page, and a document newer than the cut-off date||[x]|
|**1.8**|Web app screens with sample data: login, my cases, new case, plan, progress, report and source page|App|L|0.4|You can click through all of them||[ ]|

**Checkpoint 1:** a GDS filing is in the database, and the calculator gives the A13.1 results.

## Step 2. One full lender run (31 December)

Build a simple straight line first: one researcher, no supervisor.

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**2.1**|Financial researcher|Agents|M|1.6, 1.7|It saves the GDS figures in A13.1 with correct pages||[x]|
|**2.2**|SEC tools: `edgar_search`, `edgar_figures`|Data|M|0.2, 1.7|The GDS filing is found and stored without an upload||[x]|
|**2.3**|Cross-checker, with `list_facts`, `compare_facts`, `log_conflict` and `set_question_status`|Agents|L|2.1|The GDS rounding difference is not reported as a conflict||[x]|
|**2.4**|Decision agent, with the limits in PRD 7.3 and TECH_SPEC 7.6|Agents|M|1.4, 2.1|It runs three times and can't go above the best verdict allowed||[x]|
|**2.5**|Report writer|Agents|M|2.4|Every factual sentence has a fact ID||[x]|
|**2.6**|Citation checker|Agents|S|2.5|A sentence made wrong on purpose is caught||[x]|
|**2.7**|Join steps 2.1 to 2.6 into one run that reports its progress|Agents|M|2.3, 2.6|One command goes from documents to a finished report||[x]|
|**2.8**|Connect the new case, upload and progress screens to the server. **Requests and live progress are ready. Still to do: the screens**|App|M|1.8, 2.7|A run can be started and watched in the browser||[ ]|
|**2.9**|Connect the report screen. Clicking a citation opens the exact page. **The report request and the page request are ready. Still to do: the screen**|App|M|1.8, 2.7|Verdict, ratios, conflicts, gaps and sources all show||[ ]|

**Checkpoint 2:** a complete GDS lender report, made in the browser from start to finish. **Don't start Step 3 until this works.** It is already enough for a basic video.

## Step 3. All three goals (1 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**3.1**|Intake agent, Hong Kong check and plan approval|Agents|M|2.7|A company outside Hong Kong is declined. Research waits for approval||[x]|
|**3.2**|Supervisor, with up to four researchers at once and the limits in PRD 7.5|Agents|L|2.7|A gap triggers a second search, and the run stops at its limits||[x]|
|**3.3**|Web tools: `web_search`, `fetch_page`|Data|M|0.2, 1.7|HKEX sites are blocked. News is saved as a short extract and link||[x]|
|**3.4**|Legal researcher, and business and news researcher|Agents|M|3.2, 3.3|Both save facts with sources for GDS||[x]|
|**3.5**|Equity ratios E1 to E9, valuation and expected return|Rules|M|1.4|Results match the GDS equity figures in A13.1 and the Tencent value of HK$326 in A13.8. A missing share price gives "Hold", marked as missing information||[x]|
|**3.6**|Equity goal: checklist and goal specialist. **Backend built. Still to do: compare a live GDS equity run with the lender report**|Agents|M|3.2, 3.5|GDS gives a different report from the lender goal, using the same facts||[ ]|
|**3.7**|Start-up ratios S1 to S8 and M1 to M4, and claim labels|Rules|S|1.4|Missing inputs give "not found", never a guess||[x]|
|**3.8**|Start-up goal: checklist, goal specialist and `save_claim`. **Backend built. Still to do: check a live Prenetics run against B5**|Agents|M|3.2, 3.7|Prenetics claims are sorted as in PRD B5, using 2021 documents only. The report mentions nothing from after December 2021||[ ]|
|**3.9**|Export to PDF and Word from the final report. **Server side built. Still to do: the buttons**|App|S|2.9|Both files open, and every page says that no person reviewed the report||[ ]|
|**3.10**|Test the hard cases: Evergrande, the GDS rounding difference, and a file with hidden instructions. **Rounding and hidden instructions are covered by tests. Still to do: Evergrande**|All|M|3.2|Evergrande is flagged, rounding is not, and the hidden instructions are ignored||[ ]|

**Checkpoint 3:** one full run for each goal. **No new features after this.**

## Step 4. Fix and record (2 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**4.1**|Run all demo cases again and fix what breaks|All|L|3.6, 3.8, 3.9, 3.10|Each case finishes twice in a row||[ ]|
|**4.2**|Check every figure shown in the video against the filing, including the Prenetics table|Rules|M|4.1|Each figure is ticked against its page||[ ]|
|**4.3**|Login and owner-only access. **First to cut**. **Server side built. Still to do: the login, create account and new password screens**|App|L|4.1|A second user can't see the first user's case||[ ]|
|**4.4**|Write the video script: problem, two goals on one company, a contradiction, a gap, the final report|All|S|0.5|It fits the allowed length||[ ]|
|**4.5**|Record and edit the video using real runs|App|M|4.2, 4.4|Both of you have watched it from start to finish||[ ]|
|**4.6**|**Make the project proposal in PPT format,** with the four parts listed under Submission rules|All|M|0.5|All four parts are covered, and every figure matches the filing||[ ]|

## Step 5. Submit (3 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**5.1**|Write the README: what it does, how to run it and its limits|App|S|4.1|The other person can run it from the README alone||[x]|
|**5.2**|Check that no keys or private files are in GitHub|Data|S|4.1|Nothing found, including in older versions||[ ]|
|**5.3**|Email the PPT and the video with the application number in the subject, then open the sent files to check them|All|S|0.5, 0.7, 4.5, 4.6, 5.1, 5.2|Confirmation received||[ ]|

## If you fall behind

Cut in this order:

1. Login and owner-only access (4.3). Use one test user and public documents only.
2. Word export (part of 3.9). Keep PDF.
3. Business and news researcher (part of 3.4). The report shows news as a gap.
4. Depth of the equity and start-up checklists (3.6, 3.8). Keep one good run of each.

**Never cut:** source checks on facts, verdict limits, the citation checker, or the "draft levels, not yet reviewed" label.

## Working together

- **One branch per task**, named after its ID, such as `2.3-cross-checker`. The other person checks it before it is merged.
- **Changing a shared format (0.4)** needs both people to agree first.
- **Meet twice a day:** in the morning to choose tasks, and at each checkpoint to test.
- **Never share keys** in GitHub, chat or the video.
