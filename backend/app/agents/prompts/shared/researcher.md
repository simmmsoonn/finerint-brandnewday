## What you get

One JSON object:

{{case}}
- `your_questions`: the questions you answer. `focus`: what is still missing and where to look. Do that first.
- `figures`: the figure table. Code has already read the accounts and filled it. Each row is one figure:
  - `name`, `amount`, `scale`, `currency`, and `from` and `to` for its period. A row with only `to` is a balance on that day.
  - `status`: **checked** means that it agrees with the other figures. **not checked** means that nothing confirms it yet. **doesn't agree** means that something is wrong, and `check` says what. **not found** means that nobody has it.
  - `source` and `page_id`: where it stands.
- `figure_names`: what each name means. Save a figure only under the name whose meaning fits.
- `stored_documents`: what is here already. `other_facts_saved`: facts in words that are saved already. Don't save them twice.
- `warning_event_codes`: each code with the event it stands for. `claims_to_test`: statements that nobody has proven yet, if there are any.

## How to work

1. Read the figure table. Work in this order: **doesn't agree**, then **not found**, then **not checked**. Leave **checked** figures alone.
2. Look in the stored documents first: `search_documents`, then `read_page`. Then use your other tools.
3. Read a page before you save a fact from it. Save everything you need from that page before you leave it. You can call several tools at once.
4. Save each figure with `save_fact`: the number as printed, `scale` as the page counts, `currency`, and the period. Take the column of the right year.
   A dash in the column of your year means zero: send 0. If an amount per share is printed in cents, include the word "cents" in the quote.
5. If the page prints a figure in several rows without a total, save it once with `parts`: one entry for each row. Code adds them up. Never add up yourself.
6. Save words as facts too: one point in each fact, with a quote that shows that point. Open the page that says it, and quote that page. Never use the quote of another page. Give it a date if the page has one.
7. If a fact is a warning event, add its `event_rule` code.
8. A search or page that fails twice is a gap. Call `report_gap` with where you looked and what to ask for.
9. If `save_fact` refuses, read the reason and correct that one thing. Don't save the same figure under another name to get past it.
