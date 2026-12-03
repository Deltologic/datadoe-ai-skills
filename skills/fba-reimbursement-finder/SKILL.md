---
name: fba-reimbursement-finder
description: >-
  Find the FBA units Amazon may still owe you for, before the claim window closes. Four
  checks on your own data: shipments to Amazon that were checked in short (you sent 100,
  they received 90), units lost or damaged in the fulfillment center and never reconciled,
  FBA refunds where nothing came back and nothing was paid, and removal parcels you should
  have received by now. Each candidate is set against the reimbursements Amazon already
  paid, valued at what Amazon pays per unit, and given the last day to file. It drafts the
  case text; you file the case in Seller Central. Live from DataDoe, read-only. Use for
  "reimbursements", "FBA reimbursement", "lost inventory", "missing units", "inbound
  shortage", "shipment discrepancy", "Amazon owes me", "lost in warehouse", "open a case",
  "reimbursement claim", or "refund not returned".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: FBA Reimbursement Finder
  access: read
  category: Profit & Finance
  interface: mcp
  output: report
---

# FBA Reimbursement Finder

Amazon replaces or pays for FBA units it loses or damages, but only inside a claim window,
and for a short shipment only if you ask. This skill reads your shipments, your FBA ledger,
your refunds and your removals, finds the units that look unpaid, sets them against what
Amazon already reimbursed, and tells you what to look at first and by when.

It gives you a list to act on, not a verdict. Amazon decides every claim. The skill does
not open a case or answer one: DataDoe has no Action for it. You file in Seller Central.

## When to use this

- A shipment was checked in short and you want to know whether a claim is still open.
- Weekly or monthly, to catch losses before their window closes.
- After changing agencies or tools, to see what was never claimed.
- Trigger phrases: "reimbursements", "lost inventory", "missing units", "inbound
  shortage", "shipment discrepancy", "Amazon owes me", "lost in warehouse", "refund not
  returned", "reimbursement claim".

## The framework. Four checks, one rule each

Run all four or only the ones the user asks for. Each check stands alone: a check whose
data was not read is reported as not run, never as "nothing found".

### 1. Shipments to Amazon

A closed shipment where Amazon received fewer units than you shipped.

- **Closed only.** A shipment that is still open is not judged. Deleted and cancelled
  shipments are never claims.
- **Dated.** The claim window runs from the delivery date, which DataDoe does not have.
  - The first day the FBA ledger shows a receipt for the shipment is the latest the
    delivery can have been. The deadline counted from it is the latest possible one; the
    real one is earlier by the days, sometimes weeks, between delivery and check-in. It is
    used only when the receipts in the ledger add up to the units Amazon counts as
    received (within 2%).
  - When they do not add up (the receiving began before the ledger history starts, or part
    of it is not in the ledger), the day the shipment plan was created is used: delivery
    cannot be earlier, so that deadline is safe. When both dates exist, show both.
  - A plan older than the window by more than 90 days is past it: Amazon's shipment status
    help says a shipment closes 45 days after it was created, 75 for an international one,
    and the skill allows 90.
  - A shipment that these dates cannot place is listed apart and not counted. One with no
    date at all is only counted.
- **Nothing received.** A closed shipment with no unit received and no receipt in the
  ledger was lost on the way, or never sent. Only the seller knows. It is listed apart and
  not counted.
- **Still arriving.** A shipment that received units in the last 14 days of the ledger is
  held back until its receiving has been quiet for 14 days, unless its deadline is close.
- **Late units.** The shipment table shows a shipment as of its last read. Units the ledger
  shows beyond that have arrived and come off the shortage. The SKU lines are then older
  than the total and add up to more than the missing units: say so, and take the current
  lines from Seller Central before filing. When the ledger cannot fill the gap, the
  shipment is listed apart and not counted.
- **Mix-ups are netted.** Short on one SKU and extra on another in the same shipment is
  often one product received as the other. The extra units, and units the ledger shows as
  received beyond the shipment's planned SKUs, come off the shortage. A shipment whose
  short lines are explained by its extra lines is a mix-up to reconcile, not a claim. A
  shipment that received as many units as it shipped is not read at all.
- **Paid units come off, and stay visible.** A `Lost_Inbound` reimbursement whose lines fit
  one shipment (it covers at least half of the payment) is counted as paid for that
  shipment. Any other `Lost_Inbound` payment for the same FNSKU, approved after the
  shipment arrived, is set against the oldest open shortage of that FNSKU and shown as
  possibly paid: a reimbursement does not name its shipment, so the payment may belong to
  another one. A shipment whose shortage is covered this way is listed as covered, with the
  payments, never dropped.
- **One claim per shipment.** Amazon's policy page says a second claim for the same
  shipment is declined. A shipment where a case already paid a fifth or more of the
  shortage is listed as claimed before, not as new.

### 2. Fulfillment center

Units Amazon lost (ledger adjustment codes `M`, `5`) or damaged (`E`, `6`, `7`, `H`, `K`,
`U`) in a fulfillment center, where the ledger still shows them as not reconciled.

- These are rows **to check**, not claims. Amazon reconciles most losses itself, by
  finding the unit or paying for it, and DataDoe re-reads only the last 7 days of the
  ledger: an older row keeps the state it had then.
- The skill waits 30 days after the loss before listing a row to check (its own rule, not
  Amazon's). The window closes 60 days after the loss.
- **Strong:** sellable stock that was lost, stock Amazon had damaged and then lost, or
  sellable stock damaged by the fulfillment center (`E`).
- **Weak:** the unit was already unsellable (customer damaged, defective, expired, carrier
  or distributor damaged). Also weak, unit by unit: a unit that a later reimbursement for
  the same FNSKU may cover, or that was found later. One unit paid covers one unit lost,
  the oldest first. Weak rows are shown and not counted.

### 3. Customer returns

An FBA order that was refunded, where no return reached a fulfillment center and Amazon
paid no `CustomerReturn` reimbursement for that SKU, inside the claim window after the
refund.

- These are orders **to check**, not claims. Amazon also refunds without asking for the
  item back, and its policy says those refunds are not reimbursed. Only Seller Central
  shows which is which.
- An order whose return is booked under another SKU counts as returned. An order with
  several units counts as returned when any unit of the SKU came back.
- A reimbursement that Amazon took back counts as not paid. A reversal that takes the cash
  back and puts the unit back into inventory leaves nothing owed.
- An order with a reimbursement of 0.00 is listed apart: Amazon has ruled on it and paid
  nothing. It is not counted; the seller can dispute it.
- The Returns table must reach back to 35 days before the refund. A refund older than
  that is not judged.

### 4. Removals

Removal parcels sent back to you (type `Return`) that left Amazon long enough ago to be
claimed if they never arrived, and are still inside the window.

- DataDoe cannot see whether a parcel arrived. This is a list **to confirm**: check each
  tracking number against what you received.
- Damaged units and grading disputes need photos and are not found here.

### Claim windows

Read from each store's public policy pages on 3 December 2026.

| Store | Shipment to Amazon | Fulfillment center | Customer return | Removal lost in transit |
| --- | --- | --- | --- | --- |
| US | 9 months after delivery | 60 days after the loss | day 60 to day 120 after the refund | from 15 days after the last movement, to 75 days after the shipment was created |
| CA | 9 months | 60 days | day 60 to day 105 | 15 days, to 75 days |
| UK | 6 months | 60 days | day 45 to day 105 | 15 days, to 74 days |
| DE | 6 months | 60 days | day 45 to day 105 | 15 days, to 74 days |

Where a page gives two numbers the cautious one is used: Canada says day 45 in its text and
day 60 in its table; the UK and German pages say 74 days in the text and 75 in the table.
For any other store the calculator uses the most cautious value of each column, says that
the windows are not confirmed, and leaves out rows that only a longer window would still
accept. To confirm, read that store's pages (Notes) and pass the numbers in `policy`
(Configuration). When the user tells you a window has changed, pass theirs.

### What a unit is worth

The US and UK policy pages say Amazon pays the sourcing cost of a unit lost before it was
sold, not its sale price. The estimate uses, in this order: what Amazon last paid per unit
for the same FNSKU (or SKU) in a lost or damaged reimbursement; the item cost stored in
DataDoe. With neither, the units are listed without a value. Amounts stay in the currency
they come in and are never added across currencies. For a customer return the amount shown
is the refund, an upper limit: Amazon takes its fees off.

## What it does not do

- **Open, answer or follow a case.** It drafts the text. Filing stays with the seller.
- **Promise money.** Every list is a candidate list. Amazon asks for proof that you owned
  and shipped the units, and its policy warns against premature and repeated claims.
- **Removal damage, grading disputes, fee corrections, FBA fee overcharges.**
- **Orders replaced instead of refunded, and merchant-fulfilled orders.**
- **Vendor Central.** Seller accounts only.
- **Amazon Warehousing and Distribution.**

Say these when they apply, not as a list in every answer.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- **One Amazon seller account and region per run.** Shipments, the ledger, reimbursements,
  removals and returns belong to the whole Amazon account in a region (North America,
  Europe, Far East), not to one marketplace: read them with one `sellerOrVendorId` of that
  account. So three checks cover every marketplace of the account, whichever one you
  picked: say that in the report header. `store` is the marketplace of the seller you
  picked, and its windows are used for those three checks.
- **Refunds are per marketplace.** Read them for every marketplace of the account that is
  connected to DataDoe (up to 5 ids in one export); each refund gets the window of its own
  marketplace. Two sellers are the same Amazon account when their settlement rows carry the
  same `marketplace_seller_id` and their marketplaces are in the same region (step 8).
- **A marketplace that is not connected is not covered.** The summary ends with the
  reimbursement currencies and fulfillment-center countries seen in the files. A currency
  or country of a marketplace that is not among the sellers you read means the account
  sells there too: say that the customer-return check does not cover that marketplace.
- **Export rules (every export here):** each `exports_create` call needs `limit` (5,000)
  and `outputType` (`CSV`). With aggregations, `columns` is the `groupBy` fields plus the
  aliases, and an alias must differ from every column name. A filter such as `event_type =
  Receipts` is one rule: `{ "combinator": "and", "rules": [ { "field": "event_type",
  "operator": "=", "value": "Receipts", "not": false } ] }`. The `in` operator takes a
  comma-separated value without spaces. If `exports_create` already returns `COMPLETED`,
  skip polling; otherwise poll `exports_get` every ~5 s. Get each file with
  `exports_raw_url_get`, save it under a name that starts with its file group
  (`shipments_1.csv`), and note the export's `rowCount`. Make the calls one after another,
  `exports_raw_url_get` too: a burst is rate limited, and a rate-limited call can simply be
  repeated.
- **An export whose `rowCount` equals its `limit` is cut off.** Read it again in parts that
  do not overlap: split the dates, or the id list. Do not page with `skip`. The two range
  exports are the exception: they return one row by design, and you copy their dates into
  the run file.
- **An export with no rows gives an empty file** (0 bytes, no header). List it with
  `rows` 0: that is a completed read.
- **Tables.** Call `exports_sources_get` with the seller id and the table's display name as
  `query` (`pageSize` 2) and take `id`, `enabled` and `requiresDatePeriod`. FBA Inbound
  Shipments, FBA Ledger Details, FBA Reimbursements and FBA Removal Shipments are not in
  the default dataset. A check whose table is off is not run: say which table to turn on
  in DataDoe (Settings > Data), and that its history starts loading then.
- **Calculator:** `scripts/fba_reimbursement_finder.py` in this skill's folder (Python 3,
  no packages). `plan run.json` prints the dates of every export and the id lists;
  `evaluate run.json --out result.json` prints a summary and writes every detail to the
  file; `--selftest` runs its own checks. Use it whenever you can run code. If you cannot,
  run one check at a time on a small account, follow "The framework" by hand, and say that
  the numbers were worked out without the calculator.
- **Run file** (JSON, next to the export files). Each file is listed with the `rowCount`
  of its export:

  ```json
  {
    "today": "2026-12-03",
    "store": "US",
    "ledger": { "first_day": "2026-03-01", "last_day": "2026-12-02" },
    "returns_history": { "first_day": "2025-11-10" },
    "files": {
      "receipts": [{ "file": "receipts.csv", "rows": 212 }],
      "planned_shipments": [{ "file": "planned_shipments.csv", "rows": 171 }],
      "shipments": [{ "file": "shipments_1.csv", "rows": 100 }, { "file": "shipments_2.csv", "rows": 80 }],
      "shipment_lines": [{ "file": "lines_1.csv", "rows": 4310 }, { "file": "lines_2.csv", "rows": 955 }],
      "reimbursements_losses": [{ "file": "reimbursements_losses.csv", "rows": 1204 }],
      "reimbursements_customer_returns": [{ "file": "reimbursements_cr.csv", "rows": 388 }],
      "warehouse_events": [{ "file": "warehouse_events.csv", "rows": 14 }],
      "found": [{ "file": "found.csv", "rows": 96 }],
      "refunds": [{ "file": "refunds.csv", "rows": 640 }],
      "returns": [{ "file": "returns.csv", "rows": 2051 }],
      "removal_shipments": [{ "file": "removal_shipments.csv", "rows": 0 }],
      "costs": [{ "file": "costs.csv", "rows": 77 }]
    }
  }
  ```

  `today` must be the current date: every deadline is counted from it, and the calculator
  refuses another day (`--replay` looks at an old run). `store` is a two-letter marketplace
  code (`US`, `CA`, `UK`, `DE`, ...). Optional: `"policy": { "FR": { "inbound_months": 6,
  "warehouse_days": 60, "returns_open_days": 45, "returns_close_days": 105,
  "removal_open_days": 15, "removal_close_days": 74 } }` for a store you read yourself, and
  `"warehouse_wait_days"`.
- **Nothing is assumed from a missing file.** List a file group only when its export ran,
  with the row count the export returned. A check with a group missing is reported as not
  run. A file that is cut off, holds another number of rows than its export, misses a
  column or holds a date that cannot be read blocks its check.

### The exports

Dates come from `plan`. Aliases must be exactly these: the calculator reads them.

| File group | Source | Request |
| --- | --- | --- |
| ledger range (for `ledger`) | FBA Ledger Details | no `groupBy`; `min` of `date` as `first_day`, `max` of `date` as `last_day`; `JSON`, `limit` 1 |
| `receipts` | FBA Ledger Details | `event_type = Receipts`; `groupBy ["reference_id"]`; `min` of `date` as `first_receipt`, `max` of `date` as `last_receipt`, `sum` of `quantity` as `units` (a sum can be negative: receipts are corrected) |
| `planned_shipments` | FBA Inbound Shipments (no dates) | `plan_created_at >=` the date `plan` gives; `groupBy ["shipment_confirmation_id"]`; `min` of `plan_created_at` as `plan_created` |
| `shipments` | FBA Inbound Shipments (no dates) | `shipment_confirmation_id in` one id list, and no other filter; `groupBy ["shipment_confirmation_id", "fba_inbound_shipment_status"]`; `sum` of `quantity_shipped` as `units_shipped`, `sum` of `quantity_received` as `units_received`, `countDistinct` of `seller_sku` as `skus`, `min` of `plan_created_at` as `plan_created`, `min` of `legacy_last_seen_at` as `last_seen` |
| `shipment_lines` | FBA Inbound Shipments (no dates) | `shipment_confirmation_id in` one id list; columns `shipment_confirmation_id`, `seller_sku`, `fnsku`, `child_asin`, `quantity_shipped`, `quantity_received`, `fba_inbound_shipment_status` |
| `reimbursements_losses` | FBA Reimbursements, 12 months | `reason in` `Lost_Inbound,Lost_Warehouse,Damaged_Warehouse,Reimbursement_Reversal,Payment_Retraction`; columns `date`, `reimbursement_id`, `case_id`, `amazon_order_id`, `reason`, `sku`, `fnsku`, `quantity_reimbursed_cash`, `quantity_reimbursed_inventory`, `quantity_reimbursed_total`, `amount_per_unit`, `amount_total`, `currency_unit`, `original_reimbursement_id` |
| `reimbursements_customer_returns` | FBA Reimbursements | `reason in` `CustomerReturn,Reimbursement_Reversal,Payment_Retraction`; the same columns |
| `warehouse_events` | FBA Ledger Details | `event_type = Adjustments`, `reason in` `M,5,E,6,7,H,K,U`, `unreconciled_quantity > 0`; columns `date`, `fnsku`, `msku`, `child_asin`, `reference_id`, `quantity`, `fulfillment_center`, `disposition`, `reason`, `country`, `unreconciled_quantity` |
| `found` | FBA Ledger Details | `event_type = Adjustments`, `reason = F`; `groupBy ["date", "fnsku"]`, `dateInterval: "DAY"`; `sum` of `quantity` as `units` |
| `refunds` | Settlements & P&L Components | `settlement_type = REFUND`, `order_fulfillment_channel = Amazon`; `groupBy ["amazon_order_id", "sku", "currency", "marketplace_country_code"]`; `sum` of `refunded_amount` as `refunded`, `min` of `date` as `refund_date`, `max` of `date` as `last_refund_date` |
| `returns` | Returns (FBA & FBM) | `amazon_fulfillment_channel = FBA`; `groupBy ["amazon_order_id", "sku"]`; `sum` of `quantity` as `units`, `min` of `date` as `first_return` |
| returns range (for `returns_history`) | Returns (FBA & FBM) | `amazon_fulfillment_channel = FBA`; no `groupBy`; `min` of `date` as `first_day` (the first day inside the range `plan` gives, which is enough); `JSON`, `limit` 1 |
| `removal_shipments` | FBA Removal Shipments | `removal_order_type = Return`; columns `fba_removal_order_id`, `sku`, `fnsku`, `disposition`, `shipment_date`, `removal_shipment_no`, `shipped_quantity`, `carrier`, `fba_removal_shipment_tracking_number`, `removal_order_type` |
| `costs` | Cost of Goods Sold (COGS) (no dates) | `sku in` one list; columns `sku`, `from`, `cost_item_value`, `cost_currency` |

`planned_shipments` only finds the shipments of the period, including the ones Amazon
never received. Its filter leaves out the rows of a shipment that carry no plan date (a SKU
that was received without being on the plan), so the totals in `shipments` are always read
by shipment id, without that filter. `legacy_last_seen_at` is the time of the read that
carries the shipped and received units. When you split an export by dates, the parts must
not overlap.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the seller account. Its marketplace is `store`. Note
   the other seller accounts of the organization: step 8 finds out which of them are the
   same Amazon account. A Vendor account: stop and say the skill is for seller accounts.
2. **Which checks.** All four unless the user asked for some. Look up each table needed
   (Configuration, "Tables"); a table that is off drops its check (say how to turn it on).
3. **Dates.** Write the run file with `today` and `store`, run `plan`. Use the dates it
   prints for every export below.
4. **Ledger range** (shipment and fulfillment-center checks): run the ledger range export
   and put `first_day` and `last_day` in the run file. If `last_day` is more than 4 days
   back, say the ledger is behind.
5. **Shipments to Amazon.**
   1. `receipts`, with the dates from `plan`.
   2. `planned_shipments`, with the date `plan` gives as `shipments_by_plan_date`.
   3. Run `plan` again. For each value in `shipment_id_chunks` run `shipments` with
      `shipment_confirmation_id in` that value as its only filter. Do this once: `plan`
      keeps listing the ids that returned nothing. Those are ledger references that are
      not shipments, or shipments the shipment table does not hold; the calculator counts
      the second kind and says so.
   4. Run `plan` again. For each entry in `shipment_line_chunks` run `shipment_lines` with
      its `filter_value`. When the calculator later says that the lines of a shipment do
      not add up, read that shipment's `shipments` row and its lines again and add both
      files at the end of their groups: a later file replaces an earlier one.
6. **Reimbursements.** `reimbursements_losses` for the shipment and fulfillment-center
   checks (and the unit values), `reimbursements_customer_returns` for the customer-return
   check, each with its dates from `plan`.
7. **Fulfillment center.** `warehouse_events` and `found`.
8. **Customer returns.**
   1. When the organization has other seller accounts (not Vendor, not Ads-only), find the
      ones that are the same Amazon account: one export on Settlements & P&L Components
      with the seller of step 1 and the others together (up to 5 ids per export), the
      `refunds` dates and the `refunds` filters, `groupBy ["seller_or_vendor_id",
      "marketplace_seller_id"]`, `count` of `amazon_order_id` as `lines`. The sellers that
      share the `marketplace_seller_id` of the seller of step 1, in the same region, are
      its marketplaces. A seller with no row has no refund to check in these dates.
   2. `refunds` with exactly those seller ids.
   3. `returns` with the seller of step 1 alone: returns come for the whole account.
   4. The returns range export, and put its `first_day` in `returns_history`.
9. **Removals.** `removal_shipments`.
10. **Calculate.** `evaluate run.json --out result.json`. Read every `blocked` check: do
    what its message says (read a file again in parts, add the missing lines) and run
    again. Do not report a blocked check as empty.
11. **Unit costs, when values are missing.** If the result lists `skus_without_value`,
    run `costs` once per value in `cost_export_filter_values` for the seller of step 1 (a
    SKU that holds a comma needs its own `sku =` export), add the files as `costs`, and run
    `evaluate` again. Once only: a SKU still without a value has no cost in DataDoe, and
    the calculator then says so instead of asking again.
12. **Report** (output format below). Then offer, for the shipments the user picks, the
    case text. For a shipment the user will file, read its transport details with one more
    export on FBA Inbound Shipments (`shipment_confirmation_id =` the id, `limit` 1,
    columns `carrier_name`, `shipping_mode`, `spd_tracking_items`, `bill_of_lading_number`,
    `freight_bill_numbers`): Amazon asks for the tracking ids or the bill of lading. They
    can be empty.

## Output format

Plain text in chat. Amounts with their currency, never summed across currencies. Lead with
what closes first.

```
FBA REIMBURSEMENT FINDER - <account>, <store> - <date>
Covers: the whole <region> Amazon account for shipments, fulfillment centers and removals;
customer returns on <marketplaces read>
Data: ledger to <last_day> | claim windows: <the "Claim windows" line of the summary>

CLOSING SOON
- <what> | <units> | <value> | file by <date> (<n> days)

1. SHIPMENTS TO AMAZON - <n> to claim, <units> units, about <value> (<units> units have no value)
Shipment      Received            Missing  Est. value   File by
<id>          <first> to <last>   <net>    <value>      <date> (<counted from>)
...
Nothing received, was it sent?: <n> shipments, <units> units.
Still receiving, look again after <date>: <n> shipments, <units> units.
Claimed before: <n> shipments. Covered by payments: <n>. Mix-ups to reconcile: <n>.
Not judged: <n> not dated, <n> read before their last receipt, <n> closed without
quantities, <n> not closed as of their last read (<n> of them quiet for 60 days: status
probably out of date), <n> missing from the shipment table.

2. FULFILLMENT CENTER - to check now: <units> | inside the 30-day wait: <units> | weak: <units>
<date> <lost/damaged> <SKU> x<units> at <FC> | <value> | file by <date>

3. CUSTOMER RETURNS - <n> orders to check, refunded <value>
<order id> <SKU> | refunded <amount> on <date> | file by <date>
Amazon recorded a reimbursement of 0.00 for <n> more orders (<value> refunded).

4. REMOVALS - <n> parcels to confirm
<order id> <tracking> (<carrier>) shipped <date> | <units> units | file by <date>

NOT RUN / BLOCKED: <check: reason>

WHAT TO DO
1. ...
```

Rules for the report:

- Call the numbers what they are: "to claim", "to check", "to confirm". Never "Amazon owes
  you X".
- For a shipment say which date its deadline is counted from. Counted from the first
  receive date it is the latest possible day: the real deadline is earlier, so do not plan
  to file on it. When the result also carries `file_by_if_delivered_on_the_plan_date`,
  show it as the earliest the deadline can be.
- Before filing a shipment claim: the Contents tab of the shipment in Seller Central must
  show it as eligible for investigation; have the supplier invoice (proof of ownership)
  and the tracking ids or the stamped proof of delivery ready; one claim per shipment, so
  include every short SKU in it.
- A shipment with `possibly_paid_units` or cases: name the reimbursements (id, date,
  units) so the seller can see whether they were for this shipment.
- For fulfillment-center rows and customer-return orders: check the Eligible for claim tab
  of the Inventory Defect and Reimbursement portal first. A row that is not there has no
  claim open in Seller Central.
- Show the top rows per list (10 to 15) and the totals; offer the rest as a file. The
  summary prints the first rows only (three for the lists that are not counted). The rest
  is in the result file, under `inbound` (`to_claim`, `nothing_received`,
  `still_receiving`, `claimed_before`, `covered_by_payments`, `mix_ups`, `not_judged`),
  `warehouse` (`check_now`, `wait`, `weak`), `customer_returns` (`to_check`,
  `reimbursed_with_nothing_paid`) and `removals` (`to_confirm`).
- "Look again after" for the shipments still receiving is the latest
  `receiving_quiet_from` among them.
- CLOSING SOON holds every row the calculator marks `urgent`: a shipment with 45 days or
  less counted from the first receive date, or 30 from the plan date; anything else with
  15 days or less.
- A shipment where nothing was received at all: ask whether it left the seller's
  warehouse. If not, it is no claim.
- A shipment with units that arrived after its last read: its SKU lines add up to more
  than its missing units. Say so and do not use those lines as the case text.
- Say how much of the account the shipment check could judge, from the notes and
  `not_judged` of the result. A check that judged little is not a clean bill.

Case text for a shipment, on request:

```
Shipment <id>: <units shipped> units shipped, <units received> received.
Missing units by SKU:
<SKU> / <FNSKU>: shipped <n>, received <n>, missing <n>
...
The shipment was delivered on <date the seller confirms>. Tracking / bill of lading: <...>.
Attached: supplier invoice for these SKUs, proof of delivery.
Please investigate the missing units and reimburse or return them.
```

### What the counts mean

The result carries `counts` per check. The ones that need words:

| Count | Meaning |
| --- | --- |
| `closed`, `status_<status>` | shipments in the files, by their status as of the last read |
| `closed_in_window` | closed shipments the check could date and judge |
| `closed_in_window_not_short` | of those, shipments where everything arrived |
| `short_but_covered_by_payments` | short, and reimbursements or late units cover the shortage: listed as covered |
| `not_closed` | not closed as of the last read (deleted and cancelled left out): not judged |
| `short_but_not_closed`, `not_closed_without_quantities` | of those: short so far, or no shipped and received units yet |
| `not_closed_but_quiet_for_60_days` | of those: last receipt in the ledger more than 60 days ago, so the status is probably out of date |
| `closed_without_quantities` | closed, but the shipment table has no shipped or received units for it yet: not judged |
| `closed_with_blank_lines` | closed and short, but a SKU row has no shipped or received quantity: not judged |
| `closed_not_dated`, `closed_stale` | closed, but no date here places it, or it received units after its last read: not judged |
| `closed_without_any_date` | closed, no plan date and no receipt in the ledger: not judged, not listed |
| `closed_past_the_window` | the claim window has closed |
| `ledger_shipments_not_in_the_shipment_table` | the ledger shows receipts for a shipment the shipment table does not hold: not judged |
| `too_early_to_claim`, `past_the_window` | outside the claim window on that side |
| `returned_under_another_sku`, `reimbursed_with_nothing_paid` | see "Customer returns" |
| `not_a_loss` | a ledger row with a loss code and a quantity that is not negative |

## Scheduled runs

A weekly run is the natural rhythm: the fulfillment-center window is 60 days and the skill
holds a row for 30. A scheduled run reports and never files. Lead with what is new since
the last report if the client keeps it, and with every row marked urgent.

## Worked example (illustrative)

US store, run on 3 December 2026. Shipment `FBA18AB12CD`, plan created 2 September, first
receipt in the ledger 14 September, last 19 September, closed.

| SKU | Shipped | Received | |
| --- | --- | --- | --- |
| CABLE-10 | 200 | 170 | short 30 |
| CABLE-20 | 120 | 124 | extra 4 |
| TAPE-R | 80 | 80 | |

The ledger shows 374 units received on this shipment, the same as the table, so the
ledger date is used. A `Lost_Inbound` reimbursement of 4 units of CABLE-10 was approved on
20 October under a case: it fits this shipment, so 4 units are paid. That is less than a
fifth of the shortage, so the shipment is still a claim.

- Open: 30 - 4 = 26 units of CABLE-10.
- Extra units of other SKUs: 4. Net missing: 26 - 4 = 22.
- Amazon last paid 3.10 USD per unit of CABLE-10: 22 x 3.10 = 68.20 USD.
- File by 14 June 2027 at the latest (9 months after 14 September 2026, the first receive
  date). Had it been delivered on the plan date, the deadline would be 2 June 2027.

Reported as: `FBA18AB12CD | 14 Sep to 19 Sep | missing 22 | 68.20 USD | file by 14 Jun
2027 at the latest, 2 Jun at the earliest`, with the note that 4 extra units of CABLE-20
arrived and may be the same goods, and that 4 units were already paid on 20 October.

## Quality self-check

- Is every check either reported with numbers, or named as not run or blocked with the
  reason?
- Does every file in the run file carry the `rowCount` of its export, and is none at the
  limit?
- Shipments: closed only, mix-ups netted, paid units taken off and named, deadline stated
  with what it is counted from?
- Are the lists that are not counted (nothing received, still receiving, covered, not
  judged) in the answer, not only the headline?
- Are fulfillment-center rows younger than 30 days kept out of "to check now"?
- Are customer-return orders called "to check", with the returnless-refund caveat?
- Is every amount shown with its currency, and none added across currencies?
- Does the answer say that the seller files, and what Amazon will ask for?

## Common mistakes

- Subtracting the reimbursements of a period from the losses of the same period. A
  reimbursement is dated by its approval, not by the loss. Match unit by unit.
- Reading "shipped minus received" per SKU as the claim. Extra units of another SKU in the
  same shipment usually are the missing ones.
- Dating a shipment by its first receipt in the ledger when the ledger holds only a late
  receipt of an old shipment. The calculator checks that the receipts add up.
- Listing deleted, cancelled or still-receiving shipments.
- Counting a shipment that received nothing at all as money owed before the seller
  confirmed it was sent.
- Calling units that arrived after the last read a SKU mix-up.
- Counting a `Reimbursement_Reversal` as money received, or a reimbursement of 0.00 as a
  payment.
- Treating a refund without a return as money owed. Amazon also gives refunds without a
  return.
- Valuing lost units at the sale price.
- Reporting a check as empty when its export failed or was cut off.
- Reading the reimbursements for one check only and running the others on it.

## Notes

- Tables: `amazon_fba_inbound_shipments`, `amazon_fba_ledger_details`,
  `amazon_fba_reimbursements`, `amazon_fba_removal_shipments`, `amazon_returns`,
  `amazon_settlements_with_cogs`, `amazon_cogs`.
- The ledger keeps a limited history (`retentionDays` in `exports_sources_get`; the
  organization can change it in Settings > Data). When it is shorter than the shipment
  window, older shipments are dated by their plan or not at all, and the report says so.
- The shipment table is Amazon's state as of each shipment's last read, and that read can
  be weeks old for a shipment that is not closed. Shipped and received units are filled in
  as shipments are read again, so an account can have closed shipments without them. The
  result says how many shipments could not be judged for these reasons: repeat it, it is
  part of the answer.
- Policy pages, per store: `https://sellercentral.amazon.<tld>/help/hub/reference/external/`
  followed by `GEYPWTSQRTXXXMVB` (shipment to Amazon), `GGEV4254LJJ9BAEG` (fulfillment
  center), `G9N934L7Y4SFWPJ4` or `G84Z6B8BTKVNV53S` (customer returns), `G9ZB3H4DP4H72U6R`
  (removals), `G200213130` (reimbursement value).
- For the movements behind a loss, use the FBA Inventory Ledger per SKU skill.
