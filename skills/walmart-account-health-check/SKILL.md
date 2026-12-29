---
name: walmart-account-health-check
description: >-
  Check whether a Walmart seller account is at risk with Walmart today: every seller
  performance metric Walmart reports (on-time delivery, valid tracking, seller response,
  cancellations, returns, item not received, negative feedback, late shipment) with
  Walmart's own standard, risk level and trend on each report window, ranked by risk
  level and by the distance to the standard, not by counts. Says when a flag hangs on
  a single order, names the orders behind a flagged metric and what they have in
  common, prints Walmart's own recommendations, shows the reserve and hold fields of
  the payment statement as Walmart states them, and tells a seller whose orders
  Walmart fulfils (WFS) apart from a seller with nothing to report. A healthy account
  gets a short all-clear. Live from DataDoe, read-only, Walmart US. Use for "Walmart
  account health", "is my Walmart account at risk", "seller performance", "on-time
  delivery rate", "valid tracking rate", "cancellation rate", "seller response rate",
  "Walmart performance standards", "am I at risk of suspension on Walmart", or "does
  Walmart show a hold or a reserve on my payments".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Account Health Check
  access: read
  category: Account Health
  interface: mcp
  output: report
---

# Walmart Account Health Check

Walmart grades every seller on a set of performance metrics and can suppress, suspend or
terminate an account that misses its standards. For each metric and report window
Walmart sends the rate, its own standard, its own risk level and a trend. This skill
reads all of it, says in one line whether the account is at risk today, ranks the
metrics by Walmart's risk level and by how far each one is from the standard, names the
orders behind a flagged metric, prints what Walmart recommends, and shows what the
payment statement says about a reserve or a hold. Live from DataDoe, runs in chat,
read-only: it changes nothing on Walmart.

## When to use this

- Every morning or every week, as the first check of the Walmart account.
- Right after Walmart emails you about a performance standard.
- Before a promotion or a large inbound shipment, to be sure the account is in good
  standing.
- You want to see whether the open settlement cycle shows a reserve or a hold.
- Trigger phrases: "Walmart account health", "is my Walmart account at risk", "seller
  performance", "on-time delivery rate", "valid tracking rate", "cancellation rate",
  "seller response rate", "Walmart performance standards", "am I at risk of suspension
  on Walmart", "does Walmart show a hold or a reserve on my payments".

## The framework. Walmart's level first, distance second, orders third

1. **Walmart's own risk level is the verdict.** `walmart_seller_performance_summary`
   holds one row per metric and report window, with Walmart's `standard` as text (`2% or
   below`, `90% or above`) and Walmart's `risk_level` (`Good`, `Monitor`, `Urgent` seen).
   Use them as they come. Do not grade a metric against a threshold you remember:
   Walmart states that its standards are subject to change. A row is **flagged** when
   its level is `Urgent` or `Monitor` (compare without regard to case). The level
   verdict is the worst level on any row: one `Urgent` row makes the account
   **URGENT**, otherwise one `Monitor` row makes it **MONITOR**, otherwise it is **ALL
   CLEAR**. Two cases outside the three levels:
   - An empty `risk_level`: Walmart did not grade the row. It is not flagged. Print
     "not graded by Walmart" in place of the level, and add "past the standard on the
     figures" when it is past the standard (rule 4).
   - A level that is none of the three is printed as Walmart writes it. When the row
     is past the standard, or has no load, it is flagged, ranks above `Urgent`, and
     the Overall line carries that level with "a level this skill does not know: check
     Performance in Seller Center". Otherwise it counts as `Good`.
2. **Every window is its own row, and a missing window is not a zero.** The windows are
   14, 30, 60 and 90 days (`report_duration`). On one account negative feedback came
   with the 60-day window only and valid tracking without the 60-day one: print a
   missing window as "not reported". A metric can be `Urgent` on the 60- and 90-day
   windows and `Good` on the 14- and 30-day ones. A **metric is flagged** when any of
   its windows is; otherwise it is **close** when any of its windows is close (rule
   5); otherwise it is **clear**. Report each metric by its **worst window**: the worst
   level first, then the highest load, and on a tie the longest window. Show the other
   windows next to it and add this reading of a flagged metric, which is the skill's
   own:
   - **recent** - the 14- or the 30-day window is flagged;
   - **older** - only the 60- or the 90-day window is flagged, and of the 14- and
     30-day windows at least one is reported and every reported one is `Good`: the
     miss is leaving the short windows, and Walmart still shows it;
   - **no shorter window reported** - the metric has no 14- and no 30-day row, as
     negative feedback on the test accounts.
   The data does not say which window Walmart acts on, so no flagged window is waved
   away.
3. **Know which rate Walmart judges.** Rates are percentages: `93.33` is 93.33%, not a
   fraction. `rate` is the metric's rate. `seller_accountable_rate` is set on some
   metrics (on-time delivery and late shipment on the test account), and where it is
   set, Walmart's standard applies to it. On one account the on-time delivery `rate` was
   several points below `90% or above` on three windows while the seller-accountable
   rate was well above it and Walmart's level was `Good` on all three: the difference
   was delays Walmart does not hold against the seller. So the **judged rate** is
   `seller_accountable_rate` when it is not null, otherwise `rate`. Print both when they
   differ. For returns and cancellations `rate` already leaves out what Walmart does not
   count: on one account the returns rate was 0 while "customer changed mind" stood at
   several points under the non-accountable drivers. Never add those to the rate.
4. **Distance to the standard is one number for every metric: the load.** Read the
   number and the direction from `standard`: "X% or below" (also "Below X%") is a
   ceiling, "X% or above" (also "Above X%") a floor. The **miss rate** is the judged
   rate under a ceiling and 100 minus the judged rate under a floor. The **allowed miss
   rate** is X under a ceiling and 100 minus X under a floor. **Load = miss rate /
   allowed miss rate.** A row is **past the standard** when its miss rate is above the
   allowed miss rate, which is a load above 1.00; a load of 0.50 means half of what
   Walmart allows is used. Example: a response rate of 60 against `95% or above` has a
   load of 8.00 (40 missed, 5 allowed) and an item-not-received rate of 2.2 against `2%
   or below` a load of 1.10 - points alone would not compare the two.
   - Decide every test on the two rates themselves, and print the load rounded half up
     to two decimals. Compute on the figures as written, in decimal arithmetic: 2.25
     against `2% or below` is 1.125 and prints 1.13, where binary floating point gives
     1.12. When the rounding hides the side of a test (a printed 1.00 on a row past the
     standard, a printed 0.75 on a row under three quarters), print a third decimal.
   - A row has no load when its rate or its standard is empty, when the standard
     cannot be parsed, or when the allowed miss rate is 0: print "-" and rank the row
     by its level alone.
   - Inside one risk level, rank by load, highest first. Never rank by
     `impacted_count` or by GMV.
   - When Walmart's level and the figures disagree (a `Good` row past the standard, or
     a flagged row that is not past it), keep Walmart's level and print the
     disagreement.
5. **One order can be the whole story: close rows, and flags that hang on one order.**
   The **weight of one order** on a row is its miss rate / `impacted_count`, in points,
   for an `impacted_count` of 1 or more. The count is customers on three metrics (see
   the table below), and on on-time delivery it matched the seller-accountable rate,
   not the overall one. Three uses, all the skill's own:
   - A `Good` row is **close** when its miss rate is three quarters of the allowed miss
     rate or more (a load of 0.75 or more), or when one more impacted order would put
     it past the standard: the miss rate plus the weight of one order is above the
     allowed miss rate. Both can be true: print both.
   - A flagged row **hangs on one order** when one impacted order fewer would bring it
     back inside the standard: the miss rate minus the weight of one order is at or
     under the allowed miss rate. On one account a single lost order was enough for
     `Monitor` on item not received, and a single unanswered customer enough for
     `Urgent` on the response rate. Say so in the headline: a small base turns one
     order into a flag, and the seller should know that before reorganizing
     fulfilment.
   - A row with an `impacted_count` of 0 has no weight, so neither the one-more-order
     test nor the hangs-on-one test can run on it; the three-quarters test still does.
     That is not the same as being far from the standard: on a metric with few orders
     a clean window can sit one order away from a flag. The skill does not estimate
     the base from the order counts, because Walmart does not give its denominator.
6. **Trend is Walmart's, not computed here.** `rate_trend` and
   `seller_accountable_trend` hold a colour and a direction in one word (`neutral`,
   `red_up`, `red_down`, `green_up` seen). The colour says whether the move is good
   (`green`) or bad (`red`) for the seller, the direction which way the rate moved:
   `red_down` on on-time delivery is a falling rate, `red_up` on negative feedback a
   rising one. `neutral` is no change. Walmart does not say which period it compares
   with, so print the trend as "better" or "worse" with the direction and add no
   period. A `red` trend is printed on a clear metric too: it is Walmart's own early
   sign. The table holds the current state only: the skill computes no trend of its
   own beyond the window reading of rule 2.
7. **Coverage is decided before the verdict: which metrics does Walmart report for this
   account?** On the test account that had them, every metric but negative feedback
   ran on the seller-fulfilled orders alone - a small share of all its orders - while
   the base of negative feedback matched all orders. Walmart's own help says that with
   Walmart Fulfillment Services (WFS) most standards are met for the seller, with
   negative feedback as the exception; on the other account every order was
   WFS-fulfilled and the summary held one row: negative feedback. So count the orders
   by `ship_node_type` first (workflow step 4). The **core metrics** are the first
   eight of the table below; the **seller-fulfilled metrics** are the core metrics
   without negative feedback. Take the first case that fits, in this order. Decide it
   before the verdict; it is printed on the Coverage line, under the Overall line:
   1. **Seller-fulfilled metrics reported** - the summary has a row for at least one
      seller-fulfilled metric. The normal case. Name a core metric without any row as
      "not reported".
   2. **Data gap** - no such row, although seller-fulfilled orders exist in the last
      90 days. Walmart has not computed the metrics yet (a seller who just started to
      ship own orders) or DataDoe has not loaded them: print the day of the first
      seller-fulfilled order and do not guess which. The verdict reads **DATA GAP** in
      place of ALL CLEAR; a flagged row keeps its URGENT or MONITOR, with the gap named
      after it. Never call such an account all clear.
   3. **No orders** - no order at all in the last 90 days. Rows that exist are graded
      as they are, with "no order in the last 90 days" next to them.
   4. **WFS only** - every order of the last 90 days is WFS-fulfilled. Walmart reports
      none of the seller-fulfilled metrics for such an account; this is not a data gap.
      The verdict covers the metrics Walmart does report.
   In every case, a summary with no row at all gives the verdict **NO DATA**. A
   `ship_node_type` other than `SellerFulfilled` and `WFSFulfilled` is printed under
   its own name and counts as seller-fulfilled for this test.
8. **The order files: what they hold and what they miss.**
   `walmart_seller_performance_orders` holds Walmart's order files for on-time
   delivery, cancellations, returns (as `RETURNS_NEW` and `RETURNS_RESOLD`), item not
   received and negative feedback, for the last 30 days. Valid tracking, seller
   response and late shipment have no order file: for them the drivers are all there
   is. Six things to know:
   - A file can end with a totals line: no purchase order, and `GMV loss` as its only
     key. Drop it; the line counts of step 8a include it.
   - A file can list orders Walmart does not count. On one account the cancellations
     file listed one order, cancelled by the customer, while Walmart's cancellation
     rate and impacted count were 0. So print the reason on each line and take the
     number Walmart counts from `impacted_count`, not from the lines.
   - A file can also be missing or shorter than the count: on one account negative
     feedback showed impacted orders and the table had no line for it. An empty file
     and a file DataDoe has not loaded look the same. For a flagged or close metric
     with no line, print "no lines for this metric in the order files DataDoe holds",
     never "0 orders".
   - One order can sit in two files, and the second file can change the story. On one
     account the order in the item-not-received file, reported as lost in transit, was
     also in the on-time delivery file with a delivery date: it had arrived late. So
     when a metric is flagged or close, read all the files, also those of the clear
     metrics, and check every order you print against the other files and the
     delivery defect report (step 8e).
   - The file covers 30 days by Walmart's count, not by the order date: on one account
     an order placed more than 30 days before the read was in it. A flag on the 60- or
     90-day window only can have no line in it: say that its orders can be older than
     the file.
   - The table starts on the day DataDoe first read it and can be empty. Walmart
     documents no columns for these files, so read the keys you find. Dates in a file
     come in several shapes, with and without a time: print the date part as it is
     written and convert nothing.
9. **Say what the orders have in common only when they have it.** Group the orders of
   a metric by carrier, shipping speed, ship node, SKU, reason and destination state,
   comparing values without regard to case. A value shared by two or more orders is a
   pattern; print it with its count. With one order write "one order, no pattern";
   with several orders and no shared value, "no value shared by two or more orders".
   The order file has no SKU and no ship node: they come from `walmart_order_items`,
   joined on the purchase order. Where both sources give a carrier or a state, take
   the one of `walmart_order_items`.
10. **The cancellation report is neither the cancellation rate nor the full list.** On
    both test accounts every line of `walmart_order_cancellations` was a WFS-fulfilled
    order cancelled for `Out-Of-Stock` or `Ship Window Expired`. The cancellation rate
    was 0 on every window on one account and not reported at all on the other, and an
    order the customer cancelled was not in the report. The rate ran on the
    seller-fulfilled orders (rule 7): its "customer request" driver matched the
    cancelled units and the count of the seller-fulfilled orders, and no WFS
    cancellation showed in it. The report was also short of the orders: on both
    accounts `walmart_order_items` showed more cancelled WFS units than the report had
    lines. So print three things side by side and add nothing up: the cancelled units
    of the orders by fulfilment type, the lines of the report by fulfilment type and
    reason, and Walmart's cancellation rate, or that Walmart reports none - in the
    closing sentence, apart from the report's lines and with its scope, so that it is
    not read as a rate of the WFS lines. `Out-Of-Stock` on a
    WFS-fulfilled order means Walmart's warehouse had no stock: a restock matter, not
    a mark against the account.
11. **Print Walmart's recommendations as Walmart's.** `recommendations` is a list of
    objects with a `recommendation` (a title) and a `link`. It sits on one window of a
    metric, not on all of them, so collect it across the metric's windows and print
    each title once. Some metrics have none: leave the line out. The titles are general
    advice ("Monitor carrier performance"), not a diagnosis of this account: print
    them as Walmart's general advice on the metric and write no diagnosis of your own
    as Walmart's.
12. **Payments: print the reserve and hold fields as the statement states them.**
    `walmart_payment_statements` holds the statement of the open settlement cycle, one
    row per day it was read; the latest `date` is the current state.
    - A **reserve** is in place when `reserve_value` or `reserve_to_date_value` is
      filled and not 0.
    - A **hold amount** is stated when `hold_amount_value` is filled and not 0.
    - `hold_dates` is not an event. On one account, a seller in its first year, it held
      a date range on every read - a new range for each settlement cycle, ending a few
      days before the settlement date - while the amount was empty every time; on the
      other account it was empty. Walmart's reference does not define the field. Print
      the dates as "dates listed without an amount" and say that the data does not show
      whether money is held. Never write "payments on hold" from the dates alone.
    - `seller_status` and `payment_status` were `ACTIVE` on both accounts. Any other
      value is printed first on the Overall line, as Walmart writes it, and that line
      then never reads ALL CLEAR.
    - The statement does not show past payouts, so this skill does not explain a low
      or a late payout.
13. **Estimate nothing Walmart does not give.** No forecast of when a metric recovers,
    no probability of suspension, no lost sales beyond Walmart's own `gmv_loss_value`.
    The data does not say whether Walmart has opened an action against the account:
    for a flagged metric, point to Performance in Seller Center.

**Metrics** (`metric` in the summary)

| Code | Name to print | `impacted_count` counts | Order file |
| --- | --- | --- | --- |
| `OTD` | on-time delivery rate | customers | yes |
| `VTR` | valid tracking rate | customers | no |
| `SRR` | seller response rate | customers | no |
| `CANCELLATIONS` | cancellation rate | orders | yes |
| `RETURNS` | return rate | orders | yes, as `RETURNS_NEW` and `RETURNS_RESOLD` |
| `ITEM_NOT_RECEIVED` | item-not-received rate | orders | yes |
| `NEGATIVE_FEEDBACK` | negative feedback rate | orders | yes |
| `LATE_SHIPMENT` | late shipment rate | orders | no |
| `OTS` | on-time shipment rate | not stated | no |
| `SFLA` | ship-from-location accuracy | not stated | no |
| `CMA` | carrier-method accuracy | not stated | no |

One test account had the first eight; no test account had `OTS`, `SFLA` or `CMA`. They
are named here as the table's description names them, are handled like any other row
when they come (by Walmart's `standard` and `risk_level`), and are not listed as "not
reported" when they do not. A metric code that is not in the table is printed as it is.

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
  - A filter is an object: `{"combinator": "and", "rules": [{"field":
    "purchase_order_id", "operator": "in", "value": "1001,1002", "not": false}]}`.
    `value` is text, also for a number. An `in` filter takes a comma-separated list.
  - The response of `exports_create` carries `status` and `rowCount`. An export can
    come back `PENDING`, with an empty `rowCount`: poll `exports_get`, do not resend.
    Read a finished export with `exports_raw_download` (inline) or
    `exports_raw_url_get` (a link, valid for five minutes).
  - An export with 0 rows is an empty file with no header line in CSV and `[]` in JSON:
    take the row count from `rowCount`.
  - Read columns by name, never by position, and read CSV with a CSV parser: a row
    export starts with six account columns you did not ask for (`seller_id`,
    `seller_name`, `walmart_seller_id`, `walmart_seller_connection_id`,
    `walmart_ads_connection_id`, `marketplace_name`), and an account name can hold a
    comma. Keep purchase order numbers and item ids as text.
  - **Empty values come in three shapes.** A null value is an empty field in CSV and
    `null` in JSON. A null JSON column is the text `null`. The two report tables
    (`walmart_delivery_defects`, `walmart_order_cancellations`) carry the text `null`,
    in both formats, in a field that does not apply to the row (a delivery column on a
    cancellation line), while the placeholder row of an empty report has plain empty
    fields. Treat an empty string, a JSON null and the text `null` alike.
  - JSON columns (`payload`, `recommendations`, `extra_columns`) arrive as **JSON
    strings**: parse them. An empty list is `[]`. They cannot be filtered on the
    server.
  - The column names in this skill are fixed. Call `exports_source_get` on a source
    when an export is rejected for a column, to read the columns it has now.
- Dates: **today** is the day of the run in New York time; the tables that are read
  daily count New York days. Print every date as `YYYY-MM-DD` and a read time as
  `YYYY-MM-DD HH:MM UTC`. Print counts with thousands separators and money with two
  decimals.
- Data sources (resolve each by table name with `exports_sources_get`):
  - `walmart_seller_performance_summary` - the core source. One row per `metric` and
    `report_duration` (`14`, `30`, `60`, `90`, as text), current state, read daily, no
    date period. Columns used: `metric`, `report_duration`, `rate`, `rate_trend`,
    `seller_accountable_rate`, `seller_accountable_trend`, `impacted_count`,
    `gmv_loss_value`, `standard`, `risk_level`, `recommendations`, `payload`,
    `walmart_updated_at`, `dt_updated`.
    - `walmart_updated_at` is Walmart's own update time in **epoch milliseconds as
      text**. It differs by a few minutes from metric to metric and was an empty string
      on late shipment. `dt_updated` is when DataDoe last read the row (UTC). On both
      accounts Walmart's time was most of a day older than DataDoe's read.
    - `gmv_loss_value` is Walmart's own figure. It is filled for cancellations, returns
      and item not received and empty for the others.
    - `seller_accountable_trend` can be empty where `seller_accountable_rate` is set
      (late shipment), while `payload` still holds Walmart's value under a key that
      starts with `sellerAccountable` and ends with `Trend`
      (`sellerAccountableRateTrend` seen): take that one, and fall back to `rate_trend`
      only when `payload` has none.
    - **Drivers** are the reasons behind a rate, each as a rate in points. Read them
      from `payload`: take every key whose name contains `Drivers`. A key whose name
      contains `nonAccountable` (any case) holds what Walmart does not hold against the
      seller; every other such key holds the seller-accountable drivers. The table also
      has two driver columns, but they are filled for some metrics only and `null` for
      the others, while `payload` has the drivers for all of them. The
      seller-accountable drivers add up to the miss rate, within rounding; the
      non-accountable ones are outside it (rule 3).
    - Driver names to print: split the key into words and drop the trailing `Rate`
      (`lateHandoverToCarrierRate` -> "late handover to carrier"). Expand `customerReq`
      to "customer request", `EDD` to "estimated delivery date", `sww` to "Ship with
      Walmart" and `wfs` to "WFS"; leave any other abbreviation as it is written. On
      the seller response rate the drivers name the subject of the customer's message
      (cancellation, returns and refunds, track order, item issue, feedback): print
      them as "messages about {subject}", so that "cancellation" is not read as a
      cancelled order.
    - The keys of `payload` differ from metric to metric. Some metrics also carry
      Walmart's older fields `riskLevel` (`MEETS STANDARD`, `URGENT REVIEW` seen) and
      `standard` (`Above 90%`, `Below 2%`). Use the columns `risk_level` and `standard`.
  - `walmart_seller_performance_orders` - the order files behind the metrics
    (`requiresDatePeriod: true`). One row per line of a file and per day it was read:
    `date` (the read day), `metric`, `line_number`, `purchase_order_id`,
    `extra_columns`. Use the rows of the latest `date` only. `extra_columns` holds the
    file's headers with their values; `GMV loss` arrives as a number, the rest as text.
    Keys seen, per metric:
    - `OTD`: `Sales Order #`, `Carrier`, `Shipping speed`, `Expected delivery date`,
      `Actual delivery timestamp`, `Delivered late by (Days)`, `Tracking number`.
    - `CANCELLATIONS`: `Sales Order #`, `Order Line #`, `Order date`, `Cancellation
      reason`, `Cancellation timestamp`, `Item ID`, `Category`, `Item Condition`, `GMV
      loss`.
    - `ITEM_NOT_RECEIVED`: `Sales Order #`, `Order Line #`, `Order date`, `Item ID`,
      `Item name`, `Category`, `Item Condition`, `Quantity not received`, `Return
      reason description`, `Return initiated date`, `Return completed date`, `GMV
      loss`.
    - No test account had lines for returns or negative feedback: read the keys you
      find, and take as the reason the value of the key whose name contains `reason`.
  - `walmart_order_items` - one row per purchase-order line (`requiresDatePeriod:
    true`; `date` is the order date; Walmart keeps 180 days of orders). Used for the
    order counts and cancelled units by `ship_node_type` (`SellerFulfilled`,
    `WFSFulfilled` seen) and, joined on `purchase_order_id`, for `sku`, `product_name`,
    `ship_node_name`, `carrier`, `shipping_program_type` (the shipping speed, such as
    `THREE_TO_FIVE_DAY`) and `address_state`. Join on the purchase order alone: the
    `Order Line #` of an order file did not match `line_item_number` on the test
    account. `ship_node_name` is empty on WFS-fulfilled lines, and
    `cancellation_reason` was empty on every cancelled line seen.
  - `walmart_delivery_defects` - Walmart's delivery defect report, one row per order
    line and `defect_type` (`OTD` seen), current state, read daily, no date period.
    Columns used: `po_num`, `defect_type`, `sales_order`, `estimated_delivery_date`,
    `actual_delivery_date` (both `YYYY-MM-DD`), `carrier`, `tracking_number`. An empty
    report arrives as **one placeholder row** with an empty `po_num` (and `No Content
    Found` in `order_placed_date`): drop every row without a `po_num`.
  - `walmart_order_cancellations` - Walmart's cancellation report, one row per
    cancelled order line, current state, read daily, no date period. Columns used:
    `po_num`, `defect_type` (`Cancel` seen), `cancel_reason` (`Out-Of-Stock`, `Ship
    Window Expired` seen), `cancel_date` (written `YYYY-MM-DDT00:00:00.000Z`),
    `catalog_item_id` (Walmart's item id). It has no fulfilment column; that comes from
    `walmart_order_items`. On one account the cancel dates spanned close to three
    months.
  - `walmart_payment_statements` - the open settlement cycle, one row per day it was
    read (`requiresDatePeriod: true`). Columns used: `date`, `seller_status`,
    `payment_status`, `reserve_value`, `reserve_to_date_value`, `hold_amount_value`,
    `hold_dates`, `scheduled_settlement_date`, `last_updated_date`,
    `outstanding_mca_balance_value`. History starts on the day DataDoe first read it,
    which was days after the connection on one account and weeks on the other.
    `last_updated_date` ran one or two days behind `date`.
  - `walmart_shipment_protection_claims` - claims on Ship with Walmart labels, one row
    per claim, current state, no date period. Columns used: `claim_number`, `status`,
    `purchase_order_id`, `claim_amount_value`. **No test account had a row here**, so
    the columns are used as the table's description gives them.
  - `walmart_pro_seller_status` - one row per account, current state, no date period:
    `current_tier`, `eligible_tier` (`SELLER`, `Advanced`, `Pro Seller` seen). Used for
    one line of the report. Its rates are measured differently: on one account its
    on-time delivery rate was near 100 while the 90-day rate of the summary was more
    than ten points lower. Never put one in place of the other.
- Export caps: 5,000 rows per CSV export, 1,000 per JSON. Page a longer result with
  `skip`.
- A source with `enabled: false` was switched off by the user: say on the Notice line
  which table is off and what the report loses without it; do not render zeros.
  `accessAllowed: false` means your role cannot read the table: say so there.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). No Walmart account: say so and stop - this skill does not run on an
   Amazon account. Several Walmart sellers: ask which one; in a scheduled run with
   nobody to ask, report each seller in turn. The report covers one seller. On
   `walmartSellerConnection`, `needsReauthorization: true` means the data stopped
   updating and an `initialLoadStage` other than `COMPLETE` means the first load is
   still running: put either on the Notice line. A `rowCount` of 0 or null on a Walmart
   account is normal and says nothing about its data.
2. `exports_sources_get` -> resolve the eight tables above, one call per table name.
   Each call returns several candidates: take the one whose `tableName` equals the name
   and read `enabled` and `accessAllowed` on that one.
3. **The summary.** `exports_create` on `walmart_seller_performance_summary`, no
   filter, columns `metric`, `report_duration`, `rate`, `rate_trend`,
   `seller_accountable_rate`, `seller_accountable_trend`, `impacted_count`,
   `gmv_loss_value`, `standard`, `risk_level`, `recommendations`, `payload`,
   `walmart_updated_at`, `dt_updated`, JSON, `limit 1000`. For every row: the judged
   rate (rule 3); the miss rate, the allowed miss rate and the load (rule 4); the weight
   of one order (rule 5); the drivers from `payload`; the parsed `recommendations`.
   The header of the report takes the latest `walmart_updated_at` of all rows, turned
   into a UTC time, and the oldest `dt_updated`. **Stale:** when that latest Walmart
   update is more than 48 hours before the run, or the `dt_updated` of a row is, say
   so on the Notice line, with the metrics it concerns.
4. **Coverage.** `exports_create` on `walmart_order_items`, `from` = today minus 89
   days, `to` = today, `groupBy [ship_node_type]`, aggregations
   `countDistinct(purchase_order_id)` as `orders`, `min(date)` as `first_order` and
   `sum(quantity_cancelled)` as `cancelled_units`, `columns` = `ship_node_type` and the
   three aliases, JSON, `limit 100`. An empty `cancelled_units` is 0. `first_order` is
   the first order inside the 90 days. The Coverage line prints it for the
   seller-fulfilled orders only: when it is the first day of the window, those orders
   started before it, so print "since before the window" in place of the date. With
   the summary of step 3, pick the coverage case of rule 7.
5. **Classify.** Every row: flagged (rule 1), past the standard (rule 4), close or
   hanging on one order (rule 5). Every metric: flagged, close or clear, its worst
   window, its reading when flagged (rule 2), Walmart's trend on the worst window (rule
   6). Then the verdict: the level verdict of rule 1, changed by the coverage case of
   rule 7.
6. **Payments.** `exports_create` on `walmart_payment_statements`, `from` = today minus
   13 days, `to` = today, columns `date`, `seller_status`, `payment_status`,
   `reserve_value`, `reserve_to_date_value`, `hold_amount_value`, `hold_dates`,
   `scheduled_settlement_date`, `last_updated_date`, `outstanding_mca_balance_value`,
   JSON, `limit 100`. Take the row with the latest `date` and apply rule 12. No row:
   print "no payment statement in DataDoe for the last 14 days" and write nothing about
   a reserve or a hold.
7. **All clear?** When no metric is flagged and none is close, skip steps 8 and 9.
8. **Orders behind the flagged and the close metrics.**
   - **8a. What the files hold.** `exports_create` on
     `walmart_seller_performance_orders`, `from` = today minus 6 days, `to` = today,
     `groupBy [date, metric]`, aggregation `count(line_number)` as `line_count`,
     `columns` = `date`, `metric`, `line_count`, JSON, `limit 1000`. The seven days
     only serve to find the latest read: take the latest `date` and use no earlier
     day. No rows: print "DataDoe holds no line of Walmart's order files for this
     account" on each flagged or close metric that has an order file, skip 8b and 8c,
     and go on with 8d.
   - **8b. The lines of every file.** `exports_create` on the same table, `from` and
     `to` = that latest date, no filter, columns `metric`, `line_number`,
     `purchase_order_id`, `extra_columns`, JSON, `limit 1000`; when 8a counts more than
     1,000 lines, CSV, `limit 5000`, `orderByColumn line_number`, paged with `skip`.
     Parse `extra_columns` and drop the totals lines (rule 8). The reason of a line is
     its `Cancellation reason` or `Return reason description`; an on-time delivery line
     has its days late instead. Orders are printed for the flagged and the close
     metrics only; the files of the clear metrics serve step 8e.
   - **8c. SKU, ship node, carrier, state.** `exports_create` on `walmart_order_items`,
     `from` = today minus 179 days, `to` = today, filter `purchase_order_id in` the
     purchase orders to print (200 per export), columns `date`, `purchase_order_id`,
     `sku`, `product_name`, `ship_node_type`, `ship_node_name`, `carrier`,
     `shipping_program_type`, `address_state`, CSV, `limit 5000`. Join on
     `purchase_order_id`. A purchase order with several lines: print each SKU. An order
     with no row here: print it with what the file gives.
   - **8d. The delivery defect report.** `exports_create` on
     `walmart_delivery_defects`, columns `po_num`, `defect_type`, `sales_order`,
     `estimated_delivery_date`, `actual_delivery_date`, `carrier`, `tracking_number`,
     CSV, `limit 5000`. Drop the placeholder rows.
   - **8e. Cross-check and patterns.** For every order to print, look up its purchase
     order in the files of the other metrics and in the defect report (`po_num`):
     - found in another file: add "also in the {metric} file" with that line's reason
       or days late, and list the order under "Orders behind more than one metric" -
       also when the other metric is clear. `{metric}` is the name to print without
       "rate" ("the on-time delivery file");
     - an item-not-received order with an actual delivery date in the on-time delivery
       file or in the defect report: add "delivered {date}, {n} days late by Walmart's
       own file - reported as not received, then delivered", and leave the days late
       out of the "also in" part, so that they are printed once;
     - when on-time delivery is flagged or close, add the late orders that are in the
       defect report and not in its file, marked "from the delivery defect report".
     Then the patterns of rule 9, per metric.
   A flagged or close metric with no order file (rule 8): print its drivers and
   "Walmart gives no order list for this metric". A metric that has an order file and
   is flagged on the 60- or 90-day window only: add "the order file covers 30 days, so
   the orders behind this flag can be older than the file".
9. **Walmart's recommendations** for the flagged and the close metrics (rule 11), as
   "title (link)".
10. **The cancellation report.** `exports_create` on `walmart_order_cancellations`,
    columns `po_num`, `defect_type`, `cancel_reason`, `cancel_date`, `catalog_item_id`,
    CSV, `limit 5000`. No rows: print the cancelled units of step 4 alone. Otherwise
    `exports_create` on `walmart_order_items`, `from` = today minus 179 days, `to` =
    today, filter `purchase_order_id in` the `po_num` values (200 per export), columns
    `purchase_order_id`, `sku`, `ship_node_type`, CSV, `limit 5000`, and split the
    report's lines by `ship_node_type`; a line with no order row is "fulfilment
    unknown". Per group: the count of lines, the count per `cancel_reason`, the range
    of `cancel_date`, and the items (`catalog_item_id`) with two or more lines. Print
    the SKU next to an item id only when the item's orders in the join carry a single
    SKU.
11. **Claims and tier** - one line each.
    - `exports_create` on `walmart_shipment_protection_claims`, columns
      `claim_number`, `status`, `purchase_order_id`, `claim_amount_value`, JSON, `limit
      1000`: the count per `status`, and for an order printed in step 8 that has a
      claim, the claim's number, status and amount on that order's line. No rows: leave
      the line out.
    - `exports_create` on `walmart_pro_seller_status`, columns `current_tier`,
      `eligible_tier`, JSON, `limit 10`.
12. **Rank and report.** Flagged metrics first: a level the skill does not know, then
    the `Urgent` ones, then the `Monitor` ones; inside a level by the load of the worst
    window, highest first, and a row without a load last. The order inside a level is
    by load alone: the reading says which flag is recent. Then the close metrics by
    load, highest first, then the clear ones the same way. On equal loads keep the
    order of the metric table. Fill the output format.

## Output format

Leave out a block or a closing line that has nothing to report, but never drop a 0
inside a line. Write the singular after a count of 1 ("1 order", "1 metric", "1
customer", "1 order line"), and print rates with at most two decimals.

```
Walmart Account Health · {account} · Walmart's figures of {YYYY-MM-DD HH:MM} UTC · read by DataDoe {YYYY-MM-DD HH:MM} UTC
Notice: {connection needs reauthorization | first load still running | {table} is switched off: {what the report loses} | Walmart's figures are more than 48 hours old | {metric names}: last read by DataDoe more than 48 hours ago}
Overall: {seller status {status} · }{payment status {status} · }{URGENT | MONITOR | ALL CLEAR | DATA GAP | NO DATA | {a level this skill does not know}} - {the one-line reason}
Coverage: orders in the last 90 days: {s} seller-fulfilled{ ({p}% of all, {the first on {date} | since before the window})}, {w} WFS-fulfilled{, {o} {other ship_node_type}} · Walmart reports {k} of the 8 core metrics{ · not reported: {metric names}} - {the coverage sentence}
Payments (statement read {date}, last updated by Walmart {date}): seller status {status}, payment status {status} · reserve: {none | ${r} this cycle, ${rt} to date | not stated} · hold amount: {${h}{ for {hold_dates}} | not stated}{ · dates listed without an amount: {hold_dates} - the data does not show whether money is held} · settlement scheduled {date}{ · outstanding MCA balance ${m}}

FLAGGED BY WALMART ({n} metrics)
  Metric     Worst window  Rate     Standard     Walmart's level  Load    Trend     Counted
  {name}     {d} days      {rate}%  {standard}   {level}          {load}  {trend}   {n} {orders | customers} impacted · one {order | customer} = {w} points of the rate{ · this flag hangs on one {order | customer}}{ · GMV loss ${g} (Walmart's figure)}
    Other windows: {d} days {rate}% {level}{ (close)} · {d} days not reported · ... | Other windows: none reported
    Reading: {recent - flagged on {windows} | older - flagged on {windows}, Good on the shorter ones reported | no shorter window reported - flagged on {windows}}
    {Walmart's level is {level} although the figures are {past | inside} the standard: Walmart's level stands.}
    Seller-accountable drivers: {driver} {x} points · ...
    Not held against you: {driver} {x} points · ...
    Orders in Walmart's 30-day file (read {date}): {n}
      {sales order} (PO {purchase order}) · ordered {date} · {reason | {n} days late} · {sku} ({product}) · ship node {name} · {carrier} · {shipping speed} · {state}{ · also in the {metric} file{: {reason | {n} days late}}}{ · delivered {date}, {n} days late by Walmart's own file - reported as not received, then delivered}{ · from the delivery defect report}{ · claim {number}: {status}, ${amount}}
      In common: {value} on {k} of {n} orders{ · ...} | one order, no pattern | no value shared by two or more orders
    {Orders: Walmart gives no order list for this metric. | Orders: no lines for this metric in the order files DataDoe holds. | Orders: DataDoe holds no line of Walmart's order files for this account.}
    {The order file covers 30 days, so the orders behind this flag can be older than the file.}
    Walmart's general advice on this metric: {title} ({link}) · ...

CLOSE TO THE STANDARD ({n} metrics; Walmart's level is Good)
  {name}     {d} days      {rate}%  {standard}   Good             {load}  {trend}   {n} {orders | customers} impacted{ · one {order | customer} = {w} points of the rate} · {one more would put it past the standard}{ · }{three quarters or more of what Walmart allows is used}
    {the same lines as above, without Reading}

CLEAR ({n} metrics)
  {name}: Good on all {n} windows reported{ ({d}-day not reported)} · highest load {x} on {d} days: {rate}% against {standard}, {n} {orders | customers} impacted{ · Walmart's trend on the {d}-day window: worse, rate {up | down}}
  {name}: Good on all {n} windows reported{ ({d}-day not reported)} · {rate}% on every window against {standard}
  {name}: Good on the {d}-day window, the only one Walmart reports · {rate}% against {standard}, {n} {orders | customers} impacted

Orders behind more than one metric: {sales order} - {metric 1} ({reason}) and {metric 2} ({reason})
Cancelled units on the orders of the last 90 days: {u} on WFS-fulfilled orders, {v} on seller-fulfilled orders.
Walmart's cancellation report, WFS-fulfilled: {n} order lines, cancelled between {date} and {date} - {reason}: {k}, ... · items with two or more lines: {item id}{ ({sku})} ({k}), ...{ · Out-Of-Stock here means Walmart's warehouse had no stock: a restock matter.}
Walmart's cancellation report, seller-fulfilled: {n} order lines, cancelled between {date} and {date} - {reason}: {k}, ...
Walmart's cancellation report, fulfilment unknown: {n} order lines - {reason}: {k}, ...
The report is not the full list of cancellations. {Walmart's cancellation rate is a separate figure, measured on the orders you fulfil yourself: {rate}% on the {d}-day window. | Walmart reports no cancellation rate for this account.}
Shipment protection claims: {n} ({status}: {k}, ...)
Pro Seller: current tier {tier}, eligible tier {tier}{ - measured on other orders and windows; it does not offset a flag above}.
What Walmart can do when a standard is missed is in its seller performance policy; whether it has opened an action on this account is in Seller Center > Performance, not in this data.
```

How to fill the lines:

- **Notice** - only when there is something to say; several notices are joined with
  " · ".
- **Overall** - a `seller_status` or `payment_status` other than `ACTIVE` comes first;
  with one of them the verdict word ALL CLEAR is replaced by "no metric flagged".
- **The one-line reason:**
  - URGENT or MONITOR: the top flagged metric as "{name} {rate}% on the {d}-day window
    against {standard}", then "on {n} {order | customer}" when the flag hangs on one
    order, then the reading in brackets, then "plus {k} other flagged metrics" when
    there are any. In the data-gap case add " · DATA GAP: {names} not reported".
  - ALL CLEAR: "all {k} metrics Walmart reports are Good on every window reported";
    with one metric, "{name}, the only metric Walmart reports, is Good on its {d}-day
    window". Then add ", for a WFS-only account" in the WFS-only case, and after it
    "; close to the standard: {names}" when a metric is close.
  - DATA GAP: "the {k} metrics Walmart reports are Good, and its summary has no row
    for a seller-fulfilled metric although {s} seller-fulfilled orders exist".
  - NO DATA: "Walmart's summary has no row for this account".
- **The coverage sentence** - "seller-fulfilled metrics reported"; or "DATA GAP: no row
  for a seller-fulfilled metric although seller-fulfilled orders exist"; or "no order
  in the last 90 days"; or "WFS only: Walmart fulfils every order and reports none of
  the seller-fulfilled metrics for this account". Print the share with one decimal, and
  leave the bracket out when the seller-fulfilled count is 0. The "not reported" part
  is printed in the first case only, where it names the core metrics without a row.
- **Rate** - the judged rate, in the table and in "Other windows". When
  `seller_accountable_rate` is set and differs from `rate`, print "{judged}%
  seller-accountable ({rate}% overall)" on the worst window.
- **Reading** - `{windows}` names every flagged window of the metric, shortest first:
  "the 60-day window", "the 60- and 90-day windows".
- **Trend** - `neutral`: "no change". `red_*`: "worse, rate {up | down}". `green_*`:
  "better, rate {up | down}". Any other value: as Walmart writes it. When the judged
  rate is the seller-accountable one, use `seller_accountable_trend`, then the
  `payload` key named in the Configuration section, then `rate_trend`; for every other
  row, `rate_trend`.
- **Counted** - "customers" or "orders" by the metric table, on every line that prints
  a count; for a code outside the first eight, "{n} impacted". The weight and the
  "hangs on one" part only when `impacted_count` is 1 or more.
- **Drivers** - the drivers of the worst window, highest first, and only the ones above
  0. Leave a drivers line out when nothing is above 0.
- **Orders** - `{n}` is the number of distinct purchase orders. The sales order, the
  order date, the reason and the dates come from the file; SKU, product, ship node,
  carrier, shipping speed and state from `walmart_order_items`, or from the file when
  the order has no row there. Cut a product name at 60 characters. Leave out a part
  that neither source gives.
- **CLEAR** - one line per metric: the third form when the metric has one window;
  otherwise the first when any window has a load above 0 and the second when every
  load is 0. Add "judged on the seller-accountable rate; overall rate {r}%" when the
  two rates differ on the window printed, and Walmart's trend for every window whose
  trend is `red`.
- **Cancellations** - the closing sentence ("The report is not the full list ...") only
  when the report has lines. `{d}` is the worst window of the cancellation rate (rule
  2).
- **Payments** - reserve "none" when both reserve fields are 0 and "not stated" when
  both are empty; hold amount "not stated" when it is empty or 0. The dates part only
  when `hold_dates` is filled and no hold amount is stated; with an amount, print the
  dates after it. The MCA balance only when it is above 0.
- **Pro Seller** - add the part after the dash only when a metric is flagged.
- **All clear** - the header, the Notice line if any, Overall, Coverage, Payments, the
  CLEAR block (its heading and its lines) and the closing lines that have something to
  report; the last sentence is always printed. No tables, no drivers, no orders, no
  recommendations.
- **WFS only** changes the Overall and the Coverage line and nothing else: a flagged
  metric of a WFS-only account gets its full block.
- **DATA GAP** - Overall and Coverage name the gap; the rows that exist are printed in
  their blocks as usual.
- **NO DATA** - the header without Walmart's time, Overall, Coverage, Payments and the
  closing lines. Nothing is graded.

## Worked example (illustrative)

A seller who ships most orders through WFS and a few from an own warehouse asks whether
the Walmart account is safe. Walmart's figures are from yesterday. In the last 90 days
the account had 120 seller-fulfilled and 6,400 WFS-fulfilled orders, and Walmart reports
all eight core metrics. Two are flagged. The seller response rate is `Urgent` on the
60-day window: 66.67% against `95% or above`, a load of 6.67, on 1 impacted customer -
one customer is 33.33 points, so this flag hangs on one customer. The 14- and 30-day
windows are `Good` at 100%, so the reading is "older": the miss is leaving the short
windows. Walmart gives no order list for this metric; the driver reads "messages about
cancellation". The late shipment rate is `Monitor` on the 30-day window: 6.25% against
`5% or below`, a load of 1.25, on 3 orders, driver "late handover to carrier". One order
fewer would leave it at 4.17%, inside the standard, so this flag hangs on one order too.
It has no order file either. On-time delivery is `Good` and close: the overall rate is
88.5%, the seller-accountable rate 92% against `90% or above`, a load of 0.80. Its order
file holds 4 orders; joined to the orders table, 3 of the 4 went out with the same
carrier from the same ship node. One of the 4 is also in the item-not-received file as
lost in transit: the report prints it under "Orders behind more than one metric"
although item not received is clear, with the day it was delivered. The other five
metrics are `Good` with loads under 0.50. The payment statement shows seller and payment
status `ACTIVE`, no reserve, no hold amount and no hold dates. The orders show 60
cancelled units on WFS-fulfilled orders; Walmart's cancellation report lists 22 lines,
all WFS-fulfilled and `Out-Of-Stock`, 9 of them on two items, and the cancellation rate
is 0: the report prints the three figures side by side, calls the out-of-stock lines a
restock matter and says that the rate is measured on the seller-fulfilled orders. The
headline reads "URGENT - seller response rate 66.67% on the 60-day window against 95%
or above, on 1 customer (older), plus 1 other flagged metric".

A second seller ships everything through WFS. Walmart's summary holds one row, negative
feedback, `Good` at 0.9% against `2% or below`. The report says: negative feedback
rate, the only metric Walmart reports, is Good on its 60-day window, for a WFS-only
account; Walmart reports none of the seller-fulfilled metrics because it fulfils every
order; no reserve; no hold amount, with dates listed that do not show whether money is
held. A handful of lines, no tables.

## Quality self-check

- Did I take the level and the standard from Walmart's rows, with no threshold of my
  own?
- Did I read rates as percentages, not fractions?
- Did I judge each metric on `seller_accountable_rate` where it is set, and print the
  overall rate next to it where the two differ?
- Did I report each metric by its worst window, show the other windows, and print a
  missing window as "not reported", not as 0?
- Did I rank by Walmart's level and then by load, not by impacted orders or GMV?
- Did I decide "past the standard" and "close" on the rates themselves, not on a
  rounded load?
- Did I print the weight of one order where a row has one, and say in the headline
  when the top flag hangs on one order?
- Did I decide the coverage case - seller-fulfilled metrics reported, data gap, no
  orders, WFS only - before the verdict, and print it on the Coverage line?
- Did I avoid "all clear" when seller-fulfilled orders exist and the summary has no row
  for a seller-fulfilled metric, and when a status is not `ACTIVE`?
- Did I read the drivers from `payload`, and keep the non-accountable ones out of the
  rate?
- When a metric is flagged or close: did I read every order file, drop the totals
  lines, and take the counted orders from `impacted_count`?
- Did I check each printed order against the other files and the defect report, and
  say so when an order reported as not received was delivered?
- Did I say when a flag sits on a window longer than the 30 days of the order file,
  when a metric has no order file, and when the files hold no line for it?
- Did I state a pattern only when two or more orders share it?
- Did I print the cancelled units, the cancellation report and the cancellation rate
  side by side - the rate in the closing sentence as a rate of the seller-fulfilled
  orders, or the note that Walmart reports none - without adding them up or calling
  the report complete?
- When the delivery defect report was read: did I drop its placeholder row?
- Did I print the reserve and hold fields as the statement states them, and hold dates
  without an amount as exactly that?
- Did I print Walmart's recommendations as Walmart's general advice and add no
  diagnosis of my own under its name?
- Did I print a `red` trend on a clear metric?
- Did I avoid every forecast - recovery date, suspension risk, lost sales?
- For a healthy account, is the report short?

## Common mistakes

- Grading a metric against a remembered Walmart threshold instead of the `standard`
  and `risk_level` in the row.
- Reading `0.37` as 37% or `93.33` as a fraction - rates are percentages.
- Calling on-time delivery failed because `rate` is under the standard, when the
  seller-accountable rate is above it and Walmart's level is `Good`.
- Adding "customer changed mind" or "customer request" to the returns or cancellation
  rate.
- Reporting the 30-day window only and missing an `Urgent` on the 60-day one, or the
  other way round.
- Treating a missing window or a missing metric as 0 or as `Good`.
- Writing "healthy on every metric" for a WFS-only account - Walmart reports one of
  them.
- Calling an account all clear when seller-fulfilled orders exist and the summary has
  no row for their metrics.
- Listing `OTS`, `SFLA` and `CMA` as "not reported" on every account, as if they were
  a gap.
- Ranking by the number of impacted orders - one order can be `Urgent` and thirty-five
  can be `Good`.
- Leading with "URGENT, response rate 50%" and leaving "1 customer" to the table.
- Counting the lines of an order file as the orders Walmart holds against the seller,
  or the totals line as an order.
- Writing "0 orders" for a metric whose file is empty or not loaded.
- Reading only the files of the flagged metrics and missing that a "lost" order was
  delivered late.
- Reading the `Order Line #` of a file as `line_item_number`.
- Reading the cancellation report as the cancellation rate, or as the full list of
  cancelled orders.
- Printing the cancellation rate next to the WFS lines of the report with no scope, as
  if it were a rate of those lines.
- Rounding a load in binary floating point: a load that ends on a half then prints one
  hundredth low.
- Calling every WFS cancellation a stock matter - that holds for `Out-Of-Stock`.
- Parsing the placeholder row of an empty delivery defect report as a late order.
- Writing "payments on hold" from `hold_dates` alone, "no hold" when there is no
  statement row, or an explanation of a low payout from a statement that shows none.
- Using the Pro Seller rates in place of the performance rates, or reading an eligible
  Pro Seller tier as a sign that a flag does not matter.
- Reading the drivers from the two driver columns and finding them empty - they are in
  `payload`.
- Reading "cancellation" under the response rate as a cancelled order - it is the
  subject of the customer's message.
- Estimating Walmart's denominator from the order counts and printing it as Walmart's.
- Splitting a CSV line on commas - an account name can hold one.
- Presenting Walmart's help-article titles as its diagnosis of the account.
- Predicting a suspension, or promising that a flag clears on a given day.

## Notes

- Read-only. It changes nothing on Walmart; you act in Seller Center.
- Walmart US only. Rates, standards, risk levels, trends, drivers, GMV loss and
  recommendations are Walmart's own, shown as Walmart sends them. The load, the "close"
  and "hangs on one order" tests, the weight of one order and the window reading are
  this skill's.
- The summary is the current state. This skill keeps no history and draws no chart.
- Outside this skill: the Pro Seller badge criteria, restock quantities for WFS,
  appeals, and the payout reconciliation. The report names each where it comes up and
  stops there.
- A DataDoe skill, built on DataDoe `walmart_seller_performance_summary` (metrics,
  standards, risk levels, drivers, recommendations), `walmart_seller_performance_orders`
  and `walmart_delivery_defects` (the orders behind the metrics), `walmart_order_items`
  (fulfilment type, cancelled units, SKU, ship node, carrier),
  `walmart_order_cancellations` (Walmart's cancellation report),
  `walmart_payment_statements` (reserve and hold), `walmart_shipment_protection_claims`
  and `walmart_pro_seller_status`.
