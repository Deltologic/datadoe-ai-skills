---
name: walmart-unpublished-items-check
description: >-
  Find the Walmart items that are unpublished - shoppers cannot see or buy them - with
  Walmart's reason for each and the fix, ranked by the sales each item made before it
  went dark, not by count. Starts from the catalog, because Walmart's own unpublished
  list covers only the last 90 days; keeps out-of-stock offers out of it; asks whether
  an ended offer was retired on purpose; lists WFS stock that sits in storage
  unpublished with what it costs; and rolls the items with no sales into one line.
  Live from DataDoe, read-only, Walmart US. Use for "unpublished items", "why is my
  Walmart item unpublished", "Walmart item not showing", "end date passed", "retired
  items", "Walmart listing down", "unpublished WFS inventory", or "what stopped selling
  on Walmart".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Unpublished Items Check
  access: read
  category: Listings & Content
  interface: mcp
  output: report
---

# Walmart Unpublished Items Check

An unpublished Walmart item is in your catalog and invisible to shoppers. Walmart says
why, and for most reasons it also says what to change. This skill finds every
unpublished item, prints Walmart's reason and fix, ranks the items by the sales each one
made before it went dark, checks whether WFS stock is sitting in storage behind an
unpublished item, and rolls the items with no sales into one line. Live from DataDoe,
runs in chat, read-only: it changes nothing on Walmart.

## When to use this

- Weekly "is anything down" sweep of the Walmart catalog.
- An item stopped selling and you know of no stock-out.
- After a bulk item setup, a price change or an end-date update, to see what Walmart
  took down.
- You pay WFS storage and want to know whether all of that stock is on sale.
- Trigger phrases: "unpublished items", "why is my Walmart item unpublished", "Walmart
  item not showing", "end date passed", "retired items", "Walmart listing down",
  "unpublished WFS inventory", "what stopped selling on Walmart".

## The framework. Catalog first, reason second, money third

1. **Start from the catalog, not from Walmart's unpublished list.** `walmart_listings`
   holds every SKU as it is now: an item is **unpublished** when `published_status` is
   anything other than `PUBLISHED`. `walmart_unpublished_items` is Walmart's own list,
   and it covers only the items unpublished in the last 90 days, 1,000 at most. On one
   account the catalog held four times as many unpublished items as that list. So the
   catalog gives the full set, and Walmart's list adds what only it has for the recent
   ones: the reason code, the unpublish date, Walmart's flags and its market price.
2. **Out of stock is not unpublished.** A published offer with `availability` =
   `Out_of_stock` cannot sell either, but nothing is wrong with its listing: it needs
   stock. Give the count of those offers as context and keep them out of every table.
   On one account not a single offer was unpublished while more than nine in ten
   published offers were out of stock. The right report there is "nothing is
   unpublished", with the out-of-stock count next to it.
3. **Print Walmart's reason and Walmart's fix as written.** The reason comes in three
   forms: a text with the fix in it (`unpublished_reasons` in the catalog), a short
   phrase (`status_change_reason` in `walmart_item_report`) and a code (`unpublish_reasons`
   in Walmart's 90-day list, for the items on it). Group by the short phrase, print the
   text once per group, and show the code where there is one. Do not write your own
   diagnosis next to Walmart's.
4. **Money is what the item sold before it went dark.** Take each unpublished item's own
   sales from `walmart_item_performance`: its **last sale** day and its **run rate**,
   the GMV of the 30 calendar days up to and including that day. Rank by the run rate.
   Sales here are net: a day's `gmv_value` is already that day's sales minus the refunds
   and cancellations booked that day. Do not rank by `gmv_value` from Walmart's
   unpublished list: on one account it was 0 for an item that had sold a four-figure
   amount in the 30 days up to its last sale.
5. **Three groups.** The **sales window** is the 365 days ending yesterday, or less when
   the sales history DataDoe holds is shorter.
   - **Unpublished in the last 90 days** - on Walmart's list, with sales in the window.
     Walmart gives the day it was unpublished.
   - **Unpublished earlier** - not on Walmart's list, with sales in the window. No
     unpublish date exists for these; the last sale is the closest thing.
   - **No sales in the window** - one roll-up line with counts, never a list. On one
     account three in four unpublished items were in this group.
6. **An ended offer may have been ended on purpose.** `lifecycle_status` `RETIRED` or
   `ARCHIVED` means the offer ended: its end date passed or the seller retired it. On
   one account every `RETIRED` item's end date was about three months old and every
   `ARCHIVED` item's more than a year old. The data holds no link from an old SKU to the
   one that replaced it. There the best-selling ended SKU had a published item with a
   near-identical name under another SKU, with no identifier in common; the two had been
   on sale side by side for months and sold about as much. Whether one replaced the
   other, nothing in the data says. So an ended item is a question before it is a loss:
   print the similar published items (workflow step 9) and ask. `ACTIVE` with an
   unpublished status is the opposite case: the offer is meant to be live and something
   blocks it. Mark it "blocked while active". (No test account had one.)
7. **The end date does not date the loss, and republishing is half the fix.** On one
   account an item sold for ten weeks past its end date and was unpublished on the day
   its WFS stock ran out; another sold for a year past its end date and made its last
   sale on the day its WFS stock ran out. So date the loss by the unpublish date and the
   last sale, and print the stock next to every row: an item with no units needs stock
   as well as a new end date.
8. **WFS stock stored behind an unpublished item is the most urgent line.** It is paid
   storage for units nobody can buy. `walmart_wfs_unpublished_recommendations` is
   Walmart's own list of those items, with units, an issue type, the inventory value and
   a storage fee estimate. Cross-check it with `walmart_wfs_inventory`: an unpublished
   SKU that holds or expects units. When there is none, say so with the count behind it
   ("all {k} unpublished WFS items hold 0 units") - it is a result, not a gap.
9. **No invented uplift.** Walmart gives no estimate of the sales a republished item
   will make, so this skill gives none. It does not multiply the run rate by the days an
   item has been dark. It says what the item sold, when it stopped, and what Walmart
   asks for.

**Walmart's reason codes**

| Code (`unpublish_reasons`) | What Walmart says | What to do |
| --- | --- | --- |
| `END_DATE` | the item's end date has passed | set a future Site End Date, if you still sell it (rule 6) |
| `START_DATE` | the start date is in the future | nothing: it publishes on `offer_start_date`. Check the date is the one you meant |
| `REASONABLE_PRICE_NOT_SATISFIED` | the price is far above what shoppers pay elsewhere | bring the price back in range; Walmart republishes by itself. Show `price_value` next to `market_price_value` |
| `PRIMARY_IMAGE_MISSING` | no primary image | add a valid primary image |
| `NO_PRICE` | no price found | set a price |

The test accounts showed `END_DATE` only. The other four are the codes Walmart's API
reference lists, written here as Walmart describes them. One item can carry several
codes, comma-separated. A code that is not in the table is printed as it is, with
Walmart's text.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD. The account must be a Walmart seller
  (`accountType = WALMART_SELLER` in `sellers_and_vendors_list`); Walmart tables are
  available when Walmart data access is enabled for the organization. An export reads
  Walmart accounts or Amazon accounts, never both in one request.
- **Export rules:**
  - Every `exports_create` call needs `columns`, `limit` and `outputType`. In an
    aggregated export `columns` holds the groupBy fields and the aliases of the
    aggregations.
  - A filter is an object: `{"combinator": "and", "rules": [{"field": "gmv_value",
    "operator": ">", "value": "0", "not": false}]}`. `value` is text, also for a number.
    An `in` filter takes a comma-separated list; a SKU with a comma in it cannot go in
    such a list - filter it with `=` in its own export.
  - The response of `exports_create` already carries `status` and `rowCount`. Any
    export can come back `PENDING` (seen on the first export of a table, for up to
    about two minutes): poll `exports_get`, do not resend. Read a finished export with
    `exports_raw_download` (inline) or `exports_raw_url_get` (a link, valid for five
    minutes) and parse it from a file.
  - An export with 0 rows is an empty file with no header line (CSV) or `[]` (JSON):
    take the row count from `rowCount`, not from the file.
  - Read columns by header name, never by position: a row export starts with account
    columns you did not ask for, and the columns come in the table's order. Keep `sku`,
    `gtin` and `item_id` as text (a GTIN starts with zeros). A count in a JSON export
    can arrive as text: cast it.
- Dates: **today** is the day of the run, **yesterday** the day before. The sales window
  is `from` = yesterday minus 364 days, `to` = yesterday. Print every date as
  `YYYY-MM-DD` and a read time as `YYYY-MM-DD HH:MM UTC`.
- Data sources (resolve each by table name with `exports_sources_get`). None of them
  needs a date period except `walmart_item_performance`:
  - `walmart_listings` - the catalog and the core source. One row per SKU, current
    state, read four times a day. `sku`, `gtin`, `product_name`, `published_status`
    (`PUBLISHED`, `UNPUBLISHED` seen), `lifecycle_status` (`ACTIVE`, `RETIRED`,
    `ARCHIVED` seen), `availability` (`In_stock`, `Out_of_stock`), `listing_price_value`,
    `dt_updated` (when DataDoe last read the row, UTC) and `unpublished_reasons`. That
    last one arrives as a **JSON string**: `{"reason": ["..."]}`, one text per reason,
    and the text `null` on published rows. One text can hold several sentences - the
    cause, the fix, then a help link written as `Learn more about ||label@@@url||`.
    Print the link as "label (url)".
  - `walmart_unpublished_items` - Walmart's own list: the items unpublished in the last
    90 days, one row per SKU, current state, read daily, 1,000 items at most. `sku`,
    `item_id`, `gtin`, `product_name`, `brand`, `lifecycle_status`, `publish_status`,
    `unpublish_reasons` (the code), `unpublished_date`, `offer_start_date`,
    `offer_end_date` (all three `YYYY-MM-DD`), `price_value`, `market_price_value`,
    `gmv_value`, `page_views`, `market_trending` (`Y` / `N` as text),
    `is_customer_favorite` (`true` / `false`) and `dt_updated`. A `market_price_value`
    of 0 means Walmart gave no market price. `gmv_value` and `page_views` are described
    as the sales and page views the item would have had; Walmart's reference states no
    window for them. Never rank by them.
  - `walmart_unpublished_item_counts` - Walmart's roll-up of the same 90 days, one row
    per `reason_code`: `unpublished_count`, `unpublished_value`. On one account
    `unpublished_value` was 0 for items priced above 0, so print it as Walmart's figure
    and do not read it as stock or sales value.
  - `walmart_item_report` - one row per SKU, current state, read daily. Used for
    `status_change_reason` (Walmart's short phrase, such as `Offer end date has
    passed`; empty on published rows), `fulfillment_type` (`Seller Fulfilled`, `WFS
    Eligible`, `Walmart Fulfilled` seen) and the offer dates of the items that are not
    on Walmart's 90-day list. Those dates are inside `extra_columns`, a **JSON string**
    whose values are all strings: `Offer Start Date` and `Offer End Date`, written
    `MM/DD/YYYY`. Walmart adds headers to this file without notice: read the keys you
    find and do not fail on a missing one. The status columns here are `publish_status`
    and `lifecycle_status`.
  - `walmart_item_performance` - one row per SKU and day (`requiresDatePeriod: true`;
    `sku`, `date`, `gmv_value`, `total_units`). `gmv_value` is that day's sales minus
    the refunds and cancellations booked that day, and `total_units` is net the same
    way, so both can be zero or negative: a day with a refund and no sale is negative.
    Rows with a `gmv_value` of 0 also exist: on one account days when an item was only
    viewed, on another days with units authorized at no value. So sum `gmv_value`
    without a `gmv_value > 0` filter: that filter drops the days on which refunds
    outweighed sales and overstates the sales. Use it only for the last and the first
    sale day: a SKU with no such row had no paid sale in the window. On the second
    account `total_units` counted the no-value units on days with paid sales too, so
    the units can be higher than the paid units: print them, do not divide the money by
    them.
    Three limits to check and print (step 7a): the history can be shorter than the
    window - on one account it started nine months back while the first load of the
    table was still running, on another five months back, with the seller's first
    sales; the latest day can be behind today (three days on both accounts); and a SKU
    has a row only for a day on which something happened to it.
  - `walmart_wfs_unpublished_recommendations` - Walmart's list of WFS items stored but
    not published, one row per SKU, read daily: `sku`, `item_name`, `units_stored`,
    `publishing_status`, `unpublished_issue_type`, `estimated_storage_fee_value`,
    `inventory_value`. **No test account had a row here**, so these columns are used as
    Walmart's API reference describes them: the fee is Walmart's estimate for the next
    30 days and the value its estimate of the stock's worth. Print both as Walmart's
    figures and do not multiply the fee by the units.
  - `walmart_wfs_inventory` - WFS stock, one row per SKU, current state, read four times
    a day: `sku`, `item_name`, `publishing_status` (`Published`, `Unpublished` seen),
    `item_lifecycle`, `stock_status` (`In Stock`, `At Risk`, `Out of Stock`, `New To
    WFS`, `Long Term Out of Stock` seen), `available_units`, `on_hand_units`,
    `inbound_units`, `out_of_stock_date` (`YYYY-MM-DD`, or empty). Empty for sellers
    without WFS. A seller-fulfilled SKU has no row here; its stock is known only from
    `availability`.
- Export caps: 5,000 rows per CSV export, 1,000 per JSON. Page a longer result with
  `skip` and `orderByColumn sku`.
- A source with `enabled: false` was switched off by the user: say which table is off
  and what the report loses without it; do not render zeros. `accessAllowed: false`
  means your role cannot read the table: say so.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). No Walmart account: say so and stop - this skill does not run on an
   Amazon account. Several Walmart sellers: ask which one; the report covers one seller.
   On `walmartSellerConnection`, `needsReauthorization: true` means the data stopped
   updating and an `initialLoadStage` other than `COMPLETE` means the first load is
   still running: say either before any number. `COMPLETE` there does not cover the
   sales history: step 7a checks that table by itself. A `rowCount` of 0 or null on a
   Walmart account is normal and says nothing about its data.
2. `exports_sources_get` -> resolve the seven tables above, one call per table name.
   Each call returns several candidates: take the one whose `tableName` equals the name
   and read `enabled` and `accessAllowed` on that one.
3. **Count the catalog.** `exports_create` on `walmart_listings`, `groupBy`
   [`published_status`, `lifecycle_status`, `availability`], aggregations `count(sku)`
   as `offers` and `max(dt_updated)` as `read_at`, `columns` = the three fields and the
   two aliases, JSON, `limit 100`. From it: all offers {N}; published {P}; unpublished
   {U} = {N} minus {P}, split by `lifecycle_status`; published and out of stock {O};
   and the time of the read (the latest `read_at`). A read older than two days: lead
   with it.
4. **Pull the unpublished rows** (skip when {U} is 0). `exports_create` on
   `walmart_listings`, filter `published_status != PUBLISHED`, columns `sku`, `gtin`,
   `product_name`, `published_status`, `lifecycle_status`, `availability`,
   `unpublished_reasons`, `listing_price_value`, CSV, `limit 5000`, `orderByColumn sku`.
   The export should hold {U} rows; when it holds fewer, say how many are missing and
   go on with the rows you have. Parse `unpublished_reasons` per row.
5. **Walmart's 90-day list and its counts** (run both even when {U} is 0).
   `exports_create` on `walmart_unpublished_items` with the columns from Configuration,
   CSV, `limit 5000`; and on `walmart_unpublished_item_counts` with `reason_code`,
   `unpublished_count`, `unpublished_value`, JSON, `limit 100`. Then reconcile:
   - Join the list to step 4 on `sku`. For the SKUs on Walmart's list that are not in
     step 4, run one export on `walmart_listings` with `sku in` those SKUs and the
     columns `sku`, `published_status`: `PUBLISHED` means republished since, no row
     means no longer in the catalog. Count them, name them, and leave them out of the
     tables - the catalog is the newer read.
   - The counts should add up to the rows of the list. When they do not, print both
     numbers and go on with the list.
   - Exactly 1,000 rows on the list: Walmart's cap was hit. Say that the list is cut
     and that the group "unpublished earlier" may hold recent items.
   - **Nothing unpublished** ({U} is 0): skip steps 6, 7, 9 and 10. Run step 8, then
     report.
6. **Short reason and offer dates.** `exports_create` on `walmart_item_report`, filter
   `publish_status != PUBLISHED`, columns `sku`, `item_id`, `publish_status`,
   `lifecycle_status`, `status_change_reason`, `fulfillment_type`, `extra_columns`, CSV,
   `limit 5000`. Join on `sku`. The end date of an item comes from `offer_end_date` when
   the item is on Walmart's list, otherwise from `Offer End Date` in `extra_columns`.
   An unpublished SKU with no row here, or with an empty `status_change_reason`, takes
   the first sentence of the catalog text as its short reason. Group the unpublished
   items by short reason.
7. **Sales before going dark.**
   - **7a. The limits of the sales history.** `exports_source_get` on
     `walmart_item_performance`: an `initialLoadProgress` below 100 means the history is
     still loading - print "sales history still loading ({p}%)". Then `exports_create`
     on the table, `from` and `to` = the sales window, no filter, aggregations
     `min(date)` as `first_day` and `max(date)` as `last_day`, `columns` = the two
     aliases, JSON, `limit 1`. The window the report prints runs from `first_day` to
     `last_day`.
   - **7b. Sales per SKU.** Two exports on `walmart_item_performance`, same `from` and
     `to`, `groupBy [sku]`, CSV, `limit 5000`, `orderByColumn sku`, no SKU filter (a
     `rowCount` equal to the limit means there are more rows: page with `skip`):
     - without a `gmv_value` filter: `sum(gmv_value)` as `gmv_window`, `columns` = `sku`
       and the alias - the net sales of the window;
     - with the filter `gmv_value > 0`: `max(date)` as `last_sale`, `min(date)` as
       `first_sale`, `columns` = `sku` and the two aliases - one row per SKU that sold.

     An unpublished SKU with no row in the filtered export goes to the group "no sales
     in the window".
   - **7c. Run rate.** For the unpublished SKUs that have a `last_sale` in 7b:
     `exports_create` on `walmart_item_performance`, same `from` and `to`, two filter
     rules - `gmv_value` not equal to 0 (operator `!=`) and `sku in` the list - columns
     `sku`, `date`, `gmv_value`, `total_units`, CSV, `limit 5000`, 13 SKUs per export
     (13 SKUs times 365 days stays under the cap). The rows with a negative `gmv_value`
     stay in: they are the refunds and cancellations. Per SKU: the **run rate** is the
     sum of `gmv_value` over the 30 calendar days up to its last sale - from `last_sale`
     minus 29 days up to and including `last_sale`, whether or not each of those days
     had a sale. When that window starts before `first_day` (7a), the history covers
     only part of it: print the run rate as "${rr} over {d} days", with the days from
     `first_day` to `last_sale`. Keep the units of the same rows and `gmv_window` from
     7b. More than 50 such SKUs: do this for the 50 with the highest `gmv_window` and
     list the rest after them by `gmv_window`, with `-` for the run rate.
8. **WFS stock behind unpublished items.** Two exports:
   - `walmart_wfs_unpublished_recommendations`, all rows, the columns from
     Configuration, CSV, `limit 5000`.
   - `walmart_wfs_inventory`, all rows, columns `sku`, `item_name`, `publishing_status`,
     `item_lifecycle`, `stock_status`, `available_units`, `on_hand_units`,
     `inbound_units`, `out_of_stock_date`, CSV, `limit 5000`, `orderByColumn sku`.
   A WFS row is **unpublished** when its `publishing_status` is not `Published` or its
   SKU is unpublished in the catalog. Join the stock to the unpublished items on `sku`:
   every row of the tables in the report shows its stock (rule 7) as "WFS: {a}
   available, {h} on hand, {i} inbound ({stock_status}, out of stock since {date})",
   without the date part when `out_of_stock_date` is empty. A SKU with no WFS row
   prints "{fulfillment_type}: {availability}". **Stored but not published** = every
   row of Walmart's list, plus every unpublished WFS row whose `available_units`,
   `on_hand_units` or `inbound_units` is above 0 and that is not on Walmart's list.
   Rank Walmart's rows by `inventory_value`. For a row from the stock table print the
   units and their value at your listing price (`on_hand_units` times
   `listing_price_value`), labelled as that. `inbound_units` above 0 on an unpublished
   item is its own warning: stock is on its way to an item that cannot sell. When
   nothing is stored unpublished, print the one line that fits: no WFS rows at all =
   "No WFS inventory for this seller"; WFS rows and none unpublished = "no WFS item is
   unpublished ({n} WFS SKUs checked)"; unpublished WFS rows that all hold nothing =
   "{k} unpublished WFS items, all with 0 units available, on hand and inbound".
9. **Similar published items** (for the rows that have a run rate, 10 at most, highest
   first). A catalog above 5,000 published offers ({P} in step 3): skip this step and
   say so. `exports_create` on `walmart_listings`, filter `published_status =
   PUBLISHED`, columns `sku`, `product_name`, `availability`, CSV, `limit 5000`. The
   name of the unpublished item is its `product_name` in `walmart_listings` too, for
   the match and for the report. Turn a name into words this way: split it on spaces,
   strip from each piece every character that is not a letter or a digit, drop the
   pieces left empty, lower-case the rest. A published SKU is **similar** when its
   first six words equal the unpublished item's first six words; a name with fewer than
   six words has no similar items. Sort the similar items by `gmv_window` in 7b,
   highest first; one with no row in 7b comes last. Print up to three per item and,
   when there are more, end the line with "+{k} more". Each gets its `gmv_window` and
   its `first_sale`, or "no sales in the window" when the filtered export of 7b has no
   row for it, and "out of stock" when its `availability` is `Out_of_stock`. A
   `first_sale` within 7 days of `first_day` (7a) is the start of the history, not a
   launch: print "selling since the start of the history or earlier" instead of the
   date. This is a name match and nothing more: it finds a new version of the same
   product and it also finds another size of it. Label it "similar published item - is
   it the replacement?".
10. **Group and rank** (rule 5). Inside "unpublished in the last 90 days" and
    "unpublished earlier" sort by run rate, highest first. Days dark = today minus
    `unpublished_date`; an item with no unpublish date shows its last sale instead. The
    roll-up "no sales in the window" carries: the count, the split by
    `lifecycle_status`, the split by short reason, and how many of them are on
    Walmart's 90-day list. TOP is the first row of "unpublished in the last 90 days";
    when that group is empty, the first row of "unpublished earlier"; when both are
    empty, "no unpublished item has sales in the window". The similar item TOP names is
    the first one of that row.
11. **Report** in the output format.

## Output format

Leave out a part whose count is 0, write "1 item" and not "1 items", and cut a product
name at 60 characters in the table rows. Print the names in TOP and the names of similar
items in full: similar names differ only at the end.

```
Walmart Unpublished Items - {account} - catalog read {YYYY-MM-DD HH:MM} UTC · sales window {first_day} to {last_day}{ · sales history still loading ({p}%)}
{N} offers: {P} published ({O} of them out of stock) · {U} unpublished ({r} retired, {a} archived, {b} blocked while active{, {x} {other lifecycle value}})
Walmart's 90-day list: {w} items ({code}: {n}, ...) · counts table: {code}: {n}, value ${v} as Walmart reports it{ · list is cut at 1,000}{ · {k} republished since: {skus}}{ · {k} no longer in the catalog: {skus}}
TOP: {sku} ({product}) - unpublished {date}, {days} days dark - sold ${run rate} in the 30 days up to its last sale ({date}) - {short reason}{ - similar published item {sku2}: is it the replacement?}

UNPUBLISHED IN THE LAST 90 DAYS ({n} items with sales, ${sum of run rates} in the 30 days up to each item's last sale)
  SKU     Product     Unpublished  Days dark  Last sale  Run rate/30d       GMV in window  Lifecycle  Reason (code)            Stock
  {sku}   {name}      {date}       {d}        {date}     ${rr} ({u} units)  ${g}           RETIRED    {short reason} ({code})  WFS: 0 available, 0 on hand, 0 inbound (Out of Stock, out of stock since {date})
    End date {date}.{ Walmart flags: {trending}{, customer favorite}.}{ Price ${p} vs market ${mp}.}
    Similar published item - is it the replacement? {sku2} ({name2}) ${g2} in window, {first sale {date} | selling since the start of the history or earlier}{, out of stock} · {sku3} ({name3}) no sales in the window{ · +{k} more}
    Needs: {Walmart's fix}{ + stock}

UNPUBLISHED EARLIER ({n} items with sales; not on Walmart's 90-day list, so no unpublish date)
  SKU     Product     Last sale    Run rate/30d       GMV in window  Lifecycle  Reason           Stock
  {sku}   {name}      {date}       ${rr} ({u} units)  ${g}           ARCHIVED   {short reason}   {fulfillment_type}: Out_of_stock
    End date {date}. Similar published item - is it the replacement? {sku2} ({name2}) ${g2} in window, {first sale {date} | selling since the start of the history or earlier}{, out of stock}{ · +{k} more}
    Needs: {Walmart's fix}{ + stock}

NO SALES IN THE WINDOW: {z} unpublished items ({r} retired, {a} archived; {short reason}: {n}; {k} of them on Walmart's 90-day list) - nothing sold since {first_day}, nothing at risk. Republish them or leave them.

BY REASON
  {short reason}: {n} items{, {code} on the {k} that are on Walmart's list}{ - {m} with sales: ${sum of their run rates} in the 30 days up to each item's last sale} - {Walmart's text, once, with the link as "label (url)"}

WFS STOCK STORED BUT NOT PUBLISHED
  SKU     Product     Units stored  Walmart's issue type  Inventory value (Walmart)  Storage fee, next 30 days (Walmart's estimate)
  {sku}   {name}      {u}           {issue type}          ${v}                       ${f}
  Not on Walmart's list, from the stock table: {sku} - {a} available, {h} on hand, {i} inbound - ${on hand x price} at your listing price
  Inbound to an unpublished item: {sku} - {i} units on the way
  {None: {k} unpublished WFS items, all with 0 units available, on hand and inbound. | None: no WFS item is unpublished ({n} WFS SKUs checked). | No WFS inventory for this seller.}

Context: {O} published offers are out of stock - a stock problem, not a publishing one; they are not in the tables above.
Sales are net of the refunds and cancellations booked in the same days.
```

How to fill the lines:

- **Walmart flags** - "trending" when `market_trending` is `Y`, "customer favorite" when
  `is_customer_favorite` is `true`; neither: leave the part out. Items that are not on
  Walmart's list have no flags.
- **Price vs market** - only when `market_price_value` is above 0.
- **Needs** - Walmart's text after its first sentence, without the help link. A text of
  one sentence: the "What to do" cell of the codes table when the item has a code,
  otherwise the sentence itself. Add "+ stock" when the item has no units available
  (WFS) or its `availability` is `Out_of_stock`.
- **Nothing unpublished** - the first line without the sales window; the second line,
  ending in "· 0 unpublished" with no bracket; the third line ("Walmart's 90-day list:
  0 items · counts table: no rows" when both are empty); then "Nothing is unpublished:
  all {N} offers are published.", the WFS section and the context line, which ends at
  "not a publishing one." here. No tables, no TOP, no sales line.

## Worked example (illustrative)

A seller asks why Walmart sales dipped. The catalog, read this morning, holds 140
offers: 117 published, 31 of them out of stock, and 23 unpublished. Walmart's own list
shows 5 of the 23 - the ones unpublished in the last 90 days - so the report starts from
the catalog. Four of the 23 sold something in the sales window. The top row was
unpublished 12 days ago with `END_DATE`: it sold $2,400 in the 30 days up to its last
sale, Walmart marks it a customer favorite, and its WFS stock ran out on the day it went
dark, so it needs a future Site End Date and a restock. Walmart's own `gmv_value` for it
is 0 and is not used. A published SKU whose name starts with the same six words has sold
since spring, $31,000 in the window: the report prints it as a similar published item
and asks whether it replaced the old SKU, instead of calling $2,400 a month lost. The
second row was unpublished 40 days ago with `REASONABLE_PRICE_NOT_SATISFIED`: its price
of $39.99 is shown next to Walmart's market price of $24.50, with Walmart's note that it
republishes the item by itself once the price is back in range. A third item is not on
Walmart's list: its last sale was seven months ago, $310 in the 30 days up to it. The
other 19 sold nothing in the window and appear as one line: 16 archived, 3 retired, all
with the end-date reason. In WFS, Walmart lists 2 unpublished items that still hold
stock, 180 units that Walmart values at $2,700, with its storage fee estimate next to
them; the stock table adds a third, with 40 units inbound to an item that cannot sell.
The 31 out-of-stock published offers are one context line.

## Quality self-check

- Did I take the set of unpublished items from the catalog, and use Walmart's 90-day
  list to add to it (code, unpublish date, flags, market price), not to define it?
- Did I keep published out-of-stock offers out of the tables and give their count as
  context?
- Did I print Walmart's text and short reason as written, and parse
  `unpublished_reasons` and `extra_columns` as JSON strings?
- Did I sum `gmv_value` of `walmart_item_performance` without the `gmv_value > 0`
  filter for the window and the run rate, use that filter only for the last and the
  first sale day, and say that sales are net?
- Did I rank by the run rate (the 30 calendar days up to the last sale), not by
  Walmart's `gmv_value`, by count or by price?
- Did I read the limits of the sales history without the filter, print the window and
  say when the history is still loading?
- Did I roll the items with no sales in the window into one line, worded "no sales in
  the window" and not "never sold"?
- Did I ask whether an ended item was replaced, and label the similar published items
  as a name match, with their first sale day?
- Did I print the stock next to every row, and name both steps when an item needs an
  end date and stock?
- Did I date the loss by the unpublish date and the last sale, not by the end date?
- Did I check both WFS tables, print Walmart's value and fee as Walmart's figures, and
  print the "none" line that fits when nothing is stored unpublished?
- Did I reconcile Walmart's list with the catalog and with the counts table, and say so
  when the list was cut at 1,000?
- Did I avoid every estimate of sales lost so far or sales to gain?
- When nothing is unpublished, did I say so in one line instead of filling the report
  with out-of-stock offers?

## Common mistakes

- Reading Walmart's unpublished list as the full list - it stops at 90 days and at
  1,000 items.
- Calling an out-of-stock published offer unpublished, or the other way round.
- Ranking by Walmart's `gmv_value` - it was 0 on the item with the highest sales before
  going dark.
- Listing dozens of archived items that never sold above the one that sold last month.
- Calling an ended item a loss without asking whether it was replaced.
- Presenting a similar published item as the replacement - the match is on the name,
  another size of the same product matches too, and the two can have been on sale side
  by side.
- Telling the seller to change the end date and stopping there, when the item has no
  stock.
- Dating the loss by the end date - an item can sell long after it.
- Summing the last 30 days that had a sale instead of the 30 calendar days up to the
  last sale - the two give different figures.
- Multiplying the run rate by the days dark and calling it lost sales.
- Reading `max(date)` of the performance table as the last sale without the `gmv_value
  > 0` filter - the latest rows of a dark item are zero-sales and refund rows.
- Summing sales from rows filtered to `gmv_value > 0`, or calling that sum gross. A
  day's row is already net of its refunds and cancellations, so the filter drops the
  days on which refunds outweighed sales and overstates what the item sold.
- Dividing the run rate by the units to get a price - the units can include units
  authorized at no value.
- Reading the first sale day as the start of the sales history, or writing "never
  sold" when the history is nine months long or still loading.
- Multiplying Walmart's storage fee estimate by the units, or reading
  `unpublished_value` of the counts table as lost sales.
- Reporting an empty WFS list as a data failure - no stock stored behind an unpublished
  item is a result.
- Parsing an empty export as a broken file - 0 rows come with no header.
- Writing a diagnosis of your own next to Walmart's reason.

## Notes

- Read-only. It changes nothing on Walmart; you apply the fix in Seller Center.
- Walmart US only. Reasons, codes, dates, inventory value and storage fee estimate are
  Walmart's own, shown as Walmart writes them. The run rate and the grouping are this
  skill's.
- Outside this skill: restock quantities, a price decision with a margin floor, and
  appeals of a policy takedown. The report names each and stops there. A published
  offer that is out of stock needs a restock, not this report.
- A DataDoe skill, built on DataDoe `walmart_listings` (status, lifecycle and Walmart's
  reason), `walmart_unpublished_items` and `walmart_unpublished_item_counts` (Walmart's
  90-day list and counts), `walmart_item_report` (short reason and offer dates),
  `walmart_item_performance` (sales before going dark),
  `walmart_wfs_unpublished_recommendations` and `walmart_wfs_inventory` (stock stored
  behind unpublished items).
