---
name: walmart-sales-movers-scanner
description: >-
  Scan the whole Walmart catalog for the SKUs whose net sales moved the most between two
  periods - up and down - ranked by the size of the move in money, and say for each what
  moved it. A net move is first split into orders placed, cancellations and refunds, so
  a week of refunds is told apart from a week of fewer orders. The orders side is then
  split into traffic, conversion, units per order and sales per unit, and the causes
  that are not a rate are named: out of stock, unpublished, a lost Buy Box, a changed
  price. It also lists the SKUs that went dark and are too small a move to rank. Both
  periods are checked for complete data first, and Walmart's own last-year figures show
  whether the whole catalog moved with the season. Live from DataDoe, read-only,
  Walmart US. Use for "what changed on Walmart", "biggest movers", "why did Walmart
  sales drop", "which Walmart items dropped", "what moved", "week over week on
  Walmart", or "Walmart sales down".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Sales Movers Scanner
  access: read
  category: Reporting
  interface: mcp
  output: report
---

# Walmart Sales Movers Scanner

Scans the whole Walmart catalog for the SKUs whose net sales moved the most between two
periods, up and down, ranks them by the size of the move in money and says for each what
moved it. Instead of "sales dropped" it says "fewer orders, because visits fell", "the
same orders, but twice the refunds", or "it was not on sale on four of the seven days".
Where the data does not show the cause it says so. Live from DataDoe, runs in chat,
read-only: it changes nothing on Walmart.

## When to use this

- Weekly review: what changed across the Walmart catalog, and why.
- Sales are up or down and you need the SKUs behind it.
- After a price change, a stock-out or a deal, to see what it did per SKU.
- You want to know whether a drop is yours or the season's.
- Trigger phrases: "what changed on Walmart", "biggest movers", "why did Walmart sales
  drop", "which Walmart items dropped", "what moved", "week over week on Walmart",
  "Walmart sales down".

## The framework. Size the move, split it, name the cause

1. **Compare only days the account has data for.** The source is Walmart's daily item
   performance report. Its newest day is two or three days behind today, and its history
   can start later than you expect: on one account the first load of the table was still
   running while the connection already read as complete. So the skill reads the first
   and the last day the table holds, ends the recent period on the last day, and prints
   the days it compared. It never assumes that yesterday is in the data.
2. **Rank by money, in both directions.** A move is the change in net sales between the
   **prior period** and the **recent period**, in dollars. A 5% drop on a best seller
   outranks a 90% drop on a SKU that sells once a week. A floor keeps tiny SKUs off the
   list; they are rolled into one line.
3. **A net move has three parts.** On every row of two accounts `gmv_value` equalled
   `authorized_sales_value` minus `cancelled_sales_value` minus `refunded_sales_value`.
   So for every SKU the move in net sales is exactly the move in **orders placed**,
   minus the move in **cancellations**, minus the move in **refunds**. A cancellation
   or a refund is normally booked on the day it happens, not on the day of the order,
   so a week of refunds for earlier orders lowers net sales with no change in what
   shoppers ordered. The part that moved the most, in the direction of the move, leads.
   Not every account works that way. On one, Walmart took the value of a refunded or
   cancelled order off the day of the order: the refunds column read near zero, and
   over eight weeks more than half of the move in "orders placed" was fewer refunds.
   The order lines keep the full value, so the skill compares the two. Where orders
   placed sit 10% or more under the order lines, that part is split in two: what
   shoppers **ordered**, and what was **taken off the order day**.
4. **Split the orders side into levers, in money.** Orders placed = visits x orders per
   visit x units per order x sales per unit. The log split turns the change in each
   factor into dollars that add up to the move in orders placed: **traffic**,
   **conversion**, **units per order** and **sales per unit**. The levers compare the
   totals of two periods. A deal week or a three-day spike inside one period moves them
   as much as a change that lasted: on one account a deal week in the prior period
   evened out the visits, and a SKU whose daily orders had tripled read as
   "conversion". So the cause says when a period was uneven, and every listed SKU gets
   its orders week by week, which show a spike, a step or a fade that two totals hide.
5. **Traffic is not always readable.** Three things break it, and each has a check:
   - On one account the report had no row for a day on which a SKU was visited and not
     ordered: its rows were days with an order, a cancellation or a refund. The visits
     of every other day were missing, so "visits" followed the orders by construction.
     On another account days with visits and no order had rows. The check: does the
     account have any row with visits and no order? If not, traffic and conversion are
     not split: they stay one lever, **orders**.
   - Visits and page views can disagree: one best seller showed about twenty visits
     next to several hundred page views on one day, and ten times the visits a few
     days later with about the same page views. When a SKU has fewer than 1 or more
     than 3 page views per visit in a period, its visits are not used.
   - A SKU with no visits in a period has no conversion.
6. **Walmart's conversion columns are not used.** `item_conversion_rate` and
   `product_level_conversion_rate` are fractions (0.17 is 17%), one per day, so they
   cannot be summed or averaged over a period. On one account one row in five did not
   match the orders and visits of the same row. Conversion here is always authorized
   orders divided by visits, over the whole period.
7. **Sales per unit is not the price.** `authorized_sales_value` holds the shipping the
   buyer paid, so a few orders with paid shipping lift sales per unit with no price
   change. And where Walmart takes refunds off the order day (rule 3) the unit stays
   counted while its value is gone: almost one order line in five on one account. There
   sales per unit fell and rose with no price change at all.
   `average_unit_retail_value` is the same figure per day (authorized sales divided by
   authorized units) and has the same problem. The price a shopper paid per unit is in
   the order lines (`walmart_order_items`). A move in sales per unit is called a
   **price** move only when the unit price in the order lines moved too, and the report
   prints the range of that price by day, so a deal inside one period is not read as a
   new price.
8. **Causes that are not a rate come first.** A SKU that sold on seven days and then
   had no visit and no order on four is not a "traffic" case: it was not on sale. So
   before any rate is read, the skill counts the days each listed SKU was **off**,
   prints them as dates, and looks at what the data says about its stock and its
   listing. Four warnings from the data:
   - A single day without a visit is not proof. One SKU had no row at all on single days
     between days with more than 100 visits, and nothing says whether those days were
     empty or are missing. So only a run of off days makes a SKU dark or back on sale.
   - Walmart's `out_of_stock_date` is not the day sales stopped: one best seller had
     its last order two weeks before that date, and other offers kept selling for
     weeks after it. It is printed as Walmart's date, next to the last order day.
   - The last order day can be a stray order: one item stopped selling every day and
     then had single orders a week later, and on another the stray orders were all
     cancelled. So the report prints the day the regular sales ended.
   - An item can go dark and come back with nothing in the data to say why: published,
     in stock, no out-of-stock date, and Walmart's own count reads 7 of 7 days in
     stock. That is reported as "went dark - cause unknown", with the days.
9. **A SKU can stop without being a mover.** A best seller that stops half-way through
   the recent period keeps the sales of its good days, and one that stopped as the
   prior period began sold nothing in either: both stay under the floor. On one account
   the second-largest SKU had been dark for ten days and was on no list, over 7 days or
   over 28. So the skill also looks at the 28 days before the prior period, and every
   SKU that sold enough and is **dark at the end** gets its own section, mover or not.
10. **Buy Box only with history in both periods.** The Buy Box report is the state now,
    and the daily win rate starts on the day DataDoe first read it for the account. A
    lost Buy Box is named as the cause only when the win rate inside both periods shows
    the move. Without that history the report prints who holds the Buy Box now and says
    that this does not date anything.
11. **Check the season before blaming the catalog.** `total_ly_gmv_value` is Walmart's
    own figure for the same SKU 364 days earlier, the same weekday a year before: on one
    account it equalled the net sales of that day on every row that could be checked.
    Summed over each period it shows how the catalog of a year ago moved over the same
    weekdays: a SKU listed since then has no last-year figure, and a retired one still
    counts in the sum. On one account net sales fell by more than half between the week
    before Christmas and Christmas week, on nearly every SKU, and the last-year figures
    fell by the same share. That points to the season, and
    the report prints both figures before it lists a single SKU. About a SKU it says only
    that it moved with the catalog.
12. **Small numbers are not split.** Two orders on one visit is a conversion of 200%. A
    SKU with fewer than 10 orders in each of the two periods gets its move and its
    orders, and no lever.
13. **No cause without a figure, and "cause unknown" is an answer.** Every cause in the
    report comes with the numbers behind it. A SKU that went dark with nothing in the
    data to say why is printed as unknown, with what was checked.
14. **No forecast.** The report says what moved and what the data shows about why. It
    does not project next week and does not estimate what a fix will bring back.

**The causes, in the order they are tested** (workflow step 15). The first that applies
is the cause.

| # | Cause | Test |
| --- | --- | --- |
| 1 | `{more or fewer} refunds` or `{more or fewer} cancellations` | no order in either period: the move is refunds or cancellations of earlier orders; the part with the larger move names it |
| 2 | `stopped selling - {why}` | orders in the prior period, none in the recent one |
| 3 | `new item` or `back on sale` | no order in the prior period, orders in the recent one |
| 4 | `went dark - {why}` | a decliner with more off days in the recent period, by the off-day threshold or more, and a run of off days there at least that long |
| 5 | `back on sale` | a gainer with 10 or more orders in the recent period and more off days in the prior one, by the off-day threshold or more, and a run of off days there at least that long |
| 6 | `{more or fewer} refunds`, `{more or fewer} cancellations`, or `{more or fewer} refunds or cancellations on the order day` | that part leads the move (rule 3) |
| 7 | `too few orders to say` | orders lead, fewer than 10 orders in each period |
| 8 | `cause unknown` | orders lead and the orders of a period carry no value or no units, so no lever can be computed |
| 9 | `mixed` | the main lever is under half of the move in orders, and traffic and conversion are not both 40% or more of it |
| 10 | `Buy Box` | the main lever is conversion (or orders) and the win rate inside the two periods moved by 10 points or more, in the direction of the move |
| 11 | `price` | the main lever is sales per unit and the unit price in the order lines moved by 1% or more, in the direction of the move |
| 12 | `traffic`, `conversion`, `traffic and conversion`, `orders`, `units per order`, `sales per unit (not the item price)`, `sales per unit (unit price not available)` | the main lever, when neither 10 nor 11 holds |

"More" is for a decliner, "fewer" for a gainer. Causes 10 to 12 end with "(uneven prior
period)", "(uneven recent period)" or "(uneven prior and recent periods)" when that
holds for the SKU.

`{why}` in causes 2 and 4 is the first of these that holds:

- `no longer in the catalog` - no row in the catalog;
- `unpublished` - the catalog says so now. When the SKU is dark at the
  end and `unpublished_date` is 2 or more days after the day it is dark since, the
  unpublishing did not stop the sales: the reason is then
  `cause unknown, unpublished {k} days after it stopped`;
- `out of stock` - a snapshot day inside the recent period shows 0 units, or the catalog
  says so now and the recent period has no snapshot day. When all its snapshot days show
  units, the stock-out came later and is not the reason;
- `out of stock by Walmart's count` - Walmart counts 3 or fewer of the last 7 days in
  stock, while the catalog reads in stock now. Its count can read 0 with a unit on
  hand, so the cause names the source;
- otherwise `cause unknown`.

The cause prints as both parts: "stopped selling - out of stock", "went dark -
unpublished", "went dark - cause unknown".

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD. The account must be a Walmart seller
  (`accountType = WALMART_SELLER` in `sellers_and_vendors_list`); Walmart tables are
  available when Walmart data access is enabled for the organization. An export reads
  Walmart accounts or Amazon accounts, never both in one request.
- **Export rules:**
  - Every `exports_create` call needs `columns`, `limit` and `outputType`. In an
    aggregated export `columns` holds the groupBy fields and the aliases of the
    aggregations, and the file holds only those columns. Where a step names no limit,
    use `limit 5000`.
  - A filter is an object: `{"combinator": "and", "rules": [{"field":
    "authorized_orders", "operator": ">", "value": "0", "not": false}]}`. `value` is
    text, also for a number. The combinator is `and` unless a step says `or`. An `in`
    filter takes a comma-separated list with no space after a comma; a SKU with spaces
    works in it, a SKU with a comma does not - filter that one with `=` in its own
    export.
  - A table with `requiresDatePeriod: true` takes the days as top-level `from` and `to`
    (`YYYY-MM-DD`, both inclusive), never as a filter.
  - The response of `exports_create` already carries `status` and `rowCount`. An export
    can come back `PENDING`, mostly for under three minutes: poll `exports_get`. Still
    `PENDING` after five minutes: send the same request once more and use the one that
    finishes first (one export hung for 13 minutes and the resend took seconds). When
    that one hangs too, go on without it and say what is missing. Read a finished export
    with `exports_raw_download` (inline) or `exports_raw_url_get` (a link, valid for
    five minutes) and parse it from a file.
  - An export with 0 rows is an empty file with no header line (CSV) or `[]` (JSON):
    take the row count from `rowCount`. An aggregated export with no `groupBy` always
    returns one row, with 0 in a count that matched nothing.
  - Parse a CSV with a CSV parser and read columns by header name, never by position:
    product and account names hold commas, and a row export starts with account columns
    you did not ask for. Keep `sku` as text. A number in a JSON export can arrive as
    text: cast it.
  - Caps: 5,000 rows per CSV export, 1,000 per JSON. A `rowCount` equal to the limit
    means there can be more rows: page with `skip` and the same `orderByColumn`. This
    does not hold for an aggregated export with no `groupBy` (steps 3 and 5): it has
    one row, and the connector's hint about more rows is to be ignored there.
- Dates: **today** is the current date in UTC. `first_day` and `last_day` are the first
  and the last day the sales table holds for the account (step 3). Print a date as
  `YYYY-MM-DD`, a day inside a list of days as `MM-DD`, and a time as `YYYY-MM-DD HH:MM
  UTC`.
- Periods: both have the same number of days, `n`. Default `n` = 7. The **recent
  period** is the `n` days ending on `last_day`; the **prior period** is always the `n`
  days right before it. The user can ask for another length, up to 84 days (the order
  lines go back 180). Use a multiple of 7 unless the user asks otherwise, so both
  periods hold the same weekdays. A question about the same days a year ago gets the
  **year-ago form** at the end of the output format: the causes need two periods that
  follow each other. A month-over-month question is answered with 28 days against the 28
  before. "Last week" is answered with the 7 days ending on `last_day`, which is not
  always a calendar week: the header prints the days. For another length in the same
  conversation and on the same day run the workflow again from step 4: the account, the
  sources, `first_day` and `last_day` are known, and an export with the same arguments
  need not be repeated.
- **Look-back** = the 28 days before the prior period, or the days from `first_day` to
  that point when there are fewer. Under 7 days: no look-back. It is used only to find
  SKUs that are dark and for the orders by week, never for the move.
- Thresholds (use these words in the report):
  - **Floor** = 1% of the larger of the two periods' account net sales, and at least
    $10. A SKU is a **mover** when its net sales moved by the floor or more.
  - The lists hold the 10 largest decliners and the 10 largest gainers among the
    movers. These are the **listed SKUs**.
  - **Off-day threshold** = `n` divided by 4, rounded up, and at least 2 (2 days for a
    week, 7 for 28 days).
  - **Dark at the end**: an **active day** is a day that is not an off day. The
    **regular sales end** on the latest active day D that follows an active day and for
    which at least 4 of the 7 days ending on D are active. A SKU is dark at the end when
    it has such a day, its last 3 days are all off, and at least three quarters of the
    days after D are off. It is **dark since** the day after D. The active days after D
    are **stray days**: they are printed and do not end the dark stretch. A stray order
    can be one that was cancelled.
  - **Too few orders** = fewer than 10 authorized orders in each of the two periods.
    With 10 or more in one of them the levers are computed.
  - **Visits not usable** for a SKU = no visits in a period, or fewer than 1 or more
    than 3 page views per visit in a period, or page views per visit that differ between
    the two periods by a factor of 1.5 or more.
  - **Main lever** = the lever with the largest dollar value in the direction of the
    move in orders. It names the cause when it is at least 50% of that move; under 50%
    the cause is `mixed`. When traffic and conversion are both 40% or more of the move,
    the cause names both, the larger first, also when neither reaches 50%.
  - **Taken off the order day** = `placed` is 10% or more under the order-line value in
    a period. Tested for the account, and for a SKU only in a period with 10 or more
    orders.
  - **Uneven period**, for a SKU and a period: the median day of the period (with an
    even number of days, the mean of the two middle days) has 5 orders or more, and
    the **spike days** - the days with more than twice the orders of the median day -
    are no more than a third of the period's days (rounded up) and hold more than half
    of the period's orders. Not uneven: a prior period whose first day is a spike day,
    when the 7 days before it also had on average more than twice the orders of the
    median day. That is a high level that ended, not a spike.
  - Buy Box: a move of 10 points or more in the average win rate. Price: a move of 1%
    or more in the unit price.
  - Sales data whose `last_day` is 5 or more days before today is **stale**: say it
    first. A lag of 2 to 4 days needs no remark. A lag under 2 days was not seen: say
    that the newest day may be incomplete.
- Rounding and print: compute with full precision, round only for print, half up, in
  decimal arithmetic. Money with two decimals and a thousands separator (`$1,234.50`),
  a move with its sign (`+$120.00`, `-$45.10`). The percentage of a move with its sign
  and one decimal (`+12.3%`, `-54.7%`); a share, a win rate and a conversion with one
  decimal and no sign (`11.5%`). Units per order with two decimals. Counts and
  percentages of 1,000 or more take a thousands separator (`2,460`, `+1,846.1%`). A
  time is cut to the minute. A figure that rounds to zero prints without a sign
  (`$0.00`, `0.0%`).
- Data sources (resolve each by table name with `exports_sources_get`).
  `walmart_item_performance`, `walmart_listing_quality_report`,
  `walmart_pricing_insights` and `walmart_order_items` need a date period; the others
  are the state now:
  - `walmart_item_performance` - the core source. Walmart's daily item performance
    report, one row per SKU and day (`requiresDatePeriod: true`), up to two years of
    days; the last 15 days are read again every day. Columns used: `date`, `sku`,
    `product_name`, `gmv_value` (net sales), `authorized_sales_value` (orders placed,
    with the shipping the buyer paid), `cancelled_sales_value`, `refunded_sales_value`,
    `authorized_orders`, `authorized_units`, `total_product_visits` (visits),
    `product_level_pageviews` (page views) and `total_ly_gmv_value` (the SKU's net
    sales 364 days earlier). What to know:
    - `gmv_value` can be zero or negative: a day with a refund and no order is
      negative. Sum every column without a filter on `gmv_value`.
    - A SKU has a row only for a day on which something was booked for it: an order, a
      cancellation, a refund, a visit, a page view, or sales a year earlier. On one
      account no row was a day with visits only. So read a missing row as a zero in
      every sum. A single one between two busy days proves nothing (rule 8).
    - A day first appears two days after it ends, with all its rows, so `last_day` is
      two or three days before today. On two accounts the orders of the newest day
      matched the order lines of that day as closely as on older days: the newest day
      is complete.
    - The history can be shorter than two years: on one account it started with the
      seller's first sales five months back, on another the first load was still
      running and the first day moved back by months from one day to the next.
    - Not used: `item_conversion_rate`, `product_level_conversion_rate` (rule 6),
      `average_unit_retail_value` (rule 7), `total_units` (net units, negative on a
      refund day), `gmv_comp_pct` (the day's change against last year as a fraction,
      -1 when nothing sold today) and `commission_value`.
  - `walmart_order_items` - one row per order line (`requiresDatePeriod: true`, `date`
    is the order day; Walmart keeps 180 days of orders). `sku`, `quantity`,
    `item_price_value`, `item_shipping_price_value` (the shipping the buyer paid, empty
    when none: read it as 0). `item_price_value` is the price of the whole line: three
    units at $12.50 read 37.50. So the **unit price** of a day or of a period is the
    sum of `item_price_value` divided by the sum of `quantity`. The **order-line
    value** is `item_price_value` plus `item_shipping_price_value`: on one account it
    equalled `authorized_sales_value` to the cent in every week without refunds, on
    another the two stayed within about 3% for the account and 10% for a SKU, in both
    directions. A line keeps its value when it is refunded or cancelled later, and lines
    cancelled before Walmart counted the order are in it too.
  - `walmart_listings` - the catalog, one row per SKU, the state now, read four times
    a day. `sku`, `product_name`, `published_status` (`PUBLISHED`, `UNPUBLISHED` seen),
    `lifecycle_status` (`ACTIVE`, `RETIRED`, `ARCHIVED` seen; the last two are an offer
    that ended), `availability` (`In_stock`, `Out_of_stock`), `dt_updated` (when
    DataDoe read the row, UTC).
  - `walmart_unpublished_items` - Walmart's list of the items unpublished in the last
    90 days, one row per SKU: `sku`, `unpublish_reasons` (a code such as `END_DATE`),
    `unpublished_date` (`YYYY-MM-DD`). An item unpublished earlier is not on it. Empty
    for an account with none.
  - `walmart_wfs_inventory` - WFS stock, one row per SKU, the state now: `sku`,
    `stock_status` (`In Stock`, `At Risk`, `Out of Stock`, `New To WFS`, `Long Term Out
    of Stock` seen), `available_units`, `inbound_units`, `out_of_stock_date`
    (`YYYY-MM-DD`, often empty). Empty for a seller without WFS; a seller-fulfilled SKU
    has no row.
  - `walmart_listing_quality_report` - Walmart's listing quality report, one row per
    published offer and snapshot day (`requiresDatePeriod: true`; `date` is the
    snapshot day, and not every day has one). Used for two keys inside `extra_columns`,
    a **JSON string** whose values are all strings: `days_instock_last_7days` and
    `days_published_last_7days`, Walmart's own count for 7 days up to the snapshot.
    Walmart does not say which 7 days exactly, so print the count with the snapshot
    day, as Walmart's: on one account an item with no visit and no order on more than
    half of the week read 7 days in stock, and another read 0 while one unit was on
    hand. An unpublished item has no row.
  - `walmart_buybox` - Walmart's Buy Box report, one row per offer that is published
    and in stock, the state when it was read, once a day: `sku`,
    `is_seller_buy_box_winner` (`Y` / `N` as text), `seller_item_price_value`,
    `buy_box_item_price_value`, `dt_updated`.
  - `walmart_pricing_insights` - one row per published SKU and day it was read
    (`requiresDatePeriod: true`): `date`, `sku`, `buy_box_win_rate` (percent as text:
    `100`, `0`, `42.5`), `inventory_count` (the units Walmart can sell that day, from
    WFS or from the seller's own stock; 0 on every offer the catalog read as out of
    stock, on two accounts). It is the only stock history in the data. Its history
    starts on the day DataDoe first read it for the account, which was weeks after the
    connection on one account, and a day can lack SKUs. An offer with no stock keeps a
    win rate: for the win rate use only the rows with `inventory_count` above 0.
- A source with `enabled: false` was switched off by the user: say which table is off
  and what the report loses without it. `accessAllowed: false` means your role cannot
  read the table: say so. Without `walmart_item_performance` there is no report. Every
  other table only adds evidence: without it the causes it would name stay unknown.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). Pass the name the user gave as `query` when there is one;
   otherwise read every page (10 accounts a page) before saying that there is no
   Walmart account or asking which one. No Walmart account: say so and stop. Several:
   ask which one; the report covers one seller. On `walmartSellerConnection`,
   `needsReauthorization: true` means the data stopped updating and an
   `initialLoadStage` other than `COMPLETE` means the first load is still running: say
   either before any number.
2. `exports_sources_get` -> resolve the eight tables above, one call per table name with
   `pageSize` 2. Take the candidate whose `tableName` equals the name and read `enabled`
   and `accessAllowed` on that one.
3. **The limits of the sales history.** `exports_source_get` on
   `walmart_item_performance`: an `initialLoadProgress` below 100 means the history is
   still loading - keep the percentage for the report. Then `exports_create` on the
   table, `from` = today minus 729 days, `to` = today, no filter, no `groupBy`,
   aggregations `min(date)` as `first_day` and `max(date)` as `last_day`, `columns` =
   the two aliases, JSON, `limit 1`. No `last_day`: the table holds no day for this
   account - say so and stop.
4. **Set the periods.** Recent period = `last_day` minus (`n` - 1) days up to
   `last_day`. Prior period = the `n` days right before it. Then
   check:
   - **Lag** = today minus `last_day`, in days. 5 or more: the sales data is stale -
     lead the report with it (Configuration, thresholds).
   - The prior period starts before `first_day`: lower `n` to the largest multiple of
     7 for which both periods fit and say so in the report. Fewer than 7 days each: say
     that the history is too short to compare two periods, and stop.
   - `n` is not a multiple of 7: say that the two periods do not hold the same
     weekdays.
5. **Is traffic readable?** `exports_create` on `walmart_item_performance`, `from` =
   the first day of the prior period, `to` = the last day of the recent period, two
   filter rules - `authorized_orders` `=` `0` and `total_product_visits` `>` `0` - no
   `groupBy`, aggregation `count(sku)` as `view_only_rows`, `columns` = the alias, JSON,
   `limit 1`. Above 0: **traffic is readable**. 0: the account's report has no row for
   a day with visits and no order - traffic and conversion are not split for any SKU
   (rule 5), and the report says so.
6. **Days with data.** `exports_create` on `walmart_item_performance`, `from` = the first
   day of the look-back, `to` = the last day of the recent period, `groupBy [date]`,
   aggregations `count(sku)` as `sku_rows`, `sum(gmv_value)` as `net` and
   `sum(authorized_orders)` as `orders`, `columns` = `date` and the three aliases, CSV,
   `orderByColumn date`. A day with no row is missing from the file. Count the days with
   a row in each period and list the days without one. The sums of `net` per period must
   equal the account's net sales of step 7; when they do not, say so and go on with step
   7. **By week** = the sums of 7 days each, counted back from `last_day`, the last 12
   weeks at most, whole weeks only: of `net` for the account here, of the orders per SKU
   in step 10. How to read a day without a row:
   - Traffic is readable: not one SKU had a visit that day. That is a day missing
     from the data, not a quiet day: name the days and mark the comparison
     **provisional**.
   - Traffic is not readable: the account export of step 14 tells. No order line on
     that day: it was a quiet day, print it as such. Order lines on it: the day is
     missing from the sales data, the comparison is **provisional**.
7. **Totals per SKU.** Two exports on `walmart_item_performance`, one per period
   (`from` and `to` = the period), `groupBy [sku]`, aggregations `sum(gmv_value)` as
   `net`, `sum(authorized_sales_value)` as `placed`, `sum(cancelled_sales_value)` as
   `cancelled`, `sum(refunded_sales_value)` as `refunded`, `sum(authorized_orders)` as
   `orders`, `sum(authorized_units)` as `units`, `sum(total_product_visits)` as
   `visits`, `sum(product_level_pageviews)` as `page_views`, `sum(total_ly_gmv_value)`
   as `ly_net`, `columns` = `sku` and the nine aliases, CSV, `limit 5000`,
   `orderByColumn sku`, no filter. A SKU with no row in a period has 0 in every column
   of that period. The account's figures are the sums over all SKUs.
8. **Moves, floor and lists.** Per SKU, with A for the prior and B for the recent
   period:
   - move = `net` B - `net` A;
   - orders placed part = `placed` B - `placed` A;
   - cancellations part = `cancelled` A - `cancelled` B;
   - refunds part = `refunded` A - `refunded` B.
   The three parts add up to the move. A part is its effect on net sales: a plus under
   cancellations or refunds means fewer of them. Compute the floor from the account's
   net sales. The movers are the SKUs whose move is at or beyond the floor, up or
   down. Sort the decliners by the money lost and the gainers by the money gained, and
   list up to 10 of each. Keep for the report: the movers beyond the 10 listed, per
   direction; the SKUs under the floor, per direction; and the number of SKUs whose
   move is exactly 0. **No movers:** there are no listed SKUs; run step 9 and, for
   its candidates only, steps 10, 12 and 13, and the account export of step 14, then
   report with the short form.
9. **Dark at the end: the candidates.** Two exports on `walmart_item_performance`,
   `groupBy [sku]`, CSV, `orderByColumn sku`:
   - `from` = the first day of the look-back, `to` = the last day of the recent period,
     two filter rules with the combinator `or` - `authorized_orders` `>` `0`,
     `total_product_visits` `>` `0` - aggregation `max(date)` as `last_active`,
     `columns` = `sku` and the alias;
   - `from` and `to` = the look-back, no filter, aggregation `sum(gmv_value)` as
     `net_before`, `columns` = `sku` and the alias. No look-back: skip it.

   The **sales pace** of a SKU is the largest of `net` A, `net` B and `net_before` x `n`
   / the days of the look-back. A **candidate** is a SKU that is not listed, has a sales
   pace at or above the floor, and whose `last_active` is 3 or more days before
   `last_day`. Step 10 tests the candidates.
10. **Daily rows** of the listed SKUs and the candidates. `exports_create` on
    `walmart_item_performance`, `from` = the first day of the look-back (of the prior
    period when there is none), `to` = the last day of the recent period, filter `sku
    in` those SKUs, columns `date`, `sku`, `product_name`, `authorized_orders`,
    `total_product_visits`, CSV, `limit 5000`, `orderByColumn date`. More than 5,000
    rows expected (SKUs times days): split the SKUs over several exports. Per SKU:
    - **order days** = the days with `authorized_orders` above 0. The **last order** is
      the latest of them in these rows.
    - **off days**, per period. When traffic is readable: the days with no row, or with
      a row whose `total_product_visits` and `authorized_orders` are both 0. When it is
      not: the days that are not order days. Keep them as dates, and keep the longest
      run of off days in a row, per period.
    - **dark at the end**, **dark since** and the **stray days** (Configuration,
      thresholds), over all these rows. When traffic is not readable this holds only
      if, in addition, `{why}` is not `cause unknown`: decide it after step 13.
    - the orders **by week** (step 6).
    - **visited and not ordered**, only when traffic is readable and the SKU has 10 or
      more orders in the prior period: the last 2 or more days of the recent period,
      counted back from `last_day`, that each have visits and no order.
    - **uneven period** (Configuration, thresholds), per period. A day without a row
      counts as a day with 0 orders, in the median too. It is printed only for a SKU
      whose levers are computed in step 15.
    The candidates that are dark at the end by their days go on to steps 12 and 13 with
    the listed SKUs, and into the section "Dark at the end, not on the lists", the
    largest sales pace first. The other candidates are dropped.
11. **Earlier orders of the SKUs that started** (only when a listed SKU has no order in
    the prior period and orders in the recent one, and the prior period starts after
    `first_day`). `exports_create` on `walmart_item_performance`, `from` = the later of
    `first_day` and the first day of the prior period minus 180 days, `to` = the day
    before the prior period, two filter rules - `authorized_orders` `>` `0` and `sku
    in` those SKUs - `groupBy [sku]`, aggregation `max(date)` as `last_order_before`,
    `columns` = `sku` and the alias, CSV. A SKU with a row is **back on sale**; a SKU
    without one is a **new item** as far as that look-back goes.
12. **The catalog now**, for the listed SKUs and the dark candidates. Three exports
    with the filter `sku in` those SKUs and the columns from Configuration:
    `walmart_listings`, `walmart_wfs_inventory` and `walmart_unpublished_items`. Per
    SKU the **state now** is, in this order: `no longer in the catalog` (no row in
    `walmart_listings`); `unpublished` (`published_status` is not `PUBLISHED`); `out of
    stock` (`availability` is `Out_of_stock`); otherwise `published and in stock`. The
    product name of the report is `product_name` of `walmart_listings`; for a SKU
    with no row there, the name of its latest row in step 10. Keep the time of the
    read (the latest `dt_updated` of the `walmart_listings` rows).
    Then Walmart's own in-stock count: `exports_create` on
    `walmart_listing_quality_report`, `from` = `last_day`, `to` = today, `sku in` the
    same SKUs, columns `date`, `sku`, `extra_columns`, CSV. Per SKU take the earliest
    snapshot in the file and parse `extra_columns`. No row: no count for that SKU.
13. **Buy Box and stock by day.** Two exports with `sku in` the same SKUs:
    `walmart_buybox` with the columns from Configuration, and
    `walmart_pricing_insights`, `from` = the first day of the prior period, `to` = the
    last day of the recent period, columns `date`, `sku`, `buy_box_win_rate`,
    `inventory_count`, CSV. From the second, per SKU and period:
    - the **snapshot days** (the days with a row) and, of them, the **days at zero
      stock** (`inventory_count` = 0), and the units on the first and on the last
      snapshot day of the two periods together;
    - the **average win rate** over the snapshot days with `inventory_count` above 0,
      and how many such days there are. A period with no such day has no win rate.
    For the header keep the number of days with any row, per period.
14. **Order lines.** Two exports on `walmart_order_items`, `from` = the first day of the
    prior period, `to` = the last day of the recent period, CSV, `orderByColumn date`.
    Both have the aggregations `sum(item_price_value)` as `items_value` and
    `sum(item_shipping_price_value)` as `shipping_value`:
    - the account: no filter, `groupBy [date]`, `columns` = `date` and the two aliases;
    - the listed SKUs: `sku in` them, `groupBy [date, sku]`, and `sum(quantity)` as
      `qty` too, `columns` = `date`, `sku` and the three aliases. Per SKU and period:
      the units, the unit price, and the lowest and the highest unit price of a day.

    Per period, for the account and for each listed SKU, the **order-line value** is the
    sum of `items_value` and `shipping_value`. When `placed` is 10% or more under it in
    a period (Configuration, thresholds), Walmart took refunds or cancellations off the
    order day, and the orders placed part is split:
    - ordered part = order-line value B - order-line value A;
    - order-day part = (order-line value A - `placed` A) - (order-line value B - `placed`
      B).

    The two add up to the orders placed part. No order line in a period: no unit price
    for it, and no split when the SKU had orders there.
15. **Name the cause** of every listed SKU: go down the cause table and stop at the
    first test that holds. How to run the tests:
    - **Off days** (causes 4 and 5). Both conditions of the table must hold: the
      difference in off days, and the run. When traffic is not readable an off day is
      only a day without an order, which a slow SKU has all the time: there a decliner
      went dark only if, in addition, `{why}` is not `cause unknown`, and cause 5 is not
      tested.
    - **Why** (causes 2 and 4): the `{why}` list under the cause table, from the state
      now (step 12), the days at zero stock in the recent period (step 13) and Walmart's
      count (step 12).
    - **Which part leads** (cause 6). Take the parts of step 8, with the orders placed
      part replaced by the ordered part and the order-day part when step 14 split it.
      The part with the largest value in the direction of the move leads: the most
      negative part of a decliner, the most positive part of a gainer. On a tie the
      orders lead, then refunds, then cancellations. Orders placed, or ordered, leads:
      go on to the levers. Any other part leads: that is the cause.
    - **Levers** (causes 7 to 12), for a SKU with orders in both periods whose orders
      lead. Below, `value` is `placed`, or the order-line value when step 14 split the
      SKU (then `units` are the units of the order lines), and "the move in orders" is
      the move of that value. Fewer than 10 orders in
      each period: the cause is `too few orders to say`. `value` or `units` at 0 in a
      period: `cause unknown`. Otherwise:

      ```
      R            = value B / value A
      lever of x   = (value B - value A) x ln(x B / x A) / ln(R)
                     (when value B equals value A: value A x ln(x B / x A))

      traffic          x = visits
      conversion       x = orders / visits
      units per order  x = units / orders
      sales per unit   x = value / units
      orders           x = orders          (= traffic + conversion)
      ```

      The levers add up to the move in orders; a difference of a cent is rounding.
      Use traffic and conversion when traffic is readable and the SKU's visits are
      usable in both periods; otherwise use the one lever `orders` and say which check
      failed. The main lever is the one with the largest value in the direction of the
      move in orders.
    - **Mixed** (cause 9): the levers line shows what moved; no single lever is named.
    - **Buy Box** (cause 10): the main lever is conversion or orders, both periods
      have an average win rate, and it moved by 10 points or more in the direction of
      the move.
    - **Price** (cause 11): the main lever is sales per unit, both periods have a unit
      price, and it moved by 1% or more in the direction of the move. With a unit price
      that moved by less, or the other way, the label is `sales per unit (not the item
      price)`: the buyers paid more or less shipping, or Walmart took refunds under the
      10% of step 14 off the order day. With no unit price in a period the label is
      `sales per unit (unit price not available)`.
16. **Similar names.** Compare the name of every listed decliner with cause 2 or 4 with
    the name of every listed gainer, and the name of every SKU of the dark section with
    every listed SKU that has orders in the recent period and is not dark at the end.
    Turn a name into words: split it on spaces, strip from each piece every character
    that is not a letter or a digit, drop the empty pieces, lower-case the rest. Two
    names are similar when their first six words are equal; a name with fewer than six
    words has no similar names. This is a name match and nothing more: it finds a SKU
    that replaced another and it also finds another size of the same product. Decliners
    with other causes are not compared: a drift between two variants on sale is not a
    replacement.
17. **Roll up and report.** The account's move and its three parts; the last-year
    figures (`ly_net` summed per period); how many movers went each way and what share
    of the money the three largest hold; then the lists and the dark section, in the
    output format.

## Output format

Leave out a part in `{ }` when its condition does not hold. After a count of 1 write
the singular ("1 day", "1 SKU"). Print the first 100 characters of a longer product name
and add "...". A list of days is printed as dates and ranges, in order: "12-22, 12-25 to
12-27"; with more than 8 entries print the first 4, "...", and the last 4. `{$}` of a
lever or a part is a move and carries its sign.

```
Walmart Sales Movers: {account} | {B first day} to {B last day} vs {A first day} to {A last day} ({n} days each)
Sales data: {first_day} to {last_day}, {lag} days behind today{ · STALE: nothing newer than {last_day}}{ · history still loading ({p}%): days before {first_day} can still arrive}{ · periods cut to {n} days: the history starts on {first_day}}{ · the periods do not hold the same weekdays}
Days with data: {a} of {n} in the prior period, {b} of {n} in the recent one{ · PROVISIONAL: no row at all on {days}}{ · no row on {days}: no order on those days in the order lines either}
Net sales: {net A} -> {net B} ({move}, {pct}) = orders placed {part} · cancellations {part} · refunds {part}
{Orders placed split: ordered {part} ({lines A} -> {lines B} in the order lines) · refunds and cancellations taken off the order day {part} ({gap A} -> {gap B})}
A year earlier, same weekdays (Walmart's figures): {ly A} -> {ly B} ({pct}){ - {season sentence}}
Movers: {m} of {k} SKUs moved by {floor} or more: {d} down{ ({sum})}, {u} up{ ({sum})}{ · the 3 largest decliners hold {s}% of all the money lost}{ · the 3 largest gainers hold {s}% of all the money gained}
Net sales by week, the last {w} weeks: {$}, {$}, ... {$}
Traffic: {readable - traffic and conversion are split | not readable - this account's report has no row for a day with visits and no order, so traffic and conversion stay one lever, "orders"}
Buy Box and stock history: {x} snapshot days in the prior period, {y} in the recent one{ - none in {the prior period | the recent period | both}: a Buy Box loss or win cannot be dated}

DECLINERS (by money lost)
  {sku} | {product} | {net A} -> {net B} | {move} ({pct}) | cause: {cause}
    Parts: orders placed {part} · cancellations {part} · refunds {part}
    {Orders placed split: ... as in the header, for the SKU}
    {Levers{ of the ordered part}: traffic {$} (visits {a} -> {b}) · conversion {$} ({a}% -> {b}%) · units per order {$} ({a} -> {b}) · sales per unit {$} ({$a} -> {$b}) | Orders: {a} -> {b}{ - too few to split}}
    {evidence lines, see below}
    Next: {next}
  {+{k} more movers down, together {sum}}

GAINERS (by money gained)
  {same lines}
  {+{k} more movers up, together {sum}}

DARK AT THE END, NOT ON THE LISTS
  {sku} | {product} | {net A} -> {net B}{ | {net_before} in the {d} days before the prior period}
    {the dark line, the now line, the stock line, the similar name line}
    Next: {next}
  {+{k} more}

Under the floor: {k} SKUs down{, together {sum}} · {k} SKUs up{, together {sum}}{ · {k} SKUs with no net move}
Catalog read {time}{ · Buy Box report read {time}}. Sales are net of the cancellations and refunds booked in the same days. A part is its effect on net sales: a plus under cancellations or refunds means fewer of them.{ On this account Walmart takes most refunds and cancellations off the day of the order.}{ Walmart's out-of-stock date and in-stock count are printed as Walmart gives them and can disagree with the order days.} No forecast.
```

How to fill the lines:

- **Header.** `{account}` is the account's `name`. `{pct}` is the move divided by the
  figure of the prior period; when that figure is 0 or negative print `n/a`. `{k}` in
  the movers line is the number of SKUs with a row in either period, `{d}` and `{u}`
  count the movers and `{sum}` adds up their moves; a direction with no SKU prints its
  count alone ("0 up"), here and in the "Under the floor" line. The share of the 3
  largest decliners is their moves divided by the moves of all SKUs that declined,
  movers or not; print it only when more than 3 movers declined. The same for the
  gainers. The "no net move" part is printed when at least one SKU has a move of
  exactly 0, the sentence on Walmart's date and count when a Now line is printed, the
  one on refunds when step 14 split the account.
- **Days with data.** The PROVISIONAL part names the days step 6 found missing, the "no
  row on" part the quiet days of an account whose traffic is not readable.
- **Net sales by week.** Oldest week first, whole dollars. The last week is the last 7
  days of the recent period.
- **Orders placed split.** In the header when step 14 split the account, under a SKU
  when it split that SKU. `{gap}` is the order-line value minus `placed` of the period.
- **A year earlier.** Both sums 0: print "A year earlier: no figures - Walmart reports
  no sales on the same days a year before" and nothing else on that line. The season
  sentence is added when the account's move and the last-year move have the same sign
  and the last-year move is 10% or more, in one of three forms. This year's percentage
  is between half and twice the last-year percentage: "the catalog moved the same way
  a year earlier: part of this move is the season". It is under half: "the catalog
  moved the same way a year earlier, and by more: this year's move is the smaller
  one". It is more than twice: "the catalog moved the same way a year earlier, but by
  less: the season explains only a part". When either percentage is `n/a`, no
  sentence.
- **Buy Box and stock history.** `{x}` and `{y}` are the days with any row in the
  `walmart_pricing_insights` export of step 13, per period. The "none" part is printed
  when either is 0.
- **Levers or orders.** The levers when they were computed (causes 9 to 12), "of the
  ordered part" when step 14 split the SKU, otherwise the orders of the two periods,
  with "too few to split" for cause 7. With one `orders`
  lever the line reads "Levers: orders {$} ({a} -> {b} orders; {reason}) · units per
  order {$} ({a} -> {b}) · sales per unit {$} ({$a} -> {$b})". The reason is "traffic
  not readable", "no visits in the {prior | recent} period", "{x} page views per visit in
  the {prior | recent} period" (one decimal; name both periods when both fail) or "page
  views per visit went from {x} to {y}".
- **Dates in a line.** A single day is `YYYY-MM-DD`, a day inside a list `MM-DD`.
- **Evidence lines**, in this order, each only when its condition holds:
  - Orders by week, for every listed SKU: "Orders by week, the last {w} weeks: {a}, {b},
    ... {z}", oldest first.
  - Off days, for causes 2, 4 and 5, and on an account with readable traffic for any
    listed SKU with 2 or more off days in a row in either period: "{No visit and no
    order | No order} on {b} of {n} days ({a} of {n} before){: {days of the recent
    period}}{ · before: {days of the prior period}} · last order {date}". "No order" is
    the form for an account whose traffic is not readable; there the line is also
    printed for a SKU that has an order on half or more of the days of a period and a
    run of off days as long as the off-day threshold.
  - Dark, for a listed SKU that is dark at the end: "Dark at the end: {no visit and no
    order | no order} since {the dark since day}{, apart from {stray days}}".
  - Visited and not ordered: "Visited and not ordered on the last {k} days ({days}):
    {v} visits, no order".
  - Uneven period, for a SKU whose levers were computed: "Uneven: {k} days of the
    {prior | recent} period hold {s}% of its orders ({days}) · on its other days {x}
    orders a day, against {y} in the {recent | prior} period". `{k}` and `{days}` are
    the spike days, `{y}` is the average of the other period, without its spike days
    when it is uneven too. One line per uneven period.
  - Now, for causes 2 and 4 and for any listed SKU whose state now is not published
    and in stock: "Now: {state}{ ({lifecycle_status})}{ since {unpublished_date}
    ({unpublish_reasons})}{ · WFS: {stock_status}, {available_units} available,
    {inbound_units} inbound{, out of stock since {out_of_stock_date} (Walmart's
    date{, after the last day of this data}); {regular sales ended {date} | last order
    {date}}}}{ · Walmart's count for 7 days up to {snapshot day}: {x} in stock, {y}
    published}". The lifecycle part is printed when the state is unpublished; the
    "since" part when the SKU has a row in `walmart_unpublished_items`, and "not on
    Walmart's list of the last 90 days" for an unpublished SKU without one; the WFS part
    when it has a row in `walmart_wfs_inventory`, with the out-of-stock date when that
    is filled. Next to that date stands the day the regular sales ended when the SKU is
    dark at the end, otherwise its last order of step 10. Walmart's count is printed
    when the SKU has a listing quality row. On a listed SKU with any other cause than 2
    or 4 end the line with "- the state now, not the cause shown here".
  - Stock by day, for causes 2, 4 and 5, for any listed SKU whose state now is out of
    stock, and for a decliner whose main lever is orders, when the SKU has a snapshot
    day in either period: "Stock on the snapshot days: 0 units on {b} of {y} days in the
    recent period ({a} of {x} before) · {u1} units on {first snapshot day} -> {u2} on
    {last snapshot day}". A period with no snapshot day prints "no snapshot day {in the
    recent period | before}" instead of its count.
  - Started, for cause 3: "No order in the prior period · {last order before that:
    {date} | no order in the {d} days before it | no history before the prior
    period}", where `{d}` is the number of days read in step 11.
  - Buy Box, for a SKU whose cause names conversion or orders, or whose main lever is
    one of them. Both periods have a win rate: "Buy Box win rate {a}% -> {b}% ({x} and
    {y} days with stock)", the days of step 13 for this SKU. One has: "Buy Box: win rate
    {a}% in the {prior | recent} period ({x} days with stock), none in the {recent |
    prior} one · {now}". None has: "Buy Box: no win rate inside the periods · {now}".
    `{now}` is "on {time of the Buy Box report}: {holds it | does not hold it: your {$p}
    vs the winner's {$q} | no Buy Box row} - this says nothing about the periods".
  - Unit price, for a listed SKU with order lines in both periods, in two cases: its
    main lever is sales per unit; or it has 10 or more orders in each period and either
    its unit price moved by 1% or more or, when its levers were computed, its sales per
    unit lever is in absolute value 10% or more of the move in orders. The line: "Unit
    price in the order lines {$a} -> {$b} ({pct}) · by day {$min} to {$max} before,
    {$min} to {$max} now". When it moved by less than 1% add "- no price change: what
    moved is the shipping buyers paid{, or refunds taken off the order day}"; leave the
    last part out when step 14 split the SKU or when `placed` is within 1% of the
    order-line value in both periods. A SKU whose main lever is sales per unit and that
    lacks order lines in a period: "Unit price: no order lines in {the prior period |
    the recent period | the two periods}".
  - A year earlier, when the SKU's last-year sum is not 0 in at least one period: "A
    year earlier {ly A} -> {ly B}".
  - Similar names (step 16), on every SKU that has one, all of them on one line:
    "Similar name: {sku} ({its move}), ... - together {sum}. A replacement, or another
    size?". `{sum}` is the move of this SKU plus the moves of all SKUs named. In the dark
    section leave out "together {sum}".
- **Next** is a list of items joined with " · ". A decliner with no item prints "none", a
  gainer "none - a gain".
  1. By cause, for a decliner:
     - `stopped selling` or `went dark` with `unpublished` -> "Walmart Unpublished Items
       Check: Walmart's reason and the fix, and whether the offer ended on purpose";
     - with either form of `out of stock` -> "restock; for a WFS item run Walmart WFS
       Restock Priority Alert";
     - with `cause unknown` -> "find out what happened on the days it was off: the data
       holds no publish history{, and stock only on the snapshot days | and no stock
       history for these days}". When the header carries a season sentence, the
       account's net sales fell and the SKU is dark since a day of the recent period,
       add "; the whole catalog moved {pct} in the same days, so days without a visit can
       be the season". When it was unpublished after it stopped, add an item: "to sell it
       again: Walmart Unpublished Items Check";
     - causes 1 and 6 -> "the reasons are in Seller Center; this skill does not read
       them";
     - `Buy Box` -> "Walmart Buy Box Win-Back";
     - `price` -> "the average price paid moved: a price change, or a deal inside one of
       the periods (see the range by day) - confirm it was meant";
     - cause 12 with traffic as main lever -> "search rank and ads were not checked
       here; for the listing itself run Walmart Listing Quality Score Booster";
     - cause 12 with conversion as main lever -> "the offer: price, Buy Box, reviews and
       content - Walmart Listing Quality Score Booster". When the unit price rose by 1%
       or more put "the price went up while conversion fell: check the price first; " in
       front;
     - cause 12 with orders as main lever -> "fewer visits and a lower conversion cannot
       be told apart here: check the listing{, the price}{, the Buy Box}{, the stock}",
       naming of the last three only those that no line above shows as unchanged or in
       stock;
     - `traffic and conversion` -> both texts;
     - every other cause -> no item.

     For a gainer: `price` -> the same text; every other cause -> no item.
  2. With the catalog. When the season sentence is the first form ("part of this move is
     the season") and the SKU has cause 9 or 12, no uneven period, moved in the direction
     of the account, and its `{pct}` is no more than 10 points beyond the account's
     `{pct}`, the item of point 1 is replaced by "none - it moved with the catalog ({pct}
     now, {last-year pct} a year earlier)". A SKU whose `{pct}` is `n/a` keeps its own
     item.
  3. Cause 6, when the orders placed part (the ordered part when it was split) moved
     the other way by the floor or more: "what shoppers ordered moved the other way
     ({part}): look at that first".
  4. A gainer, when `n` is 14 or more and its last 7 days had at most half the orders of
     an average week of the rest of the recent period (10 or more a week): "the last 7
     days had {x} orders, against {y} a week before that in the period (the account: {a}
     against {b}) - check whether the gain is over".
  5. When the Now line ends with "the state now, not the cause shown here": "it is {out
     of stock | unpublished} now - {the text of that state in point 1}".
  6. When point 5 did not apply, for a SKU with causes other than 2 and 4 that has a
     "Dark at the end" line, or for any SKU with a "Visited and not ordered" line:
     "check that it can be bought: stock, Buy Box, listing".
- **Dark at the end, not on the lists.** The SKUs of step 10, 5 at most, the largest
  sales pace first, then the count of the rest. `{net_before}` is printed when there is a
  look-back. The dark line ends with " · last order {date}" here. The now line is always
  printed, without the ending about the cause. The Next is the text of `{why}` in point
  1. No such SKU: print "none among the SKUs that sold since {first day of the
  look-back}; a SKU that stopped earlier is not checked".
- **An empty list.** "none" under the heading; when SKUs moved that way under the
  floor, "none at or above the floor".
- **No movers** (short form): the header lines with "Movers: none - no SKU moved by
  {floor} or more" in place of the movers line, then the dark section, the "Under the
  floor" line and the last line. No lists.
- **Last line.** `{time}` is the read time of step 12; the Buy Box part is printed
  when the `walmart_buybox` export has a row, with its latest `dt_updated`. When no
  SKU of the report has a catalog row, write "Catalog read: no row for these SKUs".

**The year-ago form.** For "the same week a year ago", or any question that compares the
recent period with the same days of last year. Walmart gives last year's net sales per
SKU for the same weekdays, 364 days back, and nothing else, so this form has no causes.
Run steps 1 to 4 (step 4 for the recent period only), the recent period's export of step
7, step 8 with A = `ly_net` and B = `net` of that one export, and the `walmart_listings`
export of step 12 for the names and the state now. All `ly_net` at 0: say that Walmart
reports no sales on those days and stop.

```
Walmart Sales Movers: {account} | {B first day} to {B last day} vs the same weekdays a year earlier
{the "Sales data" line}
Net sales: {ly} a year earlier -> {net} ({move}, {pct})
{the "Movers" line}

DECLINERS (by money lost)
  {sku} | {product} | {ly} -> {net} | {move} ({pct}){ | now: {state}}
GAINERS (by money gained)
  {sku} | {product} | {ly} -> {net} | {move} ({pct}){ | no sales in those days a year earlier}

{the "Under the floor" line}
Last year's figures are Walmart's, net of refunds and cancellations. They hold no orders, visits or prices, so this comparison names no cause. Ask for the last 7 or 28 days against the ones before to see why a SKU moved.
```

## Worked example (illustrative)

A seller asks why Walmart sales fell last week. The sales table ends three days ago, so
the report compares the seven days up to that day with the seven before, and says which
days. Net sales went from $18,400 to $15,100, a move of -$3,300: orders placed -$2,500,
cancellations +$100, refunds -$900. A year earlier the catalog moved by -2% between
the same weeks, so this is not the season. 9 of 64 SKUs moved by $184 or more, 6 down
and 3 up, and the three largest decliners hold 71% of the money lost.

The first decliner lost $1,400. It had no visit and no order on the last four days of
the week, after seven full days before, and the catalog says it is out of stock: the
cause is `went dark - out of stock`, with the four days, its last order day and
Walmart's out-of-stock date next to it, and no "traffic" label. The second lost $900
with the same orders as before: its refunds went from $60 to $940, so the cause is `more
refunds`, and the orders line shows 118 -> 117. The third lost $600 on orders placed:
visits held, conversion fell from 12.4% to 8.1%, and the win rate inside the two weeks
went from 96% to 58%, so the cause is `Buy Box` and the next step is the Buy Box skill.
A fourth SKU shows sales per unit down by 6%, but the unit price in the order lines did
not move: fewer buyers paid for shipping. It is labelled `sales per unit (not the item
price)`. A fifth lost $500 against a prior week in which three days held 70% of its
orders: the cause reads `traffic (uneven prior period)`, and the line under it shows 11
orders a day outside the spike against 12 now, so nothing much changed. The largest
gainer had no order in the prior week and its last order before that was a month ago:
`back on sale`. One decliner was dark on three days and is published and in stock today,
with 7 of 7 days in stock by Walmart's count: `went dark - cause unknown`, with the
three days.

Under the lists the report names one more SKU. It sold $6,200 in the four weeks before
the two compared ones, stopped on the first day of the prior week and sold almost
nothing in either, so it is no mover. It is out of stock.

## Quality self-check

- Did I read `first_day` and `last_day` first, end the recent period on `last_day`, and
  print the days of both periods?
- Did I say so when the sales data is stale, the history is still loading, the periods
  were cut, or a day has no row at all?
- Did I rank by the move in dollars, in both directions, and apply the floor?
- Did I print the three parts of every listed move, and name refunds or cancellations
  when that part leads, instead of running the levers?
- Did I compare orders placed with the order lines, for the account and per SKU, and
  split the part where refunds were taken off the order day?
- Did I sum every column without a filter on `gmv_value`?
- Did I test whether traffic is readable for the account, and whether each SKU's visits
  are usable, before splitting traffic from conversion?
- Did I compute conversion as orders divided by visits over the period, and leave
  Walmart's conversion columns alone?
- Did I call a move in sales per unit a price move only when the unit price in the
  order lines moved by 1% or more, and print the range of the price by day?
- Did I count the off days before reading any rate, print them as dates, and name a
  dark SKU by its stock and its listing instead of calling it traffic?
- Did I call a SKU dark or back on sale only for a run of off days, not for single days
  without a row?
- Did I look for the SKUs that are dark at the end among all SKUs, the 28 days before
  the prior period included, not only among the movers?
- Did I print Walmart's out-of-stock date as Walmart's date, with the day the regular
  sales ended, or the last order, next to it?
- Did I name `unpublished` or `out of stock` only when it did not come after the stop?
- Did I name the Buy Box only with a win rate inside both periods, and print the
  state of the Buy Box report as saying nothing about the periods?
- Did I print the last-year figures and the season sentence that fits, and the orders by
  week of every listed SKU?
- Did I say in the cause when a period was uneven, and print the orders a day outside
  the spike?
- Did I give no levers to a SKU with fewer than 10 orders in each period?
- Does every cause have a figure next to it, and did I write "cause unknown" where the
  data does not say why a SKU went dark?
- Did I give a gainer no fix, and say when its last 7 days had lost the gain?
- Did I answer a year-ago question with the year-ago form, without causes?
- Did I avoid every forecast and every estimate of sales to win back?

## Common mistakes

- Ending the recent period yesterday - the sales table is two or three days behind, so
  the last days read as zero and every SKU looks like a decliner.
- Comparing a full period with one that starts before the history does - every SKU
  looks like a gainer.
- Ranking by percent - SKUs that sell once a week fill the list.
- Reading a fall in net sales as fewer orders. Net sales fall when refunds rise, with
  the same orders.
- Reading "refunds $0.00" as no refunds. On some accounts Walmart takes them off the
  order day, and they hide in orders placed.
- Summing only the rows with `gmv_value` above 0 - that drops the refund days and
  overstates sales.
- Calling a SKU that was dark for half the week a traffic problem.
- Looking for stopped SKUs only among the movers - a best seller that stops half-way
  through the period, or as the prior one began, can stay under the floor.
- Counting single days without a row as days off sale - a slow SKU has them all the
  time.
- Reading the last order day as the day a SKU stopped - it can be a single order a
  week after the daily sales ended.
- Splitting traffic from conversion on an account whose report has no row for a day
  with visits and no order - visits then follow the orders by construction.
- Trusting visits that are far apart from page views.
- Averaging Walmart's daily conversion rate, or reading 0.17 as 0.17%.
- Calling a move in sales per unit a price change. It holds the shipping the buyer
  paid, and on some accounts the refunds.
- Reading a deal week inside one period as a new price, or as a lasting change in
  conversion.
- Dividing sales by `total_units` - that column is net of refunds and can be negative.
- Dating a stock-out by `out_of_stock_date`.
- Naming a lost Buy Box from today's Buy Box report - it says who holds it now, not
  during the period.
- Reporting a drop on every SKU in a holiday week as a catalog problem without looking
  at the last-year figures.
- Reading a missing row as missing data in a sum. A SKU has a row only when something
  was booked for it.
- Splitting a move of two orders into levers.
- Sending a gainer to a fix, or calling it a gain when its last week has lost it.
- Running the causes on two periods a year apart - "new item" and "back on sale" then
  name things that happened months ago.
- Calling an old SKU a loss and its replacement a win without saying that the two
  names match.
- Adding a forecast, or an estimate of what the fix is worth.

## Notes

- Read-only. It changes nothing on Walmart and starts no Action.
- Walmart US only. One seller per report.
- A SKU that stopped more than 28 days before the prior period is on no list and in no
  section: this report is about recent weeks. A SKU whose orders were all cancelled or
  refunded has no net move and is listed only when it is dark.
- Outside this skill: ads and search rank (traffic is measured, not explained), the
  reasons of returns and cancellations, and any price or stock decision. Where another
  Walmart skill holds the fix the report names it: Walmart Unpublished Items Check,
  Walmart Buy Box Win-Back, Walmart WFS Restock Priority Alert, Walmart Listing Quality
  Score Booster.
- A DataDoe skill, built on DataDoe `walmart_item_performance` (net sales, orders
  placed, cancellations, refunds, visits and last-year sales per SKU and day),
  `walmart_order_items` (the unit price), `walmart_listings`,
  `walmart_unpublished_items`, `walmart_wfs_inventory` and
  `walmart_listing_quality_report` (what the catalog says now), `walmart_buybox` and
  `walmart_pricing_insights` (the Buy Box and the stock by day).
