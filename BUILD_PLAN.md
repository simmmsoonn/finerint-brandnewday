# Build Plan

**Deadline: 3 January 2027 · Two people · Follows [PRD](PRD_Goal_Based_Due_Diligence_Agent.md) version 1.12 and finance rule version 7**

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
|**0.3**|Send a test call to all four models: a tool call, a structured answer and a scanned page|Agents|S|0.2|A pass or fail is recorded for each model||[ ]|
|**0.4**|Read the [technical specification](TECH_SPEC.md) together, change what you disagree with, then turn its formats into `backend/app/schemas` and one sample case|All|M|0.1|You both agree, and the formats and sample case are saved in GitHub||[ ]|
|**0.5**|Read the submission rules below. Ask the organiser for the deadline hour and the video length, which the handbook doesn't give|All|S|None|The question is sent, and a safe assumption is written here until the answer comes: a midday deadline and a short video||[ ]|
|**0.7**|**Register the team today** with the online form. The application number can take five working days, and the submission email needs it|All|S|None|The form is sent, and the organiser has been asked how to submit if the number doesn't arrive in time||[ ]|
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

**Ask the organiser on 30 or 31 December** how to submit without the number. Five working days from 30 December ends on 7 January, after the deadline, and 1 to 3 January aren't working days.

## Step 1. Foundation (30 December)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**1.1**|Settings file: warning levels, verdict rules, model names and limits from the finance reference|Rules|M|0.4|Every version 1 level (L, T, E, S, M) is in one file. K and N can wait if banks and insurers are left out (TECH_SPEC 11)||[ ]|
|**1.2**|SQLite database with the tables in PRD 7.7, and our own encryption|Data|L|0.4|A fact without a page and quote is refused. Known text can't be found in the database file. Another key and changed data are refused||[ ]|
|**1.3**|Lender ratios L1 to L19, loan checks T1 to T4, the stress test and the covenant check (TECH_SPEC 7, finance reference A2.2 and A3.10). Version 7 changed T3, the stress test and other rules: see the [list of code changes](RULES_V7_CODE_CHANGES.md)|Rules|L|1.1|Results match A13.1 and the loan example in A3.10. L1, L5, L13, L16 and L17 in the base case match A13.7. The real loan limits in A13.4 replace our default levels||[ ]|
|**1.4**|Severity, confidence, event levels and best verdict allowed (A2.2 to A2.5), and the owner's guarantee condition for SMEs (A3.11)|Rules|M|1.3|GDS gives "Lend with conditions", CLP gives "Lend with conditions" and New World gives "No lend" (A13.7)||[ ]|
|**1.5**|Document reader for PDF, Word, Excel, PowerPoint and SEC EDGAR's HTML filings, with page numbers and scanned pages|Data|L|0.6, 1.2|A GDS filing is stored page by page. English and Chinese search work, and the index is never saved to disk||[ ]|
|**1.6**|One shared way to call the models, with a retry and a log|Agents|S|0.3, 1.2|All four models work through it and each call is logged||[ ]|
|**1.7**|Tools: `search_documents`, `read_page`, `save_fact`, `report_gap`|Data|M|1.5|`save_fact` refuses a quote that isn't on the page, and a document newer than the cut-off date||[ ]|
|**1.8**|Web app screens with sample data: new case, plan, progress, report and review|App|L|0.4|You can click through all five screens||[ ]|

**Checkpoint 1:** a GDS filing is in the database, and the calculator gives the A13.1 results.

## Step 2. One full lender run (31 December)

Build a simple straight line first: one researcher, no supervisor.

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**2.1**|Financial researcher|Agents|M|1.6, 1.7|It saves the GDS figures in A13.1 with correct pages||[ ]|
|**2.2**|SEC tools: `edgar_search`, `edgar_figures`|Data|M|0.2, 1.7|The GDS filing is found and stored without an upload||[ ]|
|**2.3**|Cross-checker, with `list_facts`, `compare_facts`, `log_conflict` and `set_question_status`|Agents|L|2.1|The GDS rounding difference is not reported as a conflict||[ ]|
|**2.4**|Decision agent, with the limits in PRD 7.3 and TECH_SPEC 7.6|Agents|M|1.4, 2.1|It runs three times and can't go above the best verdict allowed||[ ]|
|**2.5**|Report writer|Agents|M|2.4|Every factual sentence has a fact ID||[ ]|
|**2.6**|Citation checker|Agents|S|2.5|A sentence made wrong on purpose is caught||[ ]|
|**2.7**|Join steps 2.1 to 2.6 into one run that reports its progress|Agents|M|2.3, 2.6|One command goes from documents to a finished report||[ ]|
|**2.8**|Connect the new case, upload and progress screens to the server|App|M|1.8, 2.7|A run can be started and watched in the browser||[ ]|
|**2.9**|Connect the report screen. Clicking a citation opens the exact page|App|M|1.8, 2.7|Verdict, ratios, conflicts, gaps and sources all show||[ ]|

**Checkpoint 2:** a complete GDS lender report, made in the browser from start to finish. **Don't start Step 3 until this works.** It is already enough for a basic video.

## Step 3. All three goals (1 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**3.1**|Intake agent, Hong Kong check and plan approval|Agents|M|2.7|A company outside Hong Kong is declined. Research waits for approval||[ ]|
|**3.2**|Supervisor, with up to four researchers at once and the limits in PRD 7.5|Agents|L|2.7|A gap triggers a second search, and the run stops at its limits||[ ]|
|**3.3**|Web tools: `web_search`, `fetch_page`|Data|M|0.2, 1.7|HKEX sites and listed mirror sites are blocked, also after a redirect. News is saved as a short extract and link||[ ]|
|**3.4**|Legal researcher, and business and news researcher|Agents|M|3.2, 3.3|Both save facts with sources for GDS||[ ]|
|**3.5**|Equity ratios E1 to E9, valuation and expected return|Rules|M|1.4|Results match the GDS equity figures in A13.1 and the Tencent value of HK$326 in A13.8. A missing share price gives "Hold", marked as missing information||[ ]|
|**3.6**|Equity goal: checklist and goal specialist|Agents|M|3.2, 3.5|GDS gives a different report from the lender goal, using the same facts||[ ]|
|**3.7**|Start-up ratios S1 to S9 and M1 to M4, and claim labels|Rules|S|1.4|Missing inputs give "not found", never a guess||[ ]|
|**3.8**|Start-up goal: checklist, goal specialist and `save_claim`|Agents|M|3.2, 3.7|Prenetics claims are sorted as in PRD B5, using 2021 documents only. The report mentions nothing from after December 2021||[ ]|
|**3.9**|Review screen: accept, edit, reject and override. Export to PDF and Word|App|L|2.9|Export says "draft" until a person has reviewed it||[ ]|
|**3.10**|Test the hard cases: Evergrande, the GDS rounding difference, and a file with hidden instructions|All|M|3.2|Evergrande is flagged, rounding is not, and the hidden instructions are ignored||[ ]|

**Checkpoint 3:** one full run for each goal. **No new features after this.**

## Step 4. Fix and record (2 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**4.1**|Run all demo cases again and fix what breaks|All|L|3.6, 3.8, 3.9, 3.10|Each case finishes twice in a row||[ ]|
|**4.2**|Check every figure shown in the video and the proposal against the filing, including the Prenetics table|Rules|M|4.1|Each figure is ticked against its page||[ ]|
|**4.3**|Login and owner-only access. **First to cut**|App|L|4.1|A second user can't see the first user's case||[ ]|
|**4.4**|Write the video script: problem, two goals on one company, a contradiction, a gap, human review|All|S|0.5|It fits the allowed length||[ ]|
|**4.5**|Record and edit the video using real runs|App|M|4.2, 4.4|Both of you have watched it from start to finish||[ ]|
|**4.6**|**Make the project proposal in PPT format,** with the four parts listed under Submission rules|All|M|0.5|All four parts are covered, and every figure is ticked in 4.2||[ ]|

## Step 5. Submit (3 January)

|ID|Task|Track|Size|Needs|Done when|Owner|Done|
|---|---|---|---|---|---|---|---|
|**5.1**|Write the README: what it does, how to run it and its limits|App|S|4.1|The other person can run it from the README alone||[ ]|
|**5.2**|Check that no keys or private files are in GitHub|Data|S|4.1|Nothing found, including in older versions||[ ]|
|**5.3**|Email the PPT and the video with the application number in the subject, then open the sent files to check them|All|S|0.5, 0.7, 4.5, 4.6, 5.1, 5.2|Sent with the application number, or in the way the organiser said to submit without it||[ ]|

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
