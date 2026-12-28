---
name: fba-reimbursement-finder
description: >-
  Find the FBA units Amazon may still owe you for, before the claim window closes. Four
  checks on your own data: shipments to Amazon that were checked in short (you sent 100,
  they received 90), units lost or damaged in the fulfillment center and never reconciled,
  FBA refunds where nothing came back and nothing was paid, and removal parcels you should
  have received by now. Shipments, fulfillment-center losses and refunds are set against
  the reimbursements Amazon already paid (removal parcels cannot be, and the report says
  so), valued, and given the last day to file. It drafts the case text; you file the case
  in Seller Central. Live from DataDoe, read-only. Use for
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
  not counted. When the dates cannot place it either (its plan is older than the window,
  by 90 days at most), it stays among the shipments not dated and is marked
  `nothing_received`, with two bounds: the day the window closed if it was delivered on the
  plan date, and the latest day it can still be open. Name these shipments in the answer
  and ask whether they were sent: one of them can hold more units than every list.
- **Still arriving.** A shipment that received units in the last 14 days of the ledger is
  held back until its receiving has been quiet for 14 days, unless its deadline is close.
- **Late units.** The shipment table shows a shipment as of its last read. Units the ledger
  shows beyond that have arrived and come off the shortage. The SKU lines are then older
  than the total and add up to more than the missing units: say so, and take the current
  lines from Seller Central before filing. When the ledger cannot fill the gap, the
  shipment is listed apart and not counted.
- **Mix-ups are netted.** Short on one SKU and extra on another in the same shipment is
  often one product received as the other. The extra units, and units the ledger shows as
  received beyond the shipment's planned SKUs, come off the shortage. A shipment that
  received as many units as it shipped is not read at all, also when it is short on one
  SKU and over on another: that is a mix-up to reconcile in Seller Central, not a claim.
- **No payment is counted as paid.** A reimbursement does not name its shipment, and
  nothing else in DataDoe ties one to a shipment: the shipment it paid may be one this
  check does not judge (not closed, not dated, past its window). So a `Lost_Inbound`
  payment is never assigned. It is shown as possibly paid on every shipment it could be
  for: line by line, a shipment that had arrived by then and is short at least the units
  paid for that FNSKU. A line that no shipment here is short enough for is shown on none.
  Each entry carries the reimbursement id, the case id, the SKUs and units, the units of
  the whole payment, and the number of other shipments it is shown on.
- **Every payment that could belong is listed, in full.** Two payments that could each be
  for the same shortage are both shown, with both case ids, also when one of them already
  covers it. Only the quantity worked out from them is capped at the shortage:
  `possibly_paid_units` never exceeds the short units, while `units_of_the_payments_shown`
  is everything the listed payments hold.
- **Two numbers per shipment.** Missing units if every payment shown is for this shipment
  (`net_missing_units`, the units to claim), and if none is (`net_missing_units_at_most`).
  The value follows the same two cases. A shipment with nothing left in the first case is
  listed apart as possibly paid, to verify: the seller looks the reimbursement up in
  Seller Central to see which shipment it paid.
- **The same payment can be shown on several shipments**, so the units marked as possibly
  paid can add up to more than was paid. The totals say how many of the marked units can really be
  paid at most.
- **One claim per shipment.** Amazon's policy page says a second claim for the same
  shipment is declined. A shipment with a case id among its payments (`cases_to_check`)
  may have been claimed already: the seller opens that case before filing.

### 2. Fulfillment center

Units Amazon lost (ledger adjustment codes `M`, `5`) or damaged (`E`, `6`, `7`, `H`, `K`,
`U`) in a fulfillment center, where the ledger still shows them as not reconciled.

- These are rows **to check**, not claims. Amazon reconciles most losses itself, by
  finding the unit or paying for it, and DataDoe re-reads only the last 7 days of the
  ledger: an older row keeps the state it had then.
- The skill waits 30 days after the loss before listing a row to check (its own rule, not
  Amazon's). The window closes 60 days after the loss.
- **What Amazon already reconciled is taken out first.** Each ledger row says how many
  units of the loss are still open; the rest is reconciled. Those units used up a
  reimbursement or a found unit. So the reimbursements and found units of the FNSKU, dated
  on or after the loss, are first set against the reconciled units, loss by loss, and no
  payment is counted twice: a loss of 2 units with 1 reconciled and one payment of 1 unit
  still has 1 unit to check. This is why losses that are fully reconciled are read too.
- **Then the oldest open loss first.** What is left of the payments and found units is set
  against the open units, oldest loss first, also a loss whose own window has closed: its
  payment is not a newer loss's.
- **Only losses Amazon pays for use a payment:** lost units, and units damaged by the
  fulfillment center (`E`). A loss with another damage code is weak anyway.
- **Strong:** sellable stock that was lost, stock Amazon had damaged and then lost, or
  sellable stock damaged by the fulfillment center (`E`).
- **Weak:** the unit was already unsellable (customer damaged, defective, expired, carrier
  or distributor damaged). Also weak, unit by unit: a unit that a payment or a found unit
  left over this way may cover. The data cannot say which loss that payment was for, so
  the unit is shown with the payment and not counted. Weak rows are shown and not counted.

### 3. Customer returns

An FBA order line (one SKU of an order) that was refunded, where no return reached a
fulfillment center and Amazon paid no `CustomerReturn` reimbursement for it, inside the
claim window after the refund.

- These are order lines **to check**, not claims. Amazon also refunds without asking for
  the item back, and its policy says those refunds are not reimbursed. Only Seller Central
  shows which is which.
- **The refund date is the day Amazon posted the refund** (`transaction_posted_date`). The
  day the refund was released to the payout (`date`) can be days later and is only used
  to select the rows.
- **Every refund has its own window.** A line refunded on two days is listed once per
  posting day, each with its own amount and dates: a refund posted last week is not
  claimable because an older refund of the same line is. Money taken back from the
  customer comes off the refund posted before it.
- **One returned or reimbursed unit settles one refund.** The returns and reimbursements
  of a SKU belong to the refund line of that SKU. A line with a unit for each of its
  refunds (posting days) is settled. With fewer units than refunds the data does not say
  which refund the unit was for: the refunds of that line are listed to verify. A return
  of SKU A never hides the refund of SKU B, and a reimbursement of 0.00 for A is a ruling
  on A only.
- **Every refund line of the order takes part**, also one that is outside the window: its
  return or payment is its own, not another line's. What a SKU with its own refund line
  has beyond that line (a second returned unit, a second payment) stays with it and
  settles no other line, also not one of the same ASIN.
- **Another SKU of the same ASIN.** A return or a reimbursement under a SKU that has no
  refund line on the order, with the ASIN of an open line, is the same product under
  another SKU. It settles the open lines of that ASIN when there is a unit for each of
  them. With fewer units it is not known which line it belongs to: those lines are listed
  to verify.
- **To verify.** Also when the order still holds a return or a reimbursement whose SKU and
  ASIN are those of none of its refund lines: the lines that are still open are listed to
  verify, each with what is left on the order, because it may be for that line. Lines to
  verify are not counted.
- Several units refunded on one day are one refund here, settled by one returned unit: the
  refund rows carry no reliable quantity.
- A reimbursement that Amazon took back counts as not paid. A reversal that takes the cash
  back and puts the unit back into inventory leaves nothing owed.
- A line with a reimbursement of 0.00 is listed apart: Amazon has ruled on it and paid
  nothing. It is not counted; the seller can dispute it.
- **Every marketplace needs its own returns in the files.** With more than one
  marketplace of the account in the run, a marketplace that has no return row in the
  `returns` files (no row carries it, and none of its refunded orders has a return) was
  not read, or has no FBA return in the period: its refunds are not judged, the result
  names it in `marketplaces_without_returns`, and a note says what to read again. Listing
  them would call every refund there a refund without a return.
- **A return without a marketplace proves nothing about its marketplace.** Such a row
  comes with every seller id of the account. A marketplace that no return row carries,
  and whose orders matched only rows like that, is still judged, because a correct read
  can hold nothing else. The result names it in `marketplaces_to_confirm` and a note asks
  to confirm the seller ids the returns were read with: if they were wrong, its list is
  overstated.
- The Returns table must reach back to 35 days before the refund. A refund older than
  that is not judged.

### 4. Removals

Removal parcels sent back to you (type `Return`) that left Amazon long enough ago to be
claimed if they never arrived, and may still be inside the window.

- DataDoe cannot see whether a parcel arrived. This is a list **to confirm**: check each
  tracking number against what you received.
- **The dates are bounds, not the window.** Amazon opens the window 15 days after the last
  confirmed movement of the parcel and closes it a number of days after the removal
  shipment was created. Neither date is in DataDoe. The parcel's shipping day gives the
  bounds: the last movement is on or after it, so a claim is not possible before 15 days
  after it; the shipment was created on or before it, so the window closes at the latest
  75 days (74 in the UK and Germany) after it. The shipment was not created before the
  removal order was requested, so the request day plus the same number of days is the
  earliest day the window can close: file by that day to be safe. A parcel whose earliest
  closing day has passed is marked as possibly closed. When that day falls before the
  first day a claim is possible, the shipment was created long after the request and the
  request day says nothing: only the latest day is given. Every date of this list is
  called an estimate in the answer.
- **Reimbursements are not checked.** The reimbursement report does not tie a payment to a
  removal parcel, so a parcel on the list may already be paid. Say so next to the list:
  the seller checks the Reimbursements report in Seller Central before filing.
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
(Configuration). When the user tells you a window has changed, pass theirs. For removals
the two dates Amazon counts from are not in the data: the check gives bounds ("Removals").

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
- **One Amazon seller account and region per run.** Shipments, the ledger, the
  reimbursements for losses and removals belong to the whole Amazon account in a region
  (North America, Europe, Far East), not to one marketplace: read them with one
  `sellerOrVendorId` of that account. So three checks cover every marketplace of the
  account, whichever one you picked: say that in the report header. `store` is the
  marketplace of the seller you picked, and its windows are used for those three checks.
- **Refunds, returns and customer-return reimbursements are per marketplace.** DataDoe
  ties a return and a `CustomerReturn` reimbursement to the marketplace of its order, and
  such a row comes only with the seller id of that marketplace. Read with one seller id,
  the returns and payments of every other marketplace are missing, and each of its refunds
  looks like a refund without a return. So read `refunds`, `returns`, the returns range and
  `reimbursements_customer_returns` with exactly the seller ids of `same_account`, in one
  export each (up to 5 ids). Rows that DataDoe could not tie to a marketplace carry none:
  they belong to the whole account and come once per export, whichever of its seller ids
  are in it. With more than 5 ids, run one export per group of up to 5 and add
  the rule `marketplace_country_code` `notNull` to `returns` and
  `reimbursements_customer_returns` in every export after the first, so those rows are
  read once. That rule is for groups of seller ids only: the date parts of one group
  (below) are read without it.
- **Which marketplaces are the account.** Each refund gets the window of its own
  marketplace. Two sellers are the same Amazon account when their settlement rows carry the
  same `marketplace_seller_id` and their marketplaces are in the same region (step 8). The
  lookup reads every settlement row of 12 months, so it does not depend on a store having
  refunds. A seller that cannot be tied to the account is not read: its marketplace goes
  into `not_verified` and the report names it as not covered.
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
    "marketplaces": { "same_account": ["US", "CA"], "not_verified": [] },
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
  code (`US`, `CA`, `UK`, `DE`, ...); the data writes the United Kingdom as `GB`, which the
  calculator reads as `UK`. `marketplaces` is needed for the customer-return
  check (step 8): `same_account` holds `store` and the other marketplaces whose refunds
  were read, all of one region; `not_verified` holds the marketplaces of the sellers that
  could not be tied to the account. Optional: `"policy": { "FR": { "inbound_months": 6,
  "warehouse_days": 60, "returns_open_days": 45, "returns_close_days": 105,
  "removal_open_days": 15, "removal_close_days": 74 } }` for a store you read yourself, and
  `"warehouse_wait_days"`.
- **Nothing is assumed from a missing file.** List a file group only when its export ran,
  with the row count the export returned. A check with a group missing is reported as not
  run. A file that is cut off, holds another number of rows than its export, misses a
  column, holds a record that ends before its last column, or holds a date that cannot be
  read blocks its check: download that file again.

### The exports

Dates come from `plan`. Aliases must be exactly these: the calculator reads them.

| File group | Source | Request |
| --- | --- | --- |
| ledger range (for `ledger`) | FBA Ledger Details | no `groupBy`; `min` of `date` as `first_day`, `max` of `date` as `last_day`; `JSON`, `limit` 1 |
| `receipts` | FBA Ledger Details | `event_type = Receipts`; `groupBy ["reference_id"]`; `min` of `date` as `first_receipt`, `max` of `date` as `last_receipt`, `sum` of `quantity` as `units` (a sum can be negative: receipts are corrected) |
| `planned_shipments` | FBA Inbound Shipments (no dates) | `plan_created_at >=` the date `plan` gives; `groupBy ["shipment_confirmation_id"]`; `min` of `plan_created_at` as `plan_created` |
| `shipments` | FBA Inbound Shipments (no dates) | `shipment_confirmation_id in` one id list, and no other filter; `groupBy ["shipment_confirmation_id", "fba_inbound_shipment_status"]`; `sum` of `quantity_shipped` as `units_shipped`, `sum` of `quantity_received` as `units_received`, `countDistinct` of `seller_sku` as `skus`, `min` of `plan_created_at` as `plan_created`, `min` of `legacy_last_seen_at` as `last_seen` |
| `shipment_lines` | FBA Inbound Shipments (no dates) | `shipment_confirmation_id in` one id list; columns `shipment_confirmation_id`, `seller_sku`, `fnsku`, `child_asin`, `quantity_shipped`, `quantity_received`, `fba_inbound_shipment_status` |
| `reimbursements_losses` | FBA Reimbursements, 12 months | `reason in` `Lost_Inbound,Lost_Warehouse,Damaged_Warehouse,Reimbursement_Reversal,Payment_Retraction`; columns `date`, `reimbursement_id`, `case_id`, `amazon_order_id`, `reason`, `sku`, `fnsku`, `child_asin`, `quantity_reimbursed_cash`, `quantity_reimbursed_inventory`, `quantity_reimbursed_total`, `amount_per_unit`, `amount_total`, `currency_unit`, `original_reimbursement_id` |
| `reimbursements_customer_returns` | FBA Reimbursements | the seller ids of `same_account`; `reason in` `CustomerReturn,Reimbursement_Reversal,Payment_Retraction`; the same columns |
| `warehouse_events` | FBA Ledger Details | `event_type = Adjustments`, `reason in` `M,5,E,6,7,H,K,U`, and no filter on the reconciled quantities (reconciled losses are needed to place the payments); columns `date`, `fnsku`, `msku`, `child_asin`, `reference_id`, `quantity`, `fulfillment_center`, `disposition`, `reason`, `country`, `reconciled_quantity`, `unreconciled_quantity` |
| `found` | FBA Ledger Details | `event_type = Adjustments`, `reason = F`; `groupBy ["date", "fnsku"]`, `dateInterval: "DAY"`; `sum` of `quantity` as `units` |
| account lookup (for `marketplaces`) | Settlements & P&L Components | the seller of step 1 and the other sellers together, the `account_lookup` dates, no filter; `groupBy ["seller_or_vendor_id", "marketplace_seller_id", "marketplace_country_code"]`; `count` of `amazon_order_id` as `lines` |
| `refunds` | Settlements & P&L Components | the seller ids of `same_account`; `settlement_type = REFUND`, `order_fulfillment_channel = Amazon`; `groupBy ["amazon_order_id", "sku", "child_asin", "currency", "marketplace_country_code", "transaction_posted_date", "date"]`, `dateInterval: "DAY"`; `sum` of `refunded_amount` as `refunded` |
| `returns` | Returns (FBA & FBM) | the seller ids of `same_account`; `amazon_fulfillment_channel = FBA`; `groupBy ["amazon_order_id", "sku", "child_asin", "marketplace_country_code"]`; `sum` of `quantity` as `units`, `min` of `date` as `first_return` |
| returns range (for `returns_history`) | Returns (FBA & FBM) | the seller ids of `same_account`; `amazon_fulfillment_channel = FBA`; no `groupBy`; `min` of `date` as `first_day` (the first day inside the range `plan` gives, which is enough); `JSON`, `limit` 1 |
| `removal_shipments` | FBA Removal Shipments | `removal_order_type = Return`; columns `fba_removal_order_id`, `sku`, `fnsku`, `disposition`, `request_date`, `shipment_date`, `removal_shipment_no`, `shipped_quantity`, `carrier`, `fba_removal_shipment_tracking_number`, `removal_order_type` |
| `costs` | Cost of Goods Sold (COGS) (no dates) | `sku in` one list; columns `sku`, `from`, `cost_item_value`, `cost_currency` |

`planned_shipments` only finds the shipments of the period, including the ones Amazon
never received. Its filter leaves out the rows of a shipment that carry no plan date (a SKU
that was received without being on the plan), so the totals in `shipments` are always read
by shipment id, without that filter. `legacy_last_seen_at` is the time of the read that
carries the shipped and received units. When you split an export by dates, the parts must
not overlap. `returns` is grouped without a date, so an order line with returns in two
date parts comes back in both, each with its own units: the calculator adds them up, and
counts a row that is the same in two files once.

The dates of an export on Settlements & P&L Components select by `date`, the day a
transaction was released to the payout, which is on or after the day it was posted. So the
`refunds` range runs to today, and the calculator applies the claim window to the posting
date. `refunds` keeps one row per posting day and release day, so that every refund gets
its own window and two parts of the export never hold the same row.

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
6. **Reimbursements for losses.** `reimbursements_losses` for the shipment and
   fulfillment-center checks (and the unit values), with its dates from `plan` and the
   seller of step 1. The reimbursements for customer returns are read in step 8, once the
   marketplaces of the account are known.
7. **Fulfillment center.** `warehouse_events` and `found`.
8. **Customer returns.**
   1. **The marketplaces of the account.** With one seller account in the organization
      (Vendor and Ads-only accounts left out), `same_account` is `store` alone. With more,
      run the account lookup export with the seller of step 1 and the others together (up
      to 5 ids per export, the seller of step 1 in each). It has no refund filter: any
      settlement row of the 12 months names the Amazon seller id of its seller, also for a
      store with no refund in the window. Then, for each other seller:
      - both sellers have a row with a `marketplace_seller_id`, the ids are equal and the
        marketplaces are in one region (North America: US, CA, MX, BR; Europe: UK, DE, FR,
        IT, ES, NL, SE, PL, BE, IE, TR, AE, SA, EG, IN, ZA; Far East: JP, AU, SG): the same
        Amazon account. Its marketplace goes into `same_account`.
      - the ids differ, or the region does: another account. Leave it out.
      - it cannot be compared (no row or an empty id, on its side or on the side of the
        seller of step 1): its marketplace goes into `not_verified`. Do not read its
        refunds, and say in the report that this marketplace is not covered.
   2. Write `marketplaces` into the run file.
   3. `refunds`, `returns` and `reimbursements_customer_returns`, each with exactly the
      seller ids of `same_account` (Configuration, "Refunds, returns and customer-return
      reimbursements are per marketplace"). Never with the seller of step 1 alone when the
      account has more marketplaces in the run.
   4. The returns range export with the same seller ids, and put its `first_day` in
      `returns_history`.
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
   Up to <units> units if the payments shown are for other shipments. <n> with a case to check first.
Shipment      Received            Missing          Est. value   File by
<id>          <first> to <last>   <net> (up to n)  <value>      <date> (<counted from>)
...
Possibly paid already, verify first: <n> shipments, up to <units> units, up to <value> (<reimbursement ids>).
Nothing received, was it sent?: <n> shipments, <units> units.
Still receiving, look again after <date>: <n> shipments, <units> units.
Payments shown: <n>. Marked as possibly paid: <units> units, at most <units> of them really paid.
Not judged: <n> not dated, <n> read before their last receipt, <n> closed without
quantities, <n> with a SKU row without quantities, <n> not closed as of their last read
(<n> of them quiet for 60 days: status probably out of date), <n> missing from the
shipment table.
Not dated and no unit received, was it sent?: <id>, <units> units shipped, plan of <date>,
window closed on <date> if delivered on the plan date, open until <date> at the latest.

2. FULFILLMENT CENTER - to check now: <units> | inside the 30-day wait: <units> | weak: <units>
<date> <lost/damaged> <SKU> x<units> at <FC> | <value> | file by <date>

3. CUSTOMER RETURNS - <n> orders to check, refunded <value>
<order id> <SKU> | refunded <amount> on <date> | file by <date>
To verify, a return or payment on the order may be for the line: <n> lines (<value> refunded).
Amazon recorded a reimbursement of 0.00 for <n> more lines (<value> refunded).
Not covered: <marketplaces that could not be tied to the account>.

4. REMOVALS - <n> parcels to confirm. Dates are estimates. Not checked against reimbursements.
<order id> <tracking> (<carrier>) shipped <date> | <units> units | claim not before <date> | file by <safe date>, <latest date> at the latest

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
- A shipment with `possibly_paid_units`: name the reimbursements (id, case id, date,
  units, and on how many other shipments the same payment is shown) so the seller can look
  them up and see whether they were for this shipment. A payment found to be for another
  shipment puts its units back into this claim: give `net_missing_units_at_most` next to
  the units to claim. With `cases_to_check`, say that Amazon declines a second claim and
  that the case is to be opened first. List every payment of the shipment, also when the
  first one already covers the shortage.
- Give the line about the payments shown: how many units are marked as possibly paid and
  how many of them can really be paid at most.
- The shipment lists lead with what the calculator marks urgent, the closest deadline
  first, then the most missing units. Values in different currencies are never compared
  or added.
- Removals: give `claim_not_before`, `file_by_at_the_earliest` as the day to file by, and
  `file_by_at_the_latest`, and call all three estimates. When `file_by_at_the_earliest` is
  empty only the latest day is known: say so. Mark a parcel with `may_already_be_closed`. Say next to the
  list that reimbursements were not checked for it.
- Customer returns: name the marketplaces read, every marketplace in
  `marketplaces_not_verified` as not covered, and every marketplace in
  `marketplaces_without_returns` as not judged, with the number of refunds its note gives.
  Do not count that marketplace among the ones the check covers. For a marketplace in
  `marketplaces_to_confirm` give its list and say next to it what the note says: its
  returns were not seen directly, so the seller ids of the read have to be confirmed.
- For fulfillment-center rows and customer-return orders: check the Eligible for claim tab
  of the Inventory Defect and Reimbursement portal first. A row that is not there has no
  claim open in Seller Central.
- Show the top rows per list (10 to 15) and the totals; offer the rest as a file. The
  summary prints the first rows of `to_claim`, `check_now`, `to_check` and `to_confirm`,
  three rows of the other shipment lists, and no rows of the remaining lists. Everything
  is in the result file, under `inbound` (`to_claim`, `possibly_paid`,
  `nothing_received`, `still_receiving`, `not_judged`), `warehouse` (`check_now`, `wait`,
  `weak`), `customer_returns` (`to_check`, `to_verify`, `reimbursed_with_nothing_paid`)
  and `removals` (`to_confirm`).
- "Look again after" for the shipments still receiving is the latest
  `receiving_quiet_from` among them.
- CLOSING SOON holds every row the calculator marks `urgent`: a shipment with 45 days or
  less counted from the first receive date, or 30 from the plan date; a removal parcel
  with 30 days or less to the earliest day its window can close, or to the latest day
  when the earliest is not known; anything else with 15 days or less.
- A shipment where nothing was received at all: ask whether it left the seller's
  warehouse. If not, it is no claim.
- A shipment with units that arrived after its last read: its SKU lines add up to more
  than its missing units. Say so and do not use those lines as the case text.
- Say how much of the account the shipment check could judge, from the notes and
  `not_judged` of the result. A check that judged little is not a clean bill.

Case text for a shipment, on request. First show the seller the shipment as the result
has it (`short_lines`, `extra_lines`, `payments_that_may_be_for_this_shipment` with their
SKUs and units) and ask them to confirm:

1. for each payment, whether it was for this shipment (they look the reimbursement id up
   in Seller Central): yes, no, or not known;
2. whether the units received over on other SKUs are the missing goods under another
   label, and which SKU they belong to.

Draft only after the answer. The case asks for the net units, never for the sum of the
short lines:

```
Shipment <id>: <units shipped> units shipped, <units received> received.
Received short, by SKU:
<SKU> / <FNSKU>: shipped <n>, received <n>, short <n>
...
Received over, by SKU:
<SKU> / <FNSKU>: shipped <n>, received <n>, over <n>
...
Already reimbursed for this shipment:
<reimbursement id>, <date>: <n> units of <SKU>
...
Units still missing: <short> - <over> - <already reimbursed> = <net>
Reimbursements we could not tie to a shipment:
<reimbursement id>, <date>: <n> units of <SKU>
...
Please confirm whether these were paid for this shipment. If they were, they come off the
<net> units.
The shipment was delivered on <date the seller confirms>. Tracking / bill of lading: <...>.
Attached: supplier invoice for these SKUs, proof of delivery.
Please investigate and reimburse or return the units still missing.
```

- "Over" is the extra units of other SKUs plus the units received that were not on the
  plan. Leave out a block that is empty, and its term in the sum.
- "Already reimbursed" lists only the payments the seller confirmed for this shipment,
  and only they are taken off in the sum. A payment they found to be for another shipment
  is left out of the case.
- A payment that is not known to be for this shipment is never written as reimbursed. It
  is better to wait: one claim per shipment means the case should be right the first
  time, so ask the seller to open the reimbursement or its case in Seller Central first.
  When they want to file anyway, the payment goes into the block "Reimbursements we could
  not tie to a shipment" and the case asks Amazon to say whether it was for this one.
  Without such payments, leave that block and its sentence out.
- Do not spread the over units across the short SKUs yourself. When the seller says which
  SKU was received as which, write that in the case in their words.
- A shipment with `units_received_after_last_read`: its lines are older than its total.
  Take the current lines from Seller Central before writing the case.
- When the net is 0 after the seller's answer, there is no case to write: say so.

### What the counts mean

The result carries `counts` per check. The ones that need words:

| Count | Meaning |
| --- | --- |
| `closed`, `status_<status>` | shipments in the files, by their status as of the last read |
| `closed_in_window` | closed shipments the check could date and judge |
| `closed_in_window_not_short` | of those, shipments where everything arrived |
| `lost_inbound_payments`, `lost_inbound_payments_shown`, `lost_inbound_payments_not_shown` | `Lost_Inbound` payments in the files; shown on at least one shipment; shown on none (they paid for shipments not judged here) |
| `not_closed` | not closed as of the last read (deleted and cancelled left out): not judged |
| `short_but_not_closed`, `not_closed_without_quantities` | of those: short so far, or no shipped and received units yet |
| `not_closed_but_quiet_for_60_days` | of those: last receipt in the ledger more than 60 days ago, so the status is probably out of date |
| `closed_without_quantities` | closed, but the shipment table has no shipped or received units for it yet: not judged |
| `closed_with_blank_lines` | closed and short, but a SKU row has no shipped or received quantity: not judged |
| `closed_not_dated`, `closed_stale` | closed, but no date here places it, or it received units after its last read: not judged |
| `closed_not_dated_nothing_received` | of the shipments not dated, those with no unit received and no receipt in the ledger: named in the answer, with the question whether they were sent |
| `closed_without_any_date` | closed, no plan date and no receipt in the ledger: not judged, not listed |
| `closed_past_the_window` | the claim window has closed |
| `ledger_shipments_not_in_the_shipment_table` | the ledger shows receipts for a shipment the shipment table does not hold: not judged |
| `too_early_to_claim`, `past_the_window` | outside the claim window on that side |
| `returned`, `reimbursed` | refund lines settled by a return or a payment of the same SKU or ASIN |
| `returned_under_another_sku_of_the_asin` | refund lines whose return is booked under another SKU of the same ASIN |
| `to_verify`, `reimbursed_with_nothing_paid` | see "Customer returns" |
| `refund_rows_without_order_amount_or_date` | refund rows that cannot be read: not judged, and named in a note |
| `no_item_amount_refunded` | refund lines where no item amount stayed refunded (a refund of 0.00, or one taken back in full): nothing to claim |
| `returns_of_the_marketplace_not_read` | refunds inside the window on a marketplace that has no return in the files: not judged, and named in a note |
| `reconciled` | fulfillment-center losses Amazon has fully reconciled: read only to place the payments |
| `reconciled_quantity_differs`, `without_reconciliation_quantities` | loss rows whose reconciled and open units do not add up to the units lost (the units that are not open count as reconciled), or that carry neither (not judged) |
| `request_day_says_nothing` | removal parcels whose request day is too far back to bound the window: only the latest day is given |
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
20 October under a case. Nothing says which shipment it paid, and this shipment is short
enough for it: the 4 units are shown as possibly paid, with the reimbursement id and the
case id, and left out of the units to claim.

- Open if that payment is for this shipment: 30 - 4 = 26 units of CABLE-10.
- Extra units of other SKUs: 4. Net missing: 26 - 4 = 22, and at most 30 - 4 = 26.
- Amazon last paid 3.10 USD per unit of CABLE-10: 22 x 3.10 = 68.20 USD.
- File by 14 June 2027 at the latest (9 months after 14 September 2026, the first receive
  date). Had it been delivered on the plan date, the deadline would be 2 June 2027.

Reported as: `FBA18AB12CD | 14 Sep to 19 Sep | missing 22 | 68.20 USD | file by 14 Jun
2027 at the latest, 2 Jun at the earliest`, with the note that 4 extra units of CABLE-20
arrived and may be the same goods, and that 4 units may already have been paid on 20
October (reimbursement id and case id): the seller opens that case first. If the payment
was for another shipment, the net is 26.

## Quality self-check

- Is every check either reported with numbers, or named as not run or blocked with the
  reason?
- Does every file in the run file carry the `rowCount` of its export, and is none at the
  limit?
- Shipments: closed only, mix-ups netted, every payment named with its id and none
  counted as paid, both numbers given where they differ, deadline stated with what it is
  counted from?
- Are the lists that are not counted (possibly paid, nothing received, still receiving,
  not judged) in the answer, not only the headline, and is every shipment that is not
  dated and received nothing named with its units and both dates?
- Are fulfillment-center rows younger than 30 days kept out of "to check now"?
- Are customer-return orders called "to check", with the returnless-refund caveat, the
  lines to verify shown apart, and the marketplaces read, not covered and not judged named?
- Were `returns` and `reimbursements_customer_returns` read with every seller id of
  `same_account`, like the refunds?
- Removals: are the dates called estimates, and does the list say that reimbursements
  were not checked?
- Case text: did the seller confirm the payments and the over units first, does the text
  ask for the net units, and is every payment that is not confirmed kept apart from the
  reimbursed ones?
- Is every amount shown with its currency, and none added across currencies?
- Does the answer say that the seller files, and what Amazon will ask for?

## Common mistakes

- Subtracting the reimbursements of a period from the losses of the same period. A
  reimbursement is dated by its approval, not by the loss. Match unit by unit.
- Reading "shipped minus received" per SKU as the claim, in the list or in the case text.
  Extra units of another SKU in the same shipment usually are the missing ones.
- Assigning a reimbursement to a shipment: the oldest or the newest one short on its
  FNSKU, or the only one it fits. It does not name its shipment, and the shipment it paid
  may not be among the ones judged: show it on every shipment it could be for.
- Adding up the units marked as possibly paid as if they were paid. One payment is shown
  on several shipments.
- Subtracting a payment from a fulfillment-center loss when Amazon's reconciled quantity
  of that loss already counts it.
- Letting one return or one payment settle every refund line of an order, or a second
  unit of one SKU settle another SKU of the same ASIN.
- Giving every refund of an order line the window of the first one.
- Leaving a payment out because another one already covers the shortage.
- Writing a payment the seller did not confirm as "already reimbursed" in a case.
- Dating a refund by the day it was released to the payout instead of the day it was
  posted.
- Giving the removal dates as Amazon's window. They are bounds worked out from the
  shipping day and the request day.
- Reading the returns or the customer-return reimbursements with one seller id of an
  account that has more marketplaces in the run. They are tied to the marketplace of the
  order: every refund of the other marketplaces then looks like a refund without a return.
- Looking for the marketplaces of the account among refunds only. A store without refunds
  still has siblings with refunds.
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
