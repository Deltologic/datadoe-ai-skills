---
name: sales-movers-scanner
description: >-
  Find the products whose sales moved the most between two periods, up and down, on every account you sell on - Amazon Seller, Amazon Vendor and Walmart - and name the cause of each move: out of stock, traffic, conversion, price, Buy Box, or orders that were cancelled, refunded or not shipped. Ranked by money, with a check for complete data first, so a late report does not read as a collapse, and with "cause unknown" where the data does not say. Live from DataDoe, read-only. Use for "what changed", "biggest movers", "why did sales drop", "what's up this week", "sales down", "which products dropped", "what moved", "week over week", "why did Walmart sales drop" or "what moved on all my accounts".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Sales Movers Scanner
  access: read
  category: Reporting
  interface: mcp
  output: report
---

# Sales Movers Scanner

Compares two periods, ranks the products by the money they gained or lost, and says for each what moved
it, with the figures behind it. Read-only: it needs no DataDoe Action.

- **MCP base**: https://mcp.datadoe.com/mcp/v1
- **This file** holds the flow, which is the same for every marketplace. The tables, the last complete
  day, the stock and the traps are in one file per account type. **Read the file of every account type
  you report before you create an export for it.**

| `accountType` | Shown as | File |
|---|---|---|
| `SELLER` | Amazon Seller | [references/amazon-seller.md](references/amazon-seller.md) |
| `VENDOR` | Amazon Vendor | [references/amazon-vendor.md](references/amazon-vendor.md) |
| `WALMART_SELLER` | Walmart | [references/walmart.md](references/walmart.md) |

If you have only this `SKILL.md` and cannot open those files, stop and ask the user to add the whole
skill folder (the ZIP from the DataDoe Hub). Do not guess tables or definitions.

## 1. Choose the accounts

List the accounts with `sellers_and_vendors_list`, 10 per page, until the last page. Accounts of a type
that is not in the table above (Ads-only, unconnected) have no sales data: skip them, and name in one
line those the choice includes.

1. The user named accounts, a group, a marketplace or "all": use those. An exact name wins. If a name
   fits several accounts, ask which of them, and offer all of them too.
2. Only one account has sales data: use it, ask nothing.
3. Several accounts and none named: **ask once and wait.** Show the list (name, marketplace, type),
   offer "all of them", and give the cost: for all of them, and for one account of each type.

| Cost in AI Tokens, per account type | Overview, for each started five accounts | Product lists |
|---|---|---|
| Amazon Seller | 5 | 25 |
| Amazon Vendor | 2 | 10 |
| Walmart | 2 | 20 |

One export reads up to five accounts of one type and costs the same for one as for five. So the cost of
"all" is at most the sum of the rows. Say it when you ask, never in the report.

**Scheduled or repeated run: never ask.** Use the accounts saved in the task. If none are saved, use all
accounts with sales data and say so in the report.

**How many accounts get their products listed**, so that the report stays readable:

- One account: up to 10 decliners and 10 gainers.
- Two or three: up to 5 and 5 for each.
- Four or more: only the **three accounts whose units changed most**, up or down, as a number of units,
  not in %. Units have no currency, so accounts can be compared. The others get their row in the
  overview. Say how the three were chosen and offer the rest.

## 2. Set the periods

Run the **daily totals** export of each account type and find each account's **last complete day** with
the rule in its file. Never end on "today" or "yesterday" unchecked: the newest days are still filling,
and every product would read as a decliner.

- **Recent period**: the `n` days that end on the last complete day. **Prior period**: the `n` days
  right before. `n` is 7 unless the user asks otherwise, 84 at most, and the nearest multiple of 7, so
  that both hold the same weekdays. "This month" is 28 days. If the history is too short, use the
  largest multiple of 7 that fits twice and say so.
- **The user names dates**: use them as they are, and the same number of days right before unless they
  name those too. If the last complete day is earlier than their end, say which days are not complete.
- **Several accounts share one end**: the earliest last complete day of the accounts that are not late.
  An account is late if it ends more than 4 days before the newest one. A late account keeps its own
  periods: say so in its row and its section.
- If an account's last complete day is more than 5 days before today, say so at the top: the data is
  late, or the account has sold nothing since.
- **Missing days** (the file says what is a missing day and what is a real zero): the comparison is
  **provisional**. Name the days, show the totals and the lists, and name no causes. The daily rows are
  still needed, for the names and the weeks.
- **A year earlier**: add up the same days 364 days earlier. If that catalog moved the same way by 10%
  or more, say "the catalog moved the same way a year earlier, so part of this can be the season". On
  Amazon check the same calendar dates too, and say it only if both moved by 10% or more: around a
  holiday one weekday changes the result. No sales a year earlier: say "no figures a year earlier".

If the user asks for this period against the **same period a year ago**, the prior period is the same
days 364 days earlier. Show the sales of both periods and the lists, without parts, causes and products
"not on a list": visits, stock and Buy Box do not reach back that far. So skip the span and stock
exports, count only days without sales data as missing, and take the names from the daily rows.

## 3. Rank the movers

Run the **period totals** exports for the accounts whose products you list. Per account:

- Move = recent sales minus prior sales. A product missing from a period has 0 there. The products add
  up to the daily totals. A gap over 1% means a cut or wrong export: find the reason first.
- Rank by money, never by %. **Never rank or add amounts of different accounts in one list.**
- List the decliners from the largest, until they hold 80% of all the money lost in the account or the
  list is full. Do the same for the gainers. If one direction holds under 5% of all the money that
  moved, up and down, give it one line instead of a list.
- If the listed decliners hold half of the money lost or more, the drop is **concentrated**. Otherwise
  it is **broad**: no single product explains it, and the account's own levers (step 4) are the answer.
  The same for the gainers.

**Products the lists miss.** A best seller that stopped two weeks ago, or two weeks before the prior
period, moves too little to be ranked. Run the **span** export: per product, the sales from 28 days
before the prior period (the **look-back**) to the end, and `last_sold`, the last day with a unit.

- *Usual sales* = (span minus prior minus recent) / 28 x `n`.
- *Threshold* = the loss of the last listed decliner, or the gain of the last listed gainer if none is
  listed. Without any list there is no candidate.
- **Dark now**: not listed, last sold 3 days or more before the end, and usual, prior or recent sales of
  at least the threshold.
- **Down before these periods**: not listed, recent sales under half of the usual sales, and lower by at
  least the threshold. If the account's recent sales are below its own usual sales, first lower the
  usual sales by the same ratio for both of these tests, so that a season is not read as a loss.

Take up to 10 of these candidates, the largest usual sales first.

## 4. Name the cause

For the listed products and the candidates run the **daily rows** export, from the first day of the
look-back to the end, and the stock exports of the file, from the same day **to today**. Causes use the
days of the two periods. Later stock figures only say how it is now: a product that was off and has
stock again needs no restock.

**Two parts.** Sales are not only what shoppers ordered. The file defines `value`, `units` and `visits`,
and names the second part (not shipped yet, shipping, cancelled and refunded). **Ordered** = the move in
value. **Second part** = the move in sales minus the ordered part.

**Three levers** split the ordered part. 0 is the prior period, 1 the recent one, and D is the move in
value:

```
traffic    = D x ln(visits1 / visits0) / ln(value1 / value0)
conversion = D x ln((units1 / visits1) / (units0 / visits0)) / ln(value1 / value0)
price      = D x ln((value1 / units1) / (value0 / units0)) / ln(value1 / value0)
```

They add up to D. The **main lever** is the largest in the direction of the move. If another lever in
that direction is at least 40% of D, name both, the larger first. Traffic and conversion stay one lever,
**units sold** (`ln(units1 / units0)`), if the visits of a period cannot be used: there are none, there
are fewer than units, a quarter of its days or more have units and no visits, or the file says so.

**Do the same for the account totals**, and call the last lever "price and product mix" there. Also
compare the sales of each day with the same day of the prior period, and name the two days (five if `n`
is 14 or more) that changed most in the direction of the move: often a holiday or a deal explains more
than any product.

**Off day**: a day without a unit on which the product could not be bought or was not seen: stock 0, no
visits, or no Buy Box. The file says which of these it can show. A day with stock, visits and no sale is
not off: a slow product has many.

Go down this table and stop at the first cause that holds:

| # | Cause | When |
|---|---|---|
| 1 | the second part, under its name in the file | it moved further than the ordered part in the direction of the move |
| 2 | `stopped selling - {why}`, or `new or back on sale` | units in only one of the two periods |
| 3 | `went dark - {why}` for a decliner, `back on sale` for a gainer | the period with the lower sales has more off days than the other, by a quarter of `n` (rounded up) or more, and a run of at least that many |
| 4 | `too few units to say` | under 10 units in each period |
| 5 | `low stock` for a decliner, `restocked` for a gainer | in the period with the lower sales, the stock was under 2 days of the other period's pace on at least half of the days with a figure, and in the other period, by the same pace, it was not |
| 6 | `Buy Box` | the main lever is conversion or units sold (Vendor: traffic), and the Buy Box figure of the file moved 10 points or more in the direction of the move |
| 7 | `traffic`, `conversion`, `price` or `units sold` | the main lever |

- **`{why}`** is `out of stock` if the stock was 0 on at least half of the off days that have a stock
  figure. The file adds other reasons. If nothing in the data says why, it is **`cause unknown`**: say
  what was checked. An event dated after the product stopped is not the reason. Print it with its date.
- `back on sale` gets a reason only from the days it was off, for example `back on sale - was out of
  stock`. What the listing says today does not explain it.
- With under 10 units in each period, use causes 2 and 3 only with a known reason (for a gainer: why it
  was off before), otherwise cause 4.
- A lever cannot be computed (no value in a period): `cause unknown`.
- **Uneven period.** Two totals hide a deal week or one large order. Add "(uneven prior period)" or
  "(uneven recent period)" to a cause 6 or 7 if, in that period, one day with 10 units or more holds
  over half of the units, or if the days above twice the median day (median at least 5) are at most a
  third of the days and hold over 60% of the units. Print the units a day outside those days next to the
  units a day of the other period.
- **Price against the move.** If a decliner cost 10% more a unit than before, or a gainer 10% less, add
  "(price {%})" to a cause 6 or 7. Often an offer ended or began, and the visits followed it.

**Candidates.** *Dark now* goes into the report if its last 3 days or more are off days, with the first
day of that run and the `{why}`. *Down before these periods* goes in with its usual, prior and recent
sales, and with what its daily rows show since the look-back: off days, days of low stock, fewer visits.
No levers: offer a comparison over 28 days.

## 5. The report

Text in chat, in this order. With several accounts, put an **overview** first: one row per account with
name, marketplace, sales before and now, the move in money and in %, the same % a year earlier, and the
units before and now (from the daily totals). Group the rows by currency. Then one section per account.

```
**{account} ({marketplace})** - {recent period} against {prior period}, {n} days each
Sales {prior} -> {recent} ({move}, {%}) = ordered {part} · {second part} {part}
Why: {the account's levers, each with its amount and figures}. Largest days: {day} {move}, {day} {move}
A year earlier: {prior} -> {recent} ({%}). {season sentence}
Sales by week: {oldest} ... {newest}
Down: {k} products, together {sum}. The {m} listed hold {s}%: {concentrated | broad}.
Up: {the same}

DECLINERS
1. {name} ({id}): {prior} -> {recent} ({move}, {%}) - **{cause}**
   {second part, if it is 10% of the move or more} · traffic {$} (visits {a} -> {b}) · conversion {$}
   (units per 100 visits {a} -> {b}) · price {$} ({a} -> {b} a unit)
   {evidence}
   Units by week: {oldest} ... {newest}
   Next: {next step}
GAINERS
NOT ON A LIST: DARK NOW, OR DOWN BEFORE THESE PERIODS
- {name} ({id}): usually {usual}, {prior} -> {recent} - **{dark since {date} - {why} | down before}**
   Units by week, Next
```

- **Every cause has its figures next to it.** For causes 1 to 4 print the units of both periods instead
  of the levers, and for causes 2 and 3 the usual sales too. Print usual sales as they were, from the
  daily rows, never lowered.
- **Evidence**, each only if it applies: the off days of the two periods as dates, if there are 3 or
  more; "dark since {date}", if the last 3 days or more are off days, for a gainer too; the Buy Box
  figures for cause 6; the uneven period; and **low stock**, for every product: units left and days they
  last at the faster pace of the two periods, if that is under 7 days. If the stock or Buy Box history
  does not cover both periods, say once per account that these causes could not be checked.
- **A product that is dark now** and usually held 5% of the account's sales or more is named in the
  "Why" line too.
- **By week**: 7 days each, counted back from the end to the start of the look-back, 12 weeks at most.
  It shows a spike, a step or a fade that two totals hide.
- **Next**, for a decliner: out of stock or low stock, as the cause or in the evidence -> restock first,
  always; cause unknown -> check the listing; traffic -> search rank, ads, suppression; conversion ->
  price, reviews, content; units sold -> the data cannot tell fewer visits from fewer buyers, so check
  both; price -> confirm that the change was meant; "(price {%})" -> check first whether an offer ended;
  Buy Box -> price against the winner; second part -> as the file says. If the season sentence applies,
  the cause is a lever without "(price {%})", the stock is not low and the product fell by no more than
  10 points beyond the account, write "moved with the catalog" instead. A gainer needs no fix: say what
  to protect, or that it is a restock and not a win. The file names the DataDoe skill that goes on from
  there.
- **Two names.** If a decliner, or a product "not on a list", and a listed gainer are the same product
  in another version, pack or size, print both moves added up and ask: did one replace the other?
- Shorten the product name to about 60 characters, and keep what tells similar products apart.
- An empty list says "none". Under "not on a list" add the threshold: "none that usually sells
  {threshold} or more". Close with what "sales" means for each account type (the first line of its
  file), the **Disclose** lines of the file that apply, the accounts skipped, and "Data via DataDoe,
  complete through {date}". No forecast, and no estimate of what a fix brings back.

## Exports

- Find each `sourceId` with `exports_sources_get` (`pageSize: 2`): search the table name and check
  `tableName`. Never hardcode an id. If a table is missing or off, go on without it and say what is
  missing. Without the sales table skip the account.
- One export reads Amazon Seller, Vendor **or** Walmart accounts, never a mix, and at most five. With
  several accounts in the span export, use the lowest of their thresholds.
- `exports_create` needs `columns`, `limit` and `outputType`. `columns` lists the `groupBy` columns and
  the aliases. An alias must not be the name of a column of the table. Use `CSV` with `limit: 5000`.
  Send `from` and `to` (`YYYY-MM-DD`) unless the file says otherwise.
- Filters look like `{"combinator": "and", "rules": [{"field": "child_asin", "operator": "in", "value":
  "A,B", "not": false}]}`: text values, no space after a comma. `having` has the same form and takes the
  aliases.
- If `rowCount` equals the limit, get the rest with `skip: 5000` and the same `orderByColumn`.
- Fire the exports of a step together and poll `exports_get` every 5 seconds. Several minutes are
  normal. If one fails, or is still `PENDING` after 10 minutes, send it once more. If that fails too,
  show the rest and name what is missing.
- Read the CSV by header name. An empty result can come without a header. Do the arithmetic in code,
  round only for print, and give every amount its currency.
- On HTTP 429 wait for `Retry-After`, then retry.
