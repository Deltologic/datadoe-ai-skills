---
name: vendor-forecast-cover-check
description: >-
  Set Amazon's own demand forecast against the stock Amazon holds and the purchase orders
  still open, per ASIN, for an Amazon vendor: weeks of cover for the next 8 weeks, the
  products that will run short and by how many units, whether Amazon is ordering them
  from you at all, and the ones Amazon holds too much of. From the latest weekly forecast
  snapshot and the latest day of inventory, never added across days. Live from DataDoe,
  read-only. Use for "demand forecast", "vendor
  forecast", "weeks of cover", "will I run out", "out of stock risk", "what will Amazon
  order", "overstock at Amazon", or "forecast against stock".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Vendor Forecast Cover Check
  access: read
  category: Inventory
  interface: mcp
  output: report
---

# Vendor Forecast Cover Check

Amazon tells a vendor how much customer demand it expects for every product, week by
week. It also knows how many units it has and how many are on confirmed purchase orders.
This skill puts the two side by side: for the next 8 weeks, how many weeks of demand does
the stock cover, which products run short, and which sit too deep. For the short ones it
checks the purchase orders of the last 60 days: a product Amazon orders and the vendor
turns down is a different problem from one Amazon does not order.

It reads only. It answers "where will Amazon run short", not "what will Amazon order":
the forecast is expected customer demand, not a commitment to buy.

## When to use this

- Planning production or purchasing against what Amazon expects to sell.
- Before a peak, to see which products Amazon is thin on.
- A product keeps going out of stock at Amazon and you want to see it coming.
- Trigger phrases: "demand forecast", "weeks of cover", "will I run out", "out of stock
  risk", "overstock at Amazon", "forecast against stock".

## The framework. One snapshot, one day, eight weeks

### 1. The forecast: the latest snapshot only

- `amazon_vendor_forecasting` keeps one snapshot per week (`date` is the day the
  forecast was read). Each snapshot holds about 48 forecast weeks per ASIN. **List the
  snapshot dates first and use only the latest.** Adding snapshots together multiplies
  the demand.
- The forecast weeks are text (`start_forecasting_date`, `YYYY-MM-DD`). A date comparison
  on them is rejected: select the weeks as a list (`in`).
- **Take 8 forecast weeks in a row, starting at the stock day.** The first week is the
  one whose first day is closest to the day after the stock day (section 2). With a
  weekly forecast that is at most 3 days off. Say which way: days after the stock day
  and before the first week are not counted, so cover reads a little high; days of the
  first week up to the stock day are counted although they are over, so cover reads a
  little low. Starting the 8 weeks at the next full week after today instead leaves up to two
  weeks of demand out.
- Per ASIN (`child_asin`) add up, over those 8 weeks,
  `weekly_forecast_70_confidence_level_customer_demand_units` (P70) and
  `weekly_forecast_90_confidence_level_customer_demand_units` (P90). An ASIN listed under
  several vendor codes is added up.
- **Say how old the snapshot is.** Older than 10 days: say that this week's snapshot is
  missing. Name any week without a snapshot in the last 70 days.
- **Check the snapshot is new.** Add up the P70 per forecast week for the latest two
  snapshots. When every week they share carries the same total in both, the latest is a
  copy of the one before: say so and use it with that warning.

### 2. The stock: one day, never added

- `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`, the daily table,
  manufacturing view. Stock figures are end-of-day snapshots: **never add days.**
- Use the single latest date on which
  `manufacturing_retail_sellable_on_hand_inventory_units` is filled for about as many
  ASINs as on the days before it (nine in ten or more). The newest day is often only
  half loaded: it has rows, but no on-hand figures yet, or figures for a fraction of the
  ASINs.
- **Stock = sellable on hand + open purchase order units**
  (`manufacturing_retail_open_purchase_order_units`). A negative value counts as 0. A
  blank value counts as 0, and so does an ASIN with a forecast and no row on that day.
- **A blank on-hand is not a confirmed zero.** The column holds real zeros too, so a
  blank can be a figure that was not loaded. Mark every such line ("on hand 0 (blank)"),
  and say how many of the short ASINs, with how many of the units missing, rest on a
  blank: on some accounts that is most of the short list.
- Do not use the weekly or monthly table for stock, and do not add the sourcing view to
  the manufacturing view: both double the figure.
- Say which day the stock is from and how old it is. Receipts since then are not in it.

### 3. Weeks of cover

- **Weeks of cover = stock / (8-week P70 / 8).**
- Skip ASINs whose 8-week P70 is under 8 units (less than one unit a week): their cover
  is noise. Say how many were skipped. Both lists and all totals are over the ASINs
  that are kept.
- **Short:** cover under 4 weeks. Rank by the units missing to cover 8 weeks of P70
  (8-week P70 minus stock).
- **Over-covered:** stock above the 8-week P90. Rank by the excess units.
- Counts under 2, 4 and 8 weeks are cumulative: say so.
- An ASIN is short by its unrounded cover. Show units as whole numbers and cover with
  one decimal; add totals up before rounding.
- Show up to 10 lines of each block of the short list and the 10 largest of the
  over-covered list; the rest goes into the file. Cut product names at about 60
  characters.

### 4. Is Amazon ordering the short products from you?

A forecast is demand. Whether that demand reaches the vendor as purchase orders is a
second question, and the answer splits the short list.

- Read the purchase orders of the last 60 days, today included, from
  `amazon_vendor_purchase_orders_status`, for all ASINs, and join them to the short list:
  units ordered, accepted and rejected, in single units (a quantity in cases times the
  case size).
- **Ordered, and half or more of it rejected** (rejected units against ordered units).
  Amazon asked and the vendor turned it down. This is the part of the gap the vendor can
  close: it leads the answer.
- **Ordered and accepted.** The normal case, and it takes the orders that are not
  answered yet. What is still to arrive is already in the stock as open purchase order
  units.
- **Amazon often orders again what was rejected.** Units ordered over 60 days can
  therefore count the same demand week after week. Give the share that was rejected,
  and do not call the rejected units lost demand.
- **Not ordered in 60 days.** Amazon expects the demand and is not buying the product
  from this account. The data does not say why: the product may not be orderable, it may
  be bought under another vendor code or from another supplier, or Amazon may be selling
  down a large earlier order. Show these apart, with their units, and say to check them
  in Vendor Central. Do not present them as units to ship.
- **When was it last ordered?** For the products not ordered in 60 days read the last
  12 months of the same table: the first and the last purchase order date per ASIN.
  "Ordered until October, not since" tells the vendor where to look. A product with no
  row has no purchase order in the table: say how far back the table reaches (the
  earliest date of the export), not "never ordered".
- **How fresh is the purchase order table?** State the latest purchase order date of
  that export. Older than 14 days: say that the split can miss recent orders.
- **Units shipped in the 30 days up to the stock day** go on every line
  (`manufacturing_retail_shipped_units`, a flow, so days can be added; the last day can
  be partly loaded). Not ordered in 60 days and fewer units shipped than a tenth of what
  the forecast expects for 30 days: the product is not being sold at all. Mark the line
  "not being sold".
- When the purchase order table is off or holds no rows for the period, leave this
  check out and say so. The short list is then demand against stock only.

### 5. Open purchase order units move

They can change several times over from one day to the next as Amazon confirms and
receives. Give the over-covered products as a count and a short list, with the stock day
next to it, and say how many are over the P90 only because of open purchase order units.

## What it does not do

- **Tell what Amazon will order.** The forecast is customer demand, without safety stock.
- **See the vendor's own warehouse** or production plan.
- **Propose purchase order answers.** Use the Vendor PO Desk.
- **Seller accounts.** For FBA use the Restock Priority Alert.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- **One vendor account per run,** by the exact name the user gives. Read only.
- **Horizon:** 8 weeks by default. Another horizon the user asks for changes every "8"
  above.
- **Export rules:** each `exports_create` call needs `limit` and `outputType`. Look the
  table up with `exports_sources_get` and take `id`, `enabled` and `requiresDatePeriod`;
  a table that is off is named, with where to turn it on (Settings > Data). An export
  whose `rowCount` equals its `limit` is cut off: aggregate, or read in parts. In a
  grouped export `columns` holds the groupBy fields and the aliases of the aggregations.
- **Day ranges count today in:** "the last 60 days" is today and the 59 days before.
- **Work it out in code** when the catalog has more than a few dozen ASINs.

### The exports

| For | Source | Request |
| --- | --- | --- |
| snapshot dates | Weekly Customer Demand (`amazon_vendor_forecasting`) | the last 70 days; `groupBy ["date"]`; `countDistinct` of `child_asin` as `asins` |
| the forecast weeks, and the copy check | Weekly Customer Demand | the latest two snapshot dates; `groupBy ["date", "start_forecasting_date"]`; `sum` of the P70 column |
| the forecast | Weekly Customer Demand | `date` = the latest snapshot (`from` and `to` both that day); `start_forecasting_date in` the 8 weeks, as one comma-separated list; `groupBy ["child_asin"]`; `sum` of the P70 and P90 columns |
| the day with stock | Sales, Traffic & Inventory by ASIN & Date (`amazon_vendor_sales_traffic_and_inventory_by_child_and_date`) | the last 14 days; `groupBy ["date"]`; `count` of `manufacturing_retail_sellable_on_hand_inventory_units` as `filled` (a count leaves blanks out) |
| the stock | the same table | that one day; `child_asin`, `manufacturing_retail_sellable_on_hand_inventory_units`, `manufacturing_retail_open_purchase_order_units` |
| recent sales | the same table | the 30 days up to the stock day; `groupBy ["child_asin"]`; `sum` of `manufacturing_retail_shipped_units`, `countDistinct` of `date` |
| purchase orders | Vendor Purchase Order Status (`amazon_vendor_purchase_orders_status`) | the last 60 days; `groupBy ["asin", "ordered_quantity_unit_of_measure", "ordered_quantity_unit_size"]`; `sum` of `ordered_quantity`, `accepted_quantity`, `rejected_quantity` |
| the last order | the same table | the last 12 months; `groupBy ["asin"]`; `max` and `min` of `date` as the last and the first order date, `countDistinct` of `purchase_order_number` |
| product names | Vendor Listings (`amazon_vendor_listings`) | `child_asin`, `item_name`; an ASIN can have several rows, take the first name; with no row, show the ASIN alone |

The forecast weeks start on the same weekday as the snapshot. Build the list of 8 week
dates from the weeks the latest snapshot holds, not from the calendar. In the purchase
order export the accepted and rejected quantities of a line are in the unit of the
order, so each group converts with its own case size.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> the vendor account, by its exact name. A seller account:
   stop.
2. Snapshot dates; take the latest and note its age and any missing week.
3. The latest day with on-hand figures; the stock of that day.
4. The forecast weeks of the latest two snapshots: the copy check, and the 8 weeks that
   start at the stock day; the forecast per ASIN.
5. Shipped units of the 30 days up to the stock day; product names.
6. Cover per ASIN, the skips, the groups, the two lists.
7. Purchase orders of the last 60 days and the last order date per ASIN; split the short
   list.
8. Report (output format below), with the per-ASIN table as a file.

## Output format

```
VENDOR FORECAST COVER - <account> - <date>
Forecast snapshot <date> (<n> days old), weeks starting <first> to <last>. Stock of <date> (<n> days old).
<n> days between the stock day and the first week are not counted (or: <n> days of the first week were over on the stock day).
<n> ASINs with a forecast, <n> kept, <n> skipped (under 8 units in 8 weeks).

Demand, 8 weeks: P70 <units>, P90 <units>
Stock: <units> sellable on hand + <units> on open purchase orders = <units>
Cover overall: <x> weeks at P70
Under 2 / 4 / 8 weeks of cover (cumulative): <n> / <n> / <n> ASINs
Blank on-hand counted as 0: <n> ASINs (<n> more have no row on that day). Negative open purchase order units counted as 0: <n>.

SHORT (cover under 4 weeks): <n> ASINs, <units> units missing to cover 8 weeks
Of these, <n> ASINs with <units> units missing rest on a blank on-hand figure.
Purchase orders of the last 60 days (<first date> to <last date>; latest purchase order in the table: <date>):
  ordered, half or more rejected by you: <n> ASINs, <units> missing
  ordered and accepted: <n> ASINs, <units> missing
  not ordered: <n> ASINs, <units> missing

ORDERED BY AMAZON (<n> of <n> shown)
<ASIN> <name> | on hand <units> | open PO <units> | P70 <units> | cover <x> weeks | missing <units> | shipped 30 days <units> | ordered <units>, <share> rejected
...
NOT ORDERED IN 60 DAYS - check in Vendor Central (<n> of <n> shown)
<ASIN> <name> | on hand <units> | open PO <units> | P70 <units> | cover <x> weeks | missing <units> | shipped 30 days <units> | last ordered <date, or "no order since <earliest date in the table>"> [| not being sold]
...
OVER-COVERED (stock above 8-week P90), stock of <date>: <n> ASINs, <units> excess units, <n> of them only because of open purchase orders
<ASIN> <name> | stock <units> | P90 <units> | excess <units>
...
```

- Say once: the forecast is expected customer demand, not an order; P70 means Amazon
  expects demand at or below that figure 70% of the time, P90 is the cautious case; cover
  counts open purchase orders as if they arrive in full and on time.
- Lead with two or three sentences above the block: is Amazon short overall, how much
  of the gap follows from the vendor's own rejections, and how much is not ordered.
- Each block is ranked by the units missing, the products with half or more rejected
  first inside "ordered by Amazon".
- Below the block, under "About the data": a missing snapshot week, the copy check, the
  blank on-hand caveat, the days of shipped data, and that the counts are cumulative.
- `<date>` in the first line is today.

## Worked example (illustrative)

Snapshot of last Sunday, stock of two days ago. An ASIN with an 8-week P70 of 800 units
(100 a week) has 150 sellable on hand and 50 on open purchase orders: stock 200, cover
2.0 weeks, 600 units missing to cover 8 weeks. Another has a P70 of 400 and a P90 of 520
with 900 units in stock: 18 weeks of cover, 380 units above the P90.

The first ASIN was on purchase orders for 1,200 units in the last 60 days and the vendor
rejected 900 of them, 75%: it leads the answer, because the gap is the vendor's own
supply. A third short ASIN, with 700 units missing, was on no purchase order in 60 days
and was last ordered ten weeks ago: it goes into the second block, with that date and
the note to check it in Vendor Central.

## Quality self-check

- One snapshot only, and its date and age stated?
- Were the 8 weeks taken from the weeks the snapshot holds, starting at the stock day,
  and is the gap in days stated?
- Stock from one day, the latest with on-hand figures, manufacturing view only?
- Blank and negative values counted and reported, and every line with a blank on-hand
  marked?
- Low-demand ASINs skipped and counted?
- Is the short list split by the purchase orders of the last 60 days, and are the
  products Amazon did not order kept apart from the ones the vendor rejected?
- Does the answer say what the forecast is, and that open purchase orders may not arrive
  in full?

## Common mistakes

- Adding up the forecast over a date range without grouping by `date`: it adds several
  snapshots together.
- Comparing the forecast week as a date. It is text.
- Adding stock over days, or taking it from the weekly table.
- Adding the sourcing and the manufacturing view.
- Using the newest day although its on-hand figures are not loaded yet.
- Calling the forecast what Amazon will order.
- Starting the 8 weeks a week or more after the stock day.
- Telling the vendor to ship units of a product Amazon has not ordered in 60 days.
- Reading "not ordered" as "not orderable". The data shows no order, not the reason.
- Adding up the units rejected over 60 days as lost demand. Amazon often orders the
  same units again.
- Reading the counts under 2, 4 and 8 weeks as separate groups.

## Notes

- Tables: `amazon_vendor_forecasting`,
  `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`,
  `amazon_vendor_purchase_orders_status`, `amazon_vendor_listings`.
- Amazon forecasts for the retail selling program (`selling_program`).
- For the purchase orders themselves, use the Vendor PO Desk.
