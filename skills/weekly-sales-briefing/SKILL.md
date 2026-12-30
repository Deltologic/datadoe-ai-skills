---
name: weekly-sales-briefing
description: >-
  Weekly sales briefing for every account you sell on - Amazon Seller, Amazon Vendor and Walmart - for one account, several or all of them, as one interactive HTML card. Shows this week's sales against last week and the same week four weeks ago, the top products, the biggest drops and 1-2 insights, and never adds up sales that do not belong together. Use whenever the user asks for a weekly sales report, weekly briefing, weekly summary, sales overview, or any request combining "week" with sales/revenue/performance. Also trigger on "how did we do this week", "give me the weekly numbers", "show me this week's sales", "weekly recap", "Walmart sales this week", "weekly sales for all my accounts", "all marketplaces this week" or "compare my accounts this week". Reads live data from DataDoe and changes nothing.
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Weekly Sales Briefing
  access: read
  category: Reporting
  interface: mcp
  output: report
---

# Weekly Sales Briefing

One HTML card with the sales of the last 7 complete days for the accounts the user chooses. Sales
only and read-only: it needs no DataDoe Action. For profit, margin, fees and TACoS use
`weekly-business-review`.

- **MCP base**: https://mcp.datadoe.com/mcp/v1
- **This file** holds the flow, which is the same for every marketplace. What "sales" means, the
  tables, the last complete day and the traps are in one file per account type. **Read the file
  of every account type you report before you create an export for it.**

| `accountType` | Shown as | File |
|---|---|---|
| `SELLER` | Amazon Seller | [references/amazon-seller.md](references/amazon-seller.md) |
| `VENDOR` | Amazon Vendor | [references/amazon-vendor.md](references/amazon-vendor.md) |
| `WALMART_SELLER` | Walmart | [references/walmart.md](references/walmart.md) |

If you have only this `SKILL.md` and cannot open those files, stop and ask the user to add the
whole skill folder (the ZIP from the DataDoe Hub). Do not guess tables or definitions.

## 1. Choose the accounts

List the accounts with `sellers_and_vendors_list`, 10 per page, until the last page. Accounts
whose `accountType` is in the table above have sales data. If the choice includes others (Ads-only,
unconnected, a type not in the table), skip them and name them in one line of the card.

1. The user named accounts, a group, a marketplace or "all": use those. If a single name fits
   several accounts, ask which one.
2. Only one account has sales data: use it, ask nothing.
3. Several accounts and none named: **ask once and wait.** Show the list (name, marketplace, type;
   with more than 10, sum them up by group or marketplace), offer "all of them", and give the cost
   of all and of a single account per type.

**Cost in AI Tokens.** One export reads up to five accounts of the same type and costs the same for
one as for five (5 for a premium table, 2 for a standard one):

| Per account type | Overview, for each started five accounts | Product lists, once |
|---|---|---|
| Amazon Seller | 5 | 10 |
| Amazon Vendor | 2 | 6 |
| Walmart | 2 | 4 |

One Amazon Seller account costs 15, and so do five. With 6 accounts or more say "up to", because
the product lists then cover only five of them. Say the cost when you ask, never in the card.

**Scheduled or repeated run: never ask.** Use the accounts saved in the task. If none are saved, use
all accounts with sales data and say so in the card. When the user sets up such a run, write the
chosen account names and ids into the task. A saved account that is gone gets one line in the card.

## 2. Daily totals and the week

Run the **daily totals** export of each account type (its file has the columns) for the 50 days that
end yesterday. Fire the exports together. From the rows, find each account's **last complete
day** with the rule in its file. Never use "today" as the anchor: the newest days are still filling
and would fake a collapse.

**One account.** The week ends on its last complete day.

**Several accounts.** All share one week, so the rows can be compared:

- Take the newest last complete day of all chosen accounts. An account that ends **more than 4 days
  before it is late.**
- The shared week ends on the **earliest** last complete day of the accounts that are not late.
- A late account does not pull the others back. It keeps its own last complete week. Print those
  dates in its row with "complete data ends {date}", and leave it out of every total and every
  product list.

The three weeks, for every account:

- **This week**: the 7 days that end on the chosen day.
- **Last week**: the 7 days before.
- **Four weeks ago**: the same 7 days, 28 days earlier.

If the chosen day is more than 5 days before today, open the card with "Complete data ends
{date}". An account whose three weeks do not fit into the 50 days, or that has no last complete
day, gets "no current data since {date}" and no figures. Never show missing data as a drop.

If an export returns `historicalDataStillLoadingNotice`, say that the history is still loading. Days
before the account's first row are then missing, not zero.

**Missing days.** Count the days with data in each week. The account's file says what is a missing
day and what is a real zero. If one of the two weeks compared has fewer than 7, call that
comparison
**provisional**, state the count ("5 of 7 days"), and do not present the difference as a real move.

## 3. Figures and totals

All three weeks come from the daily totals, per account and currency:

- **Sales this week.**
- **Against last week** and **against four weeks ago**: difference in money and in %. If the
  earlier week is zero or less, the % is "n/a". Calculate the % from the exact amounts and round
  once, to one decimal.

**Totals.** Add accounts only when they have the same currency **and** the same *total group*, which
their files name. Never convert currencies. Never add a Vendor account to the others: its sales are
Amazon's revenue, not the user's. Amazon Seller US and Walmart may be added; print the difference of
their definitions next to that total. An account alone in its group gets no total, and there is no
grand total over groups. A total is provisional if one of its accounts is.

## 4. Product lists

Count only accounts that have figures and are not late.

- 1 to 5: lists for each of them.
- 6 or more: lists for the **five accounts whose units changed most** against last week, up or down,
  as a number of units, not in %. Units have no currency, so accounts can be compared. Say in the
  card how they were chosen, and offer the lists of the others.

For these accounts run the **product** export of their type twice: this week and last week. Take
the rows of up to five accounts of one type in one export and split them by `seller_or_vendor_id`.
Add up rows with the same ASIN or SKU and use the name of the row with the highest sales. Then,
per account:

- **Top 5 products** by sales this week: name, ASIN or SKU, sales, units. Shorten the name to
  about 40 characters, but keep what tells similar products apart, such as size or pack.
- **Biggest drops**: sales this week minus last week, only products with sales above zero in both
  weeks, the 3 most negative. Show both weeks, the difference in money and in %.
- Products with sales last week and none this week are not in that list. Name those that lost more
  than the third drop, three at most: "No sales this week: {name}, {amount} last week".
- With a provisional comparison leave out the drops and the products without sales, and say why.
  Fewer days or unshipped orders would turn every top product into a "drop".

The products of a week add up to the daily total of that week. A gap over 1% means a cut or wrong
export: find the reason before you go on.

**Insights.** One or two for the whole card, one sentence each, naming the account when there are
several. Say what the figures show: "Sales down 8%, half of it from {product}". A holiday or a sales
event such as Black Friday in one of the weeks may be named as a possible cause. Do not guess other
causes.

## 5. The card

One self-contained HTML file: inline CSS and JS, nothing loaded from outside, dark neutral
dashboard look, readable at normal chat width. Green for up, red for down, grey for 0.0% or a
provisional change. Every amount carries its currency: use the code (USD, CAD) when two currencies
in the card share a symbol.

**One account**
1. Header: "{account name} - Weekly Sales Briefing", the dates of the week, days present if fewer
   than 7.
2. Three tiles: this week, against last week, against four weeks ago. The last two also show the
   sales of the earlier week.
3. Top 5 products. 4. Biggest drops. 5. Insights.

**Several accounts**
1. Header: "Weekly Sales Briefing - {n} accounts" (those with figures) and the shared week with
   its dates.
2. Insights.
3. Overview: one row per account with name, marketplace, sales this week, against last week,
   against four weeks ago. Group the rows by currency and total group, with the total below its
   rows. Sort the rows of a group by sales, and the groups by units this week. Never rank amounts
   of different currencies. Late accounts come last, each with its own dates.
4. One section per account from step 4, in the order of the overview: top 5 and biggest drops.
   With more than two, make the sections collapsible.

**Footer of both**
- What "sales" means, one line per account type shown, in the words of its file.
- "Data via DataDoe - Generated {today} - sales complete through {last day of this week}".
- The **Disclose** line of each file, when it applies.
- Accounts skipped or without current data, one line.

## Exports

- Find each `sourceId` with `exports_sources_get`: search the table name and check `tableName`.
  Never hardcode an id. If a table is missing or off for an account, skip that account and name
  it. You need `exports_source_get` only if an export rejects a column.
- One export reads Amazon Seller, Vendor **or** Walmart accounts, never a mix, and at most five.
- `exports_create` needs `columns`, `limit` and `outputType`. `columns` lists the `groupBy`
  columns and the aliases. Use `CSV` with `limit: 5000`. Send `from` and `to` (`YYYY-MM-DD`)
  unless the account's file says otherwise. A filter on `date` does not replace them.
- Product exports: `having` is `{"combinator": "and", "rules": [{"field": "sales", "operator":
  "!=", "value": "0", "not": false}]}`, sorted by `sales` `DESC`. If `rowCount` equals the limit,
  get the rest with `skip: 5000`.
- Poll `exports_get` every 5 seconds. Several minutes are normal. If an export fails, or is still
  `PENDING` after 10 minutes, send it once more and use the one that completes first. If that
  fails too, show the rest and name what is missing.
- Read the CSV by header name. An empty result can come without a header.
- On HTTP 429 wait for `Retry-After`, then retry.
- Missing product name: show the ASIN or SKU.
