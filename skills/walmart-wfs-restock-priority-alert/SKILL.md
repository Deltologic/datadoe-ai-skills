---
name: walmart-wfs-restock-priority-alert
description: >-
  Rank the Walmart Fulfillment Services (WFS) items that are out of stock or will run out
  before a new shipment can be sold - with the pace each sells at on the days it was in
  stock, the days left, the latest day to ship for your lead time and how many units to
  send, next to Walmart's own suggested units, forecast and days of supply. Counts inbound
  units only when an open shipment backs them, checks every pace against the last 7 days
  of orders, Walmart's forecast and the last 180 days so that a peak month does not size
  the next shipment, and keeps never-launched and unpublished items off the lists. Live
  from DataDoe, read-only, Walmart US. Use for "WFS restock", "what is about to run out on
  Walmart", "Walmart days of supply", "how many units to send to WFS", "WFS out of
  stock", "WFS inventory health", or "Walmart stockout risk".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart WFS Restock Priority Alert
  access: read
  category: Inventory
  interface: mcp
  output: report
---

# Walmart WFS Restock Priority Alert

The WFS items that are out of stock or will run out before a shipment sent today can be
sold, most urgent first, with how many units to send and by when. One row per WFS SKU.
The selling speed is taken on the days the item was in stock, inbound units count only
when a shipment backs them, and Walmart's own suggested units stand next to the computed
quantity, labelled as Walmart's. Live from DataDoe, runs in chat, read-only: it creates
no inbound shipment.

## When to use this

- Weekly (or daily) WFS restock planning.
- Before a promotion or a peak season, and right after one.
- "What is about to run out" / "how much do I send to WFS".
- An item stopped selling and you want to know whether stock is the reason.
- Trigger phrases: "WFS restock", "what is about to run out on Walmart", "Walmart days of
  supply", "how many units to send to WFS", "WFS out of stock", "WFS inventory health",
  "Walmart stockout risk".

## The framework. Pace on in-stock days, inbound you can date, your lead time

1. **Sellable stock is `available_units`.** `walmart_wfs_inventory` holds one row per WFS
   SKU as it is now. Units can be on hand and still not sellable: `reserved_units`
   (customer orders placed, not shipped yet), `inventory_review_units` (Walmart's checks,
   which Walmart says typically take 24 to 48 hours) and `inventory_movement_units` (on
   the way between Walmart's fulfillment centers). Walmart's own days of supply and
   suggested units count available and inbound units only. This skill does the same and
   prints the rest in a note, so that you can lower a quantity yourself.
2. **The pace is taken on the days the item was in stock.** Walmart's inventory health
   file gives, per SKU, the units sold in its last 30 days and the number of those days
   the item was in stock at WFS. **In-stock pace** = units sold / in-stock days. Dividing
   by 30 is wrong for an item that ran out: on one account the best seller among the
   out-of-stock items had been in stock on about two thirds of the 30 days, and units /
   30 put its pace more than a third too low. The in-stock pace needs at least 7
   in-stock days and at least one unit sold.
   - With fewer than 7 in-stock days the last 30 days of WFS say nothing. Then the
     **order pace** is used, the higher of two readings of the order lines: the units on
     the SKU's WFS order lines of the last 180 days over the days from its first to its
     last WFS order (a span of at least 30 days and at least 10 units), and the units on
     its order lines of the last 30 days, shipped by WFS or from your own stock, over 30
     (at least 10 units). It is rough: days without stock lower it, a burst or a season
     inside the span raises it. Every row that uses it says so.
   - An item that was in stock on 7 days or more and sold nothing has no pace: its order
     history does not bring one back. It is named in a roll-up line. One exception: an
     item **down to its last units**, with fewer units available than its 180-day
     average sells in 7 days. Walmart counts a day with one unit left as a day in stock,
     so its in-stock days say nothing, and the order pace is used. On one account an
     item with a single unit left had no sale on 29 in-stock days while buyers went on
     ordering it and the orders were cancelled.
   - No pace, no computed quantity.
3. **Inbound units count only when a shipment backs them.** `inbound_units` is what
   Walmart still expects, not what is on a truck. On both test accounts every item with
   inbound units and a sales history owed them to a shipment delivered weeks earlier - a
   few units Walmart never booked in - and on one account an item that had never been
   in stock showed inbound units from a shipment four months overdue. So every SKU with
   inbound units is checked against the inbound shipment tables (workflow step 9): a
   shipment that is on its way, or was delivered in the last 14 days and still owes the
   SKU units, counts. Anything else does not count and is named in the report, with the
   reason.
4. **Sort every WFS row into one group, in this order.** The first rule that fits wins.
   - **Unpublished** - `publishing_status` of `walmart_wfs_inventory` is not
     `Published`. A shipment does not bring the item back; it has to be published first.
   - **Never launched** - `stock_status` is `New To WFS` and `available_units` is 0. The
     item was set up for WFS and has never been in stock. On one account nine in ten WFS
     SKUs were in this state. One roll-up line, never a list.
   - **Out now** - `available_units` is 0 and the item has a pace.
   - **Out of stock, no pace** - `available_units` is 0 and no pace. One roll-up line.
   - **Runs out before a shipment arrives**, **Ship soon**, **Covered** - items in stock
     with a pace, by their days left (rule 6).
   - **In stock, no pace** - `available_units` above 0 and no pace. One roll-up line
     that names the items.
5. **An empty WFS shelf is an out-now row, also when the offer still ships from your own
   stock.** When WFS runs out, an offer can go on selling seller-fulfilled. That does
   not make it a row to skip: on one account an offer that the catalog still read in
   stock sold a single unit from the seller's own stock in the ten weeks after WFS ran
   out, against dozens through WFS in the months before. Another offer did sell well
   that way - dozens of units in 30 days, none of them in Walmart's health file, which
   counts WFS units only. So the row stays in out now, its own-stock orders of the last
   30 days can set its order pace (rule 2), and a note says what shipped from your own
   stock. When the catalog reads the offer out of stock as well, your own stock is used
   up too, and the note says that. The report does not say such an offer is "not losing
   sales".
6. **Days left against your lead time.** `L` is the lead time in days: from the day you
   ship until the units can be sold at WFS (transit plus Walmart's receiving; add your
   supplier's time when you have to order the goods first). `C` is the cover in days you
   want left when the shipment has landed. **Stock** = `available_units` + inbound
   counted.
   - **Days left** = stock / pace, rounded down.
   - **Runs out before a shipment arrives** - stock / pace is under `L`. A shipment sent
     today is already late by `L` minus days left: the **days short**.
   - **Ship soon** - stock / pace is at least `L` and under `L` + 15, so the days left
     read `L` to `L` + 14. **Ship by** = today + (days left - `L`) days.
   - **Covered** - everything above: nothing to ship in the next 14 days.
   Decide the group in whole numbers, so that an item at exactly `L` days does not fall
   on the wrong side. A pace is a fraction, units / days (for the in-stock pace, units
   sold / in-stock days): under `L` when stock x days < `L` x units; under `L` + 15 when
   stock x days < (`L` + 15) x units.
7. **Units to send** = pace x `C` - the stock left when the shipment lands, rounded up,
   never below 0. **Stock left when the shipment lands** = stock - pace x `L`, never
   below 0. An item that is out, or runs out before the shipment lands, sells nothing
   in the gap: it lands on an empty shelf and gets pace x `C`. Sizing it with pace x
   (`L` + `C`) would land `L` + `C` days of stock instead of `C`. An item with stock
   left gets pace x (`L` + `C`) - stock. Work each quantity out as one fraction - for
   example units sold x `C` / in-stock days - and round up once at the end, before the
   pace itself is rounded for print.
8. **Walmart's own numbers stand next to it, as Walmart's.** `suggested_units` is
   Walmart's quantity. Walmart describes it as built on its sales forecast for the next
   8 weeks, the available units and the inbound units; on both test accounts it equalled
   the 8-week forecast minus available and inbound units, never below 0, on every row
   that had a forecast, and Walmart's days of supply was available plus inbound units x
   56 / the 8-week forecast on all rows but one. So Walmart's quantity holds no lead
   time and no cover of your choice: with a short cover it is the larger number, with a
   long one the smaller. The report prints both. Never print a computed quantity as
   Walmart's.
   - `suggested_units` 0 with an empty forecast is not "send nothing": Walmart had no
     forecast. Print "no forecast". On one account the best-selling out-of-stock item
     had no forecast and a suggested quantity of 0. A forecast of 0 is a forecast.
   - `days_of_supply` 0 with an empty forecast is not a reading either: Walmart has
     nothing to base it on. On one account an item with one unit left read `In Stock`
     that way.
   - `stock_status` is Walmart's label (`In Stock`, `At Risk`, `Out of Stock`, `Long
     Term Out of Stock`, `New To WFS` seen). Print it; do not build the groups on it.
   - A covered item on which Walmart suggests units is named in the covered line with
     Walmart's numbers: its forecast can be above the last 30 days.
9. **Check the pace before it sizes a shipment.** The last 30 days can hold a peak: on
   one account, run in the week after Christmas, most of the items about to run out had
   sold in the last 7 days at less than half of their 30-day pace, and the pace of the
   best seller that had run out was three times its 180-day average. So a pace is set
   against other readings, each when it exists (workflow step 10):
   - **the last 7 days of orders** - the WFS order lines of the 7 days up to yesterday,
     for an item in stock now and on all of Walmart's last 7 days that sells at least 1
     unit a day at its pace. Walmart's health file has a 7-day figure too, but it ends
     days before the run;
   - **Walmart's forecast** - its forecast for the next 8 weeks, divided by 56: the
     reading behind Walmart's own suggested units and days of supply, and it reaches
     past the day the shipment lands;
   - **the last 180 days** - the 180-day WFS average of rule 2, when Walmart gives no
     forecast for the item, and always for a row whose pace is the 30-day order reading:
     that one can hold a peak of your own-stock orders.
   A reading at two thirds of the pace or less gets a "pace check": the quantity at that
   reading, or "covered, nothing to ship" when the item would leave the lists at it. The
   quantity and the group of the row stay those of its pace, so that rows and totals add
   up, but the lower figure stands in the same line as the units to send, in TOP and in
   the total of each list. The other way round: an item in stock whose last 7 days of
   orders hold 7 units or more, at 1.5 times its pace or more, gets the note "selling
   faster", and a covered item that would be on the lists at that faster pace is named
   in the covered line.
10. **Rank by money inside a list, not by count.** **Sales per day** = pace x your
    listing price: what the item sold a day at that pace, at today's price. The groups
    carry the urgency; inside a list the row with the highest sales per day comes
    first, whichever pace it has. Print no forecast of sales lost or gained: never
    multiply sales per day by the days an item was out, and print Walmart's forecasted
    sales lift only as Walmart's figure.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD. The account must be a Walmart seller
  (`accountType = WALMART_SELLER` in `sellers_and_vendors_list`); Walmart tables are
  available when Walmart data access is enabled for the organization. An export reads
  Walmart accounts or Amazon accounts, never both in one request. Run one seller per
  export: a grouped export carries no account columns.
- Inputs: lead time `L` and cover after arrival `C`, both in days. Use the numbers in
  the user's request, each as given. For one the request does not give, use the
  default (30 days for `L`, 30 days for `C`), print "(assumed)" next to it and end the
  report with the question for it. When the user's number is a shipping or transit time
  ("it takes 14 days door to door"), use it as `L` and add the sentence on receiving to
  the second line of the report. One lead time applies to every item.
- **Export rules:**
  - Every `exports_create` call needs `columns`, `limit` and `outputType`. In a grouped
    export `columns` holds the `groupBy` fields and the aliases of the aggregations. An
    alias must differ from every column name of the table. The table and column names
    below were checked: call `exports_source_get` only when an export is rejected for a
    column.
  - A filter is an object with a `combinator` and `rules`, also for one rule:
    `{"combinator": "and", "rules": [{"field": "sku", "operator": "in", "value":
    "SKU-1,SKU 2", "not": false}]}`. `value` is text, also for a number. An `in` filter
    takes a comma-separated list; a SKU with a comma in it cannot go in such a list -
    filter it with `=` in its own export.
  - **The filter "no cancelled unit"** for the order lines: `{"combinator": "or",
    "rules": [{"field": "quantity_cancelled", "operator": "null", "value": "", "not":
    false}, {"field": "quantity_cancelled", "operator": "=", "value": "0", "not":
    false}]}`.
  - Where a step gives `orderByColumn`, send `orderByDirection` `ASC` unless it says
    `DESC`.
  - The response of `exports_create` already carries `status` and `rowCount`. Any export
    can come back `PENDING`: poll `exports_get`, do not resend. Read a finished export
    with `exports_raw_download` (inline) or `exports_raw_url_get` (a link, valid for
    five minutes) and parse it from a file.
  - An export with 0 rows is an empty file with no header line (CSV) or `[]` (JSON):
    take the row count from `rowCount`, not from the file.
  - Read columns by header name, never by position: a row export starts with account
    columns you did not ask for. Keep `sku` as text. An empty field of a source column
    is "no value", not 0.
  - A timestamp column can arrive as plain text (`2026-01-05T10:00:00.000Z`) or wrapped
    as `{"value":"2026-01-05T10:00:00.000Z"}`, in the same file: read the value inside.
  - A JSON column (`extra_columns`) arrives as a JSON string and cannot be filtered on
    the server. Its values are all strings.
  - Export caps: 5,000 rows per CSV export. Page a longer result with `skip` and
    `orderByColumn sku`. Use a code tool for the joins and the arithmetic when the client
    has one.
- Dates: **today** is the day of the run in UTC, **yesterday** the day before. Walmart
  counts its days in US Pacific time, so a day count can be one day off; that is within
  the precision of this report. Before 08:00 UTC yesterday is still running there and
  its orders are not complete. Print every date as `YYYY-MM-DD` and a read time as
  `YYYY-MM-DD HH:MM UTC`. The age of a read is today minus the day of the read.
- Data sources (resolve each by table name with `exports_sources_get`):
  - `walmart_wfs_inventory` - WFS stock and the core source. One row per SKU, current
    state, read four times a day, no date period. `sku`, `item_name`,
    `publishing_status` (`Published`, `Unpublished` seen), `item_lifecycle` (`Active`,
    `Retired`, `Archived` seen), `stock_status`, `available_units`, `reserved_units`,
    `inbound_units`, `on_hand_units`, `inventory_review_units`,
    `inventory_movement_units`, `sales_forecast_weeks_1_to_4` and
    `sales_forecast_weeks_5_to_8` (Walmart's forecast in units; empty when Walmart has
    none), `days_of_supply`, `out_of_stock_date` (`YYYY-MM-DD`: the day Walmart counted
    the last unit gone; empty on an item in stock; a `New To WFS` row can carry one
    too), `suggested_units`, `surplus_units` (Walmart: units beyond 180 days of supply;
    can be empty, and on one account it was 0 on items with more than 300 days of
    supply: print it as Walmart's count, do not work it out) and `dt_updated` (when
    DataDoe last read the row, UTC). On hand = available + reserved + in review + in
    movement. Empty for sellers without WFS. A seller-fulfilled SKU has no row here.
  - `walmart_wfs_inventory_health` - Walmart's inventory health file, one row per WFS
    SKU, current state, read daily, no date period. Only `sku` and `dt_updated` are used
    as columns; everything else is in `extra_columns`, under Walmart's own headers. The
    keys this skill reads: `Last 30 days units sales`, `Last 30 days instock days`, `Last
    7 days instock days`, `Predicted out of stock date` (a
    date for an item in stock, the day it ran out for one that is out, `--` when Walmart
    has none), `Last 30 days PO units` (Walmart: the units claimed on inbound purchase
    orders in those 30 days) and `Last 30 days units received`. Notes:
    - The units are WFS units, net of returns: they can be 0 or negative for an item
      that sold a unit and took one back. Units shipped from the seller's own stock are
      not in it.
    - The window is Walmart's, and it ends before the read. On the test accounts the
      30-day units of all SKUs together came within 2% of the order lines of a 30-day
      window that ended two to four days before the read; a SKU that sells a few units
      could be a quarter off. So the figure cannot be rebuilt from orders: use it with
      its in-stock days. The file also holds `Last 7 days units sales`. Do not use it
      as "this week": in the week after a peak it still held days of the peak, and the
      order lines up to yesterday read up to 70% lower.
    - The file is read once a day, the stock four times: the health file can be a day
      older than the stock, and its own `Available Units` then differ. Take the stock
      from `walmart_wfs_inventory` and only the keys above from the health file.
    - Walmart can rename or add headers, and rows differ in the keys they carry. Read
      the keys you find. A row without the two 30-day keys has no in-stock pace. When
      no row has them, or the table has no rows or is off, follow the fallback in
      step 5.
  - `walmart_listings` - the catalog, one row per SKU, current state, no date period.
    `sku`, `availability` (`In_stock`, `Out_of_stock`), `listing_price_value`.
  - `walmart_order_items` - one row per order line (`requiresDatePeriod: true`; `date`
    is the order day). `sku`, `ship_node_type` (`WFSFulfilled`, `SellerFulfilled`),
    `quantity`, `quantity_cancelled` (empty on a line with no cancelled unit). This
    skill counts the lines with no cancelled unit: a fully cancelled line is not a sale,
    and it can come weeks after the last real order. On the test accounts leaving out
    the partly cancelled lines too changed a SKU's 180-day units by a unit or two. The
    history is 180 days at most.
  - `walmart_wfs_inbound_shipments` - one row per inbound shipment
    (`requiresDatePeriod: true`; `date` is the creation day). `shipment_id`, `status`
    (`AWAITING_DELIVERY`, `RECEIVING_IN_PROGRESS`, `CLOSED`, `CANCELLED` seen),
    `created_at`, `shipment_units`, `received_units`, `expected_delivery_at`,
    `updated_expected_delivery_at`, `actual_delivery_at`. No SKU on this level.
    `received_units` can be above `shipment_units`, and a shipment can stay
    `RECEIVING_IN_PROGRESS` for months after every unit was received: the status alone
    does not say that receiving goes on.
  - `walmart_wfs_inbound_shipment_items` - one row per shipment and SKU, for the
    shipments of the last 90 days only, no date period. `shipment_id`, `sku`,
    `item_qty`, `received_qty`.
  - `walmart_wfs_restock_recommendations` - a separate restock list of Walmart's, one
    row per SKU, read daily, no date period: `sku`, `forecasted_sales_lift_value`. **No
    test account had a row here** while Walmart suggested units on many items in the
    stock table, so an empty table says nothing about what Walmart recommends.
    Walmart's quantity in the report always comes from `walmart_wfs_inventory`; this
    table adds only who is on that list and Walmart's forecasted sales lift.
- A source with `enabled: false` was switched off by the user, and `accessAllowed:
  false` means your role cannot read it: name the table and what the report loses
  without it in the first line of the report; do not render zeros. Without
  `walmart_wfs_inventory` there is no report (step 4).

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). The list comes 10 accounts a page: pass the account name the user
   gave as `query`. No Walmart account: say so and stop - this skill does not run on an
   Amazon account. Several Walmart sellers and none named: ask which one; the report
   covers one seller. `{account}` in the report is the `name` of the account. On
   `walmartSellerConnection`, `needsReauthorization: true` means the data stopped
   updating and an `initialLoadStage` other than `COMPLETE` means the first load is
   still running. Put the matching sentence before the first line of whatever you
   print: "The Walmart connection needs to be authorized again: the data below stopped
   updating." or "The first load of this Walmart connection is still running: the data
   below can be incomplete." A `rowCount` of 0 or null on a Walmart account is normal
   and says nothing about its data.
2. `exports_sources_get` -> resolve the seven tables above, one call per table name,
   with the table name as `query`. Each call returns several candidates, the exact name
   usually first: take the one whose `tableName` equals the name and read `enabled` and
   `accessAllowed` on that one. Not on the first page: read the next pages
   (`hasNextPage`) before you conclude that the table is not offered for this account -
   then treat it as switched off.
3. **Inputs.** Take `L` and `C` from the request, or the defaults (Configuration).
4. **WFS stock.** `exports_create` on `walmart_wfs_inventory`, no filter, the columns
   from Configuration, CSV, `limit 5000`, `orderByColumn sku`.
   - **The table is off, not readable or not offered: stop.** Print "No WFS restock
     report for {account}: the table walmart_wfs_inventory is {switched off | not
     readable with your role | not offered for this account}."
   - **0 rows: stop.** Print "No WFS inventory for {account}. This report covers the
     items Walmart fulfills (WFS); stock you ship yourself is not in it." and make no
     further export. When the first load of the connection is still running or the
     connection needs to be authorized again (step 1), print instead "WFS inventory for
     {account} has no rows, and the connection is not up to date: run this again when it
     is."
   - The read time of the stock is the latest `dt_updated`.
   - A row is **launched** unless its `stock_status` is `New To WFS` and its
     `available_units` is 0.
5. **Walmart's health file.** `exports_create` on `walmart_wfs_inventory_health`, no
   filter, columns `sku`, `extra_columns`, `dt_updated`, CSV, `limit 5000`,
   `orderByColumn sku`. Parse `extra_columns` per row and join to step 4 on `sku`. Per
   SKU keep `W30` (`Last 30 days units sales`), `D30` (`Last 30 days instock days`),
   `D7` (`Last 7 days instock days`), the predicted out-of-stock date, `PO30` (`Last 30
   days PO units`) and `R30` (`Last 30 days units received`). The read time of the
   health file is its latest `dt_updated`.
   - A SKU **has the in-stock pace** when `D30` is 7 or more and `W30` is above 0:
     `W30` / `D30`.
   - A SKU with `D30` of 7 or more and `W30` of 0 or below **sold nothing on its
     in-stock days**: it has no pace, unless step 8 finds it down to its last units.
   - A SKU with `D30` under 7, with no health row, or with a row that lacks the two
     30-day keys has no in-stock pace: step 8 looks for its order pace.
   - **Fallback.** The table is off, has no rows, or no row carries both 30-day keys: no
     SKU has an in-stock pace, and step 8 gives every published and launched SKU its
     order pace or none. Then: no note on inbound purchase orders, and the predicted
     out-of-stock date prints as `-`. The pace checks and the "selling faster" note
     stay: they read orders and Walmart's forecast. Print the fallback wording of the
     first line and of the foot of the report (Output format). An item on sale for less
     than 30 days that sold fewer than 10 units in them has no pace then; it stands in
     one of the two no-pace lines.
6. **Catalog.** `exports_create` on `walmart_listings`, no filter, columns `sku`,
   `availability`, `listing_price_value`, CSV, `limit 5000`, `orderByColumn sku`. Join
   to step 4 on `sku`. A WFS SKU with no catalog row has no price and counts as not
   `In_stock`.
7. **The orders of the last 30 and the last 7 days.** Two exports on
   `walmart_order_items`, the same but for the dates: `from` = today minus 30 days, then
   `from` = today minus 7 days, both `to` = yesterday; the filter "no cancelled unit",
   `groupBy` [`sku`, `ship_node_type`], aggregation `sum(quantity)` as `units_kept`,
   `columns` = the two fields and the alias, CSV, `limit 5000`, `orderByColumn sku`. Per
   SKU: `OW30` = the units of its `WFSFulfilled` row in the first, `OS30` = the units of
   its `SellerFulfilled` row in the first, `OW7` = the units of its `WFSFulfilled` row in
   the second, 0 when the row is missing. Rows of SKUs that have no WFS row are not
   used.
8. **The orders of the last 180 days, groups and the order pace.**
   - `exports_create` on `walmart_order_items`, `from` = today minus 180 days, `to` =
     yesterday, the filter "no cancelled unit", no SKU filter, `groupBy` [`sku`,
     `ship_node_type`], aggregations `sum(quantity)` as `units_kept`, `min(date)` as
     `first_order_day`, `max(date)` as `last_order_day`, `columns` = the two fields and
     the three aliases, CSV, `limit 5000`, `orderByColumn sku`.
   - Per SKU, from its `WFSFulfilled` row: `U180` = the units, the first and the last
     WFS order day, and the **span** = the days from the first to the last, both
     included (two orders 10 days apart span 11 days). From its `SellerFulfilled` row:
     `S180` = the units. Each is 0 when the row is missing.
   - **The two order readings.** The 180-day reading is `U180` / span, when the span is
     at least 30 days and `U180` is at least 10. The 30-day reading is (`OW30` + `OS30`)
     / 30, when `OW30` + `OS30` is at least 10. The **order pace** is the higher of the
     readings that exist; none exists, no order pace.
   - Put each row of step 4 into unpublished or never launched where rule 4 says so.
     The rest are the restock rows. A restock row's **pace** is its in-stock pace when
     it has one; for a row that sold nothing on its in-stock days, none; otherwise its
     order pace, or none. **Down to its last units:** a row that sold nothing on its
     in-stock days, whose 180-day reading exists and whose `available_units` x span is
     under 7 x `U180`, gets its order pace after all.
   - Sort the restock rows: `available_units` 0 with a pace is **out now**;
     `available_units` 0 without one is **out of stock, no pace**; `available_units`
     above 0 without one is **in stock, no pace**. The others go to step 10.
9. **Date the inbound units** (rule 3).
   - **Shipments.** `exports_create` on `walmart_wfs_inbound_shipments`, `from` = today
     minus 365 days, `to` = today, no filter, the columns from Configuration plus
     `date`, CSV, `limit 5000`, `orderByColumn date`, `orderByDirection DESC`.
   - **Items.** `exports_create` on `walmart_wfs_inbound_shipment_items`, no filter,
     columns `shipment_id`, `sku`, `item_qty`, `received_qty`, CSV, `limit 5000`,
     `orderByColumn sku`. **Recent shipments** = the number of different `shipment_id`
     with an `item_qty` above 0 in it, and per SKU how many of them hold it.
   - A shipment is **open** when its `status` is neither `CLOSED` nor `CANCELLED`. Its
     **expected day** is `updated_expected_delivery_at`, or `expected_delivery_at` when
     the first is empty. It is **delivered** when `actual_delivery_at` is filled.
   - For each SKU with `inbound_units` above 0, join its item rows to the shipments on
     `shipment_id`. Keep the rows whose shipment is open and whose `received_qty` is
     under `item_qty`: the shipments that still owe the SKU units. One such shipment
     is:
     - **on the way** - not delivered, expected day not more than 14 days before today;
     - **being received** - delivered not more than 14 days before today;
     - **stale** - anything else: delivered more than 14 days ago and still open (a
       receiving shortfall), or expected more than 14 days ago and never delivered.
   - The SKU's inbound is **counted** when at least one of those shipments is on the
     way or being received: inbound counted = `inbound_units`, with the expected day
     (the earliest among those on the way) or "delivered {date}, being received".
     Otherwise inbound counted = 0 and one reason is kept:
     - a stale shipment that was delivered: "left over from a shipment delivered
       {date}" (the latest such delivery);
     - else a stale shipment never delivered: "shipment expected {date}, not
       delivered" (the latest expected day);
     - else, no such shipment at all: "no open shipment in the items of the last 90
       days", and when an overdue shipment (below) has `shipment_units` minus
       `received_units` equal to the SKU's `inbound_units`, add " - the overdue
       shipment created {date} holds the same number of units".
   - **Overdue shipments.** From the shipments export, the open shipments that are not
     delivered and whose expected day is more than 14 days before today: creation day,
     status, `shipment_units`, expected day. The item table reaches back 90 days only,
     so an older shipment cannot be tied to a SKU for sure - print it by itself.
   - **Last delivered shipment.** The newest row (by `date`, then by `created_at`) with
     `actual_delivery_at` filled and `shipment_units` above 0: the days from the day of
     `created_at` to the day of `actual_delivery_at`, its `shipment_units` and its
     `received_units`. It is a fact to set the lead time by, not the lead time. No such
     row: leave the line out.
10. **Days left, lists, quantities, checks and notes** (rules 6 to 9) for the restock
    rows with a pace. In the whole-number formulas a pace is units / days: `W30` /
    `D30`, `U180` / span, or (`OW30` + `OS30`) / 30. Then, per row of the three lists:
    - **Pace check**, one part per reading that fits, joined with a semicolon. In the
      tests the row's pace is units / days:
      - the last 7 days of orders - `available_units` is above 0, `D7` is 7 (in the
        fallback of step 5 without this condition), units is at least days, and 3 x
        `OW7` x days <= 14 x units: "WFS orders of the last 7 days: {OW7} units = {p7} a
        day: {result}";
      - Walmart's forecast - both 4-week forecasts are filled, {f} is their sum, and 3 x
        {f} x days <= 112 x units: "Walmart forecasts {f} units for its next 8 weeks =
        {pf} a day: {result}";
      - the last 180 days - the row's pace is the in-stock pace and the forecast is empty,
        or the row's pace is the 30-day order reading; the 180-day reading of step 8
        exists; and 3 x `U180` x days <= 2 x units x span: "its WFS
        orders of the last 180 days average {p180} a day ({U180} units from {first} to
        {last}; days out of stock lower this average): {result}".

      {result} takes that reading as the pace: for an out-now row "{q} units to send"
      (rule 7); for a row in stock the days left and the group they mean (rule 6) -
      "{d} days left, {q} units to send"; "{d} days left (ship soon, by {date}), {q}
      units to send"; or "{d} days left (covered), nothing to ship in the next 14 days".
      The part "(ship soon, by {date})" only when the row stands on another list now. A
      reading of 0 a day on a row in stock is "covered, nothing to ship in the next 14
      days", without days. The row's **lower figure** is the smallest quantity among
      its parts, 0 for a covered one.
    - **Notes**, joined with a semicolon, in this order, each only when it applies:
      - on hand and not sellable - the parts above 0 only: "on hand and not sellable
        now: {r} reserved, {v} in review, {m} in movement";
      - inbound not counted: "{i} inbound units not counted: {reason}" (step 9);
      - units to send 0 because of the inbound counted: "inbound covers it";
      - down to its last units (step 8): "no net sales on its {D30} in-stock days of
        Walmart's last 30, but it is down to {a} units, so its order pace is used";
      - `PO30` - `R30` - `inbound_units` is above 0 and at least a tenth of the units to
        send: "Walmart's health file counts {PO30} units on inbound purchase orders in
        its last 30 days, {R30} of them received - more than the inbound shown here (see
        the foot of the report)". On one account these two figures matched the seller's
        shipment to the unit; on the other they showed units for items with no shipment
        in the inbound tables for those days, most of them with units in movement
        between Walmart's fulfillment centers;
      - selling faster - `available_units` is above 0, `OW7` is at least 7 and 2 x `OW7`
        x days >= 21 x units: "selling faster: {OW7} WFS units ordered in the last 7
        days = {p7} a day - the units to send are on the low side";
      - an out-now row that the catalog reads `In_stock`: "still ships from your own
        stock while WFS is empty: {OS30} units in the last 30 days and {S180} in the
        last 180";
      - an out-now row with `OS30` above 0 that the catalog does not read `In_stock`:
        "shipped {OS30} units from your own stock in the last 30 days, but the catalog
        reads it out of stock now: that stock looks used up too";
      - any other row with `OS30` above 0: "{OS30} units shipped from your own stock in
        the last 30 days";
      - a row with the order pace, with `OW30` under 10, that is in none of the recent
        shipments of step 9, when there is at least one: "not in any inbound shipment of
        the last 90 days ({n} shipments): leave it out if you stopped it or another item
        replaced it".
    - **Covered rows** get two looks, for the covered line: Walmart's suggested units
      (rule 8), and the selling-faster test above - a covered row that meets it and
      whose stock x 7 < (`L` + 15) x `OW7` is named with its days left at that pace.
11. **Walmart's restock list.** `exports_create` on
    `walmart_wfs_restock_recommendations`, no filter, columns `sku`,
    `forecasted_sales_lift_value`, CSV, `limit 5000`. 0 rows: say so at the foot of
    the report and go on. Rows: mark the listed items that are on it, with Walmart's
    forecasted sales lift, and name the SKUs on that list that this report puts under
    covered.
12. **Rank and report.** Sort out now, runs out before a shipment arrives and ship soon
    by sales per day, highest first (rule 10); a row with no listing price comes last;
    break a tie by SKU. List at most 10 rows per list, more when the user asks. The
    line of each list carries the count and the units to send of all its rows, so that
    the rows not listed are counted. TOP is the first row of out now; when that list is
    empty, the first row of runs out before a shipment arrives; then of ship soon.

## Output format

Each listed item is a short block, not a table row. Print the product name in full.
Print a pace with one decimal, with two when it is below 1, and sales per day in whole
dollars, both rounded half up; days as whole days, rounded down; a number of 1,000 or
more with a comma. Write the singular after a count of 1, for every counted word. Where
several SKUs are named in one line, order them by SKU unless the line says otherwise.

```
Walmart WFS Restock Priority · {account} · WFS stock read {YYYY-MM-DD HH:MM} UTC{, {n} days old} · Walmart's health file read {YYYY-MM-DD HH:MM} UTC{, {n} days old}
Lead time {L} days{ (assumed)}, cover after arrival {C} days{ (assumed)}. With that lead time a shipment sent today can be sold on {today + L}.{ Your {L} days are a shipping time: Walmart's receiving comes on top, so read the days short as a minimum.} Units to send = pace x {C} days - the stock left on that day.
{N} WFS items: out now {x}{, {k} of them still shipping from your own stock} · runs out before a shipment arrives {y} · ship soon {z} · covered {c} · out of stock, no pace {p} · in stock, no pace {q} · unpublished {u} · never launched {n}
{Last delivered shipment: created {date}, delivered {date} - {d} days; {sent} units sent, {received} received. Your supplier's time and Walmart's receiving come on top.}
{Check before you ship: {k} of the {m} listed items carry a pace check - a lower reading from the last 7 days of orders, Walmart's forecast or the last 180 days. At those readings the lists come to {q2} units instead of {q}{, and {j} of the items need nothing in the next 14 days}.}
{{k} listed items have no catalog row: no price, so they rank last.}
TOP: {sku} ({product}) - {out of stock since {date}, in stock on {D30} of Walmart's last 30 days | out of stock since {date} | {a} available, {d} days left} - ${v} a day at its pace - send {q} units{ ({low} at its pace check)}{ by {date}} - Walmart {suggests {s} units | has no forecast for it}{ - see its note on inbound purchase orders}

OUT NOW - no sellable WFS units ({n} items · {q} units to send in all{ · {q2} at the pace-check readings})
1. {sku} - {product}
   Out since {date} ({d} days) by Walmart's date · {in stock on {D30} of Walmart's last 30 days and {D7} of its last 7 | last WFS order {date} | no WFS order in the last 180 days}
   Pace {p} a day ({basis}) · ${v} a day at that pace
   On the way: {nothing | nothing in the inbound tables - see the note on inbound purchase orders | {i} units, expected {date} | {i} units, delivered {date}, being received}
   Send {q} units{ · {low} at its pace check}
   Walmart: {stock_status} · {suggests {s} units · forecasts {f1} units for its weeks 1 to 4 and {f2} for weeks 5 to 8 | no forecast, so no suggested units}{ · on its restock list{, forecasted sales lift ${v}}}
   {Pace check: {part}; {part}}
   {Notes: {note}; {note}}
{+ {k} more items, {q} units to send}

RUNS OUT BEFORE A SHIPMENT ARRIVES - under {L} days left ({n} items · {q} units to send in all{ · {q2} at the pace-check readings})
1. {sku} - {product}
   {a} available{ + {i} inbound counted} · {d} days left, {L - d} days short of the lead time
   Pace {p} a day ({basis}) · ${v} a day at that pace
   Send {q} units{ · {low} at its pace check}
   Walmart: {stock_status} · {{dos} days of supply · predicts out of stock {date | -} · suggests {s} units · forecasts {f1} units for its weeks 1 to 4 and {f2} for weeks 5 to 8 | no forecast, so no suggested units}{ · on its restock list{, forecasted sales lift ${v}}}
   {Pace check: {part}; {part}}
   {Notes: {note}; {note}}
{+ {k} more items, {q} units to send}

SHIP SOON - {L} to {L + 14} days left ({n} items · {q} units to send in all{ · {q2} at the pace-check readings})
1. {sku} - {product}
   {a} available{ + {i} inbound counted} · {d} days left · ship by {date}
   Pace {p} a day ({basis}) · ${v} a day at that pace
   Send {q} units{ · {low} at its pace check}
   Walmart: {the same line as under RUNS OUT}
   {Pace check: {part}; {part}}
   {Notes: {note}; {note}}
{+ {k} more items, {q} units to send}

INBOUND NOT COUNTED
  {sku}: {i} units - {reason}
  Overdue shipment: created {date}, {status}, {units} units sent, expected {date} - not delivered. Its items are not in the data; check it in Seller Center.

Not on the lists:
  COVERED: {c} items with more than {L + 14} days left - nothing to ship in the next 14 days{; Walmart counts {u} surplus units on {k} of them}{. Walmart suggests units on {k} of them: {sku} ({s} units, {dos} days of supply on its 8-week forecast of {f} units; {d} days left here at {p} a day), ...}{. Sold faster in the last 7 days and would be on the lists at that pace: {sku} ({d7} days left at {p7} a day), ...}{. On Walmart's restock list: {sku}, ...}
  IN STOCK, NO PACE: {q} items, {a} units available: {sku} ({a} available{, no net sales on its {D30} in-stock days of Walmart's last 30}{, {U180} units through WFS in the last 180 days, the last on {date}}), ...
  OUT OF STOCK, NO PACE: {p} items{, {k} with orders in the last 180 days: {sku} ({U180} units through WFS, {S180} from your own stock), ...}. Too little sold to size a shipment.
  UNPUBLISHED: {u} WFS items ({r} retired, {a} archived, {b} active){, {k} of them with units on hand or inbound: {sku} ({h} on hand, {i} inbound), ...}{; with WFS orders in the last 180 days: {sku} ({U180} units, the last on {date}), ...}. A shipment does not bring them back: an unpublished item has to be published first, and a retired or archived one was ended, on purpose or not (Walmart Unpublished Items Check).
  NEVER LAUNCHED: {n} items set up for WFS and never in stock{, {k} with inbound units: {sku} ({i} units, {counted | not counted}), ...}{; Walmart's health file counts units on inbound purchase orders for {sku} ({PO30} units), ...}.

Pace = units sold in Walmart's last 30 days / the days the item was in stock at WFS in those days (both from Walmart's inventory health file; its 30 days end a few days before the file was read). "Order pace" rows had fewer than 7 such days or are down to their last units: their pace comes from their order lines - the last 180 days through WFS, or the last 30 days from any stock, whichever is higher - and it is rough.
Sales per day = pace x your listing price. No figure here is a forecast of sales lost or gained.
Walmart's suggested units = Walmart's forecast for the next 8 weeks, minus available and inbound units. They hold no lead time and no cover of your choice, so they differ from the units to send. Where the two are far apart, check the item's forecast in Seller Center before sending the larger number.
{Inbound purchase orders in Walmart's health file can be an inbound order of yours that is not in the data yet, or Walmart moving stock between its fulfillment centers. Check those items in Seller Center before sending more.}
{Walmart's separate restock list has no rows for this account; the suggested units above come from the stock table.}
{Lead time and cover are assumptions (30 and 30 days). What is your real lead time to WFS, and how many days of cover do you want after a shipment lands? | Lead time is an assumption (30 days). What is your real lead time to WFS? | Cover is an assumption (30 days). How many days of cover do you want after a shipment lands?}
```

How to fill the lines:

- **Read times** - add ", {n} days old" after the stock read when it is 2 days old or
  more, and after the health read when it is 3 days old or more. In the fallback of step
  5 the second half of the line reads "· Walmart's health file is not available{: the
  table walmart_wfs_inventory_health is {switched off | not readable with your role}}".
- **Second line** - the sentence on a shipping time only when the user gave `L` as one.
- **Counts in the third line** - every WFS row is in exactly one of the eight groups, so
  they add up to {N}. Print all eight, also the zeros. "Still shipping from your own
  stock" counts the out-now rows that the catalog reads `In_stock`.
- **A part in braces whose count is 0** - leave it out, in every line. Two exceptions:
  the three lifecycle counts of the unpublished line are always printed, and a total or
  a lower figure of 0 at the pace-check readings prints as "nothing".
- **Last delivered shipment** - printed when step 9 found one.
- **Check before you ship** - {m} is the number of rows in the three lists (all of them,
  also those beyond the 10 printed), {k} how many of them have a "Pace check" line, {q}
  their units to send in all, {q2} the same sum with the lower figure in place of the
  units to send on the rows that have one, {j} the rows with a lower figure of 0. Left
  out when {k} is 0. The same {q2} per list goes into the list line, left out when no
  row of the list has a pace check.
- **{low}** - the lower figure as "{n} units", or "nothing" when it is 0; the part is
  left out when the row has no pace check.
- **No catalog row** - counts the rows of the three lists; left out at 0. On a row
  without a listing price "${v} a day at that pace" (in TOP "${v} a day at its pace")
  reads "no listing price".
- **Basis** - "{W30} units on {D30} in-stock days" for the in-stock pace; "order pace,
  rough: {U180} WFS units from {first} to {last}" for the 180-day reading; "order pace,
  rough: {n} units ordered in the last 30 days, {OW30} through WFS and {OS30} from
  your own stock" for the 30-day reading.
- **TOP** - "in stock on {D30} of Walmart's last 30 days" only for a row with the
  in-stock pace; "by {date}" only when TOP is a ship-soon row; "see its note ..." only
  when the row has that note. When the three lists are empty the line reads "TOP:
  nothing runs out within {L + 14} days." and the three list blocks are left out.
- **Out since** - `out_of_stock_date` and today minus that day; empty: "Out, no date
  from Walmart". Walmart's date is the day it counted the last unit gone. Sales can
  have stopped weeks earlier: for the in-stock pace the in-stock days next to it show
  that, for the order pace the day of the last WFS order does.
- **On the way** - the second form when nothing is counted and the row has the note on
  inbound purchase orders.
- **Walmart's line** - with an empty `sales_forecast_weeks_1_to_4` it reads "no
  forecast, so no suggested units". The predicted out-of-stock date is `-` when the
  health file gives `--` or has no row.
- **A list with no row** - leave the block out. **A roll-up line with a count of 0** -
  leave the line out; "Not on the lists:" stays as long as one line is left under it.
- **INBOUND NOT COUNTED** - printed when a SKU's inbound is not counted or an overdue
  shipment exists: the SKUs of every group, by SKU, then the overdue shipments by
  creation day. A never-launched item with inbound units stands here and in the
  never-launched line.
- **COVERED** - the surplus is the sum of `surplus_units` over the covered rows and the
  number of them above 0. "Walmart suggests units" names the covered rows whose
  `suggested_units` is above 0 and whose forecast is filled; {f} is weeks 1 to 4 plus
  weeks 5 to 8.
- **IN STOCK, NO PACE** - name up to 10 items, most units available first; "no net sales
  on its in-stock days" for a row with `D30` of 7 or more, the 180-day part when `U180`
  is above 0. **OUT OF STOCK, NO PACE**, **UNPUBLISHED** - name up to 5 items each, most
  `U180` first. **NEVER LAUNCHED** - the health-file part names the rows whose `PO30` -
  `R30` - `inbound_units` is 10 or more.
- **The foot of the report** - in the fallback of step 5 the first line reads: "Pace =
  the order lines of each item - the last 180 days through WFS, or the last 30 days from
  any stock, whichever is higher. Walmart's in-stock days were not available, so every
  pace is rough: days without stock lower it, a peak in the last 30 days raises it." The
  line on inbound purchase orders only when a row carries that note or the
  never-launched line names such an item. The line on the restock list only when that
  table has no rows. The last line in the form that fits what was assumed; left out when
  nothing was.

## Scheduled runs

The same steps. Keep `L` and `C` in the task, so that nothing is assumed. The short
message holds: the first three lines of the report; the "check before you ship" line
when there is one; TOP; then, for each of the three lists, the list line and the first 5
rows as one line each - "{n}. {sku} - {product} - send {q} units{ ({low} at its pace
check)}{ by {date}}", with the date on the ship-soon rows. A list with no row is left
out. When all three are empty the message ends after the third line with "Nothing is out
of stock or runs out within {L + 14} days." For a seller without WFS the stop line of
step 4 is the message.

## Worked example (illustrative)

A seller asks what to send to WFS and gives a lead time of 21 days; the cover of 30
days is assumed. WFS holds 90 SKUs.

- Item A is out of stock since 6 days by Walmart's date, and was in stock on 20 of
  Walmart's last 30 days. It sold 240 units on those 20 days: pace 12 a day, not the 8
  that 240 / 30 gives. At $15 that is $180 a day. Nothing is on the way, so the
  shipment lands on an empty shelf: 12 x 30 = 360 units. Walmart forecasts 250 and 230
  units for its two 4-week periods and suggests 480. It leads **out now**.
- Item B has 90 units available and sold 300 units on 30 in-stock days: pace 10, 9 days
  left, 12 days short of the lead time. It will be out when the shipment lands: 10 x 30
  = 300 units. Its WFS orders of the last 7 days hold 35 units, 5 a day, half the pace:
  the pace check gives 18 days left and 150 units, and the line reads "Send 300 units ·
  150 units at its pace check". **Runs out before a shipment arrives.**
- Item C has 500 available and 200 inbound on a shipment expected in 4 days, which
  counts. Pace 25: 28 days left, **ship soon**, by today + 7 days. On the day the
  shipment lands 700 - 25 x 21 = 175 units are left: 25 x 30 - 175 = 575 units.
- Item D has 40 available and 12 inbound. The 12 belong to a shipment delivered seven
  weeks ago and still open: a receiving shortfall, not counted. Its days left are
  worked out on the 40: at 1 a day it is covered, and the 12 are named under inbound
  not counted.
- Item E has no WFS units since two months and no in-stock day in Walmart's last 30. Its
  WFS order lines of the last 180 days hold 90 units over a span of 120 days: 0.75 a
  day. The catalog reads it in stock, and 4 units shipped from the seller's own stock in
  the last 30 days: too few for a 30-day reading, so the order pace is 0.75, marked
  rough, and 0.75 x 30 = 23 units, rounded up. At $20 that is $15 a day: it is listed in
  **out now**, below A and F, with the note on its own stock.
- Item F is seasonal, sells at $10 and ran out a week ago: 14 a day on its in-stock
  days, $140 a day, 420 units to send. Walmart forecasts 224 units for its next 8 weeks,
  4 a day: the pace check prints 120 units. The header reads "2 of the 5 listed items
  carry a pace check" (B and F), and the lists come to 1,228 units at those readings
  instead of 1,678.
- 60 SKUs were set up for WFS and never in stock: one line. One of them shows 80 inbound
  units and has no row in the shipment items of the last 90 days; an overdue shipment
  created three months ago holds 80 units, and its line under inbound not counted says
  so. 4 SKUs are unpublished: one line. The other 21, item D among them, are covered,
  and one of them is named because Walmart suggests units on it.

## Quality self-check

- Did I stop with the stop line when `walmart_wfs_inventory` had no rows?
- Did I take the stock from `walmart_wfs_inventory` and only the listed keys from the
  health file, and print both read times?
- Is every in-stock pace units sold over in-stock days, with at least 7 in-stock days
  and at least one unit, and the order pace only for rows with fewer in-stock days or
  down to their last units, marked rough (in the fallback: the order pace for all)?
- Did I leave an item that sold nothing on its in-stock days without a pace, named in
  its roll-up line, unless it is down to its last units?
- Did I count only order lines with no cancelled unit?
- Did I count inbound units only where an open shipment that still owes the SKU units
  is on the way or was delivered in the last 14 days, and name every inbound I did not
  count with its reason?
- Is every WFS row in exactly one group, in the order of rule 4, and do the eight counts
  add up?
- Did I keep never-launched, unpublished and no-pace rows off the lists, each in its
  roll-up line?
- Is an item with an empty WFS shelf in out now, with the note on what ships from the
  seller's own stock, and without the claim that it loses no sales?
- Did I decide the lists in whole numbers and with the user's lead time, and print
  "(assumed)" where a default was used?
- Does an item that is out before the shipment lands get pace x `C`, and an item with
  stock left pace x (`L` + `C`) - stock, each rounded up once and never below 0?
- Did I check the pace of every listed row against the readings that exist, print the
  lower figure next to its units to send, and print the "check before you ship" line
  with the total at those readings?
- Does "still shipping from your own stock" stand only on offers the catalog reads in
  stock?
- Is Walmart's quantity printed as Walmart's, "no forecast" where Walmart has none, and
  never replaced by mine?
- Did I rank inside a list by sales per day and carry count and units to send of the
  whole list in its line?
- Did I print no sales lost, no sales to gain, and Walmart's sales lift only as
  Walmart's?
- Did I name the covered items on which Walmart suggests units, and those that sold
  faster in the last 7 days and would be on the lists at that pace?

## Common mistakes

- Dividing the 30-day units by 30 for an item that was out of stock part of the month.
- Sizing an out-of-stock item with pace x (lead time + cover): it sells nothing while
  the shipment is on its way, so that lands lead time + cover days of stock.
- Sizing the weeks after a peak on the pace of the peak, with no check against the last
  7 days of orders, Walmart's forecast or the last 180 days.
- Reading Walmart's last 7 days as this week: they end days before the run. The order
  lines reach yesterday.
- Adding units to a total for an item that is covered at that reading.
- Rebuilding Walmart's 30-day units from order lines, or pairing order units with
  Walmart's in-stock days - the two windows differ.
- Reading `inbound_units` as stock on its way. It is often what is left of a shipment
  delivered weeks ago.
- Dating an inbound leftover by a shipment that received the SKU in full.
- Reading `RECEIVING_IN_PROGRESS` as "still being received": the status can stay for
  months after the last unit was booked in.
- Filling the list with `New To WFS` items: they have no stock and no sales, and on one
  account they were nine in ten WFS SKUs.
- Skipping an offer because it still ships from the seller's own stock: without WFS it
  can sell a fraction of what it sold before.
- Giving an item with a full shelf and no sale in a month a pace from its older orders:
  it is not selling now. An item down to its last unit is the other case.
- Writing "still ships from your own stock" from last month's orders alone, when the
  catalog reads the offer out of stock.
- Hiding an item down to its last unit in a count: the no-pace line names its items.
- Counting a fully cancelled order line as a sale, or as the last order day.
- Sending stock to an unpublished item, or telling the seller to publish an item that
  was retired on purpose.
- Reading `suggested_units` 0 as "send nothing" when the forecast is empty, or
  `days_of_supply` 0 as "runs out today" on an item in stock.
- Building the lists on Walmart's `stock_status`: an item with one unit left can read
  `In Stock`.
- Reading Walmart's out-of-stock date as the day sales stopped: the last unit can leave
  two weeks after the item stopped selling.
- Printing the computed quantity as Walmart's recommendation, or the other way round.
- Reading the empty restock list as "Walmart recommends nothing".
- Counting units in review or in movement as sellable, or hiding them: they are in the
  note.
- Listing the items with the fewest days left first: an item that sells one unit a week
  then hides the one that sells forty a day.
- Hiding a covered item on which Walmart suggests hundreds of units.
- Showing ten rows and no total.
- Multiplying sales per day by the days out of stock and calling it lost sales.
- Treating the health file's units as all sales: units shipped from the seller's own
  stock are not in it.
- Reading a wrapped timestamp `{"value":"..."}` as text and failing to date a shipment.
- Parsing an empty export as a broken file - 0 rows come with no header.
- Reporting "nothing to restock" for a seller without WFS, instead of saying that the
  seller has no WFS inventory.

## Notes

- Read-only. It starts no Action and creates no inbound shipment: you create the
  inbound order in Seller Center.
- Walmart US only. Stock, stock status, forecast, days of supply, suggested units, the
  predicted out-of-stock date, the 30-day and 7-day units and the in-stock days are
  Walmart's own. The pace, the days left, the groups, the units to send and sales per
  day are this skill's.
- One lead time is applied to every item. Items from different suppliers can need
  separate runs.
- The in-stock pace is a WFS pace. The order pace can rest on units shipped from your
  own stock; the row says so.
- An item on sale for less than 30 days with fewer than 7 in-stock days and fewer than
  10 units ordered has no pace yet.
- Walmart's forecast follows a turn in demand late, and a week with a holiday in it can
  read low: right after a peak the pace checks show the direction, not the new level.
- Outside this skill: surplus and aged stock, storage fees, removals, and the reason an
  item is unpublished (Walmart Unpublished Items Check).
- The limits are defaults from tests on two Walmart accounts; say which you used when
  asked: 7 in-stock days for the in-stock pace; a span of 30 days and 10 units for the
  180-day order reading, 10 units for the 30-day one; 14 days for an inbound shipment to
  count; 14 days for ship soon; two thirds for a pace check, with a pace of at least 1 a
  day and stock on all of Walmart's last 7 days for the 7-day reading; 7 days of its
  180-day average for "down to its last units"; 1.5 times and 7 units for selling
  faster; a tenth of the units to send for the note on inbound purchase orders; 10 rows
  per list.
- A DataDoe skill, built on DataDoe `walmart_wfs_inventory` (stock, Walmart's forecast
  and suggested units), `walmart_wfs_inventory_health` (units sold and in-stock days),
  `walmart_wfs_inbound_shipments` and `walmart_wfs_inbound_shipment_items` (what is on
  the way), `walmart_order_items` (who shipped the orders, the last 7 days and the order
  pace), `walmart_listings` (availability and price) and
  `walmart_wfs_restock_recommendations` (Walmart's restock list).
