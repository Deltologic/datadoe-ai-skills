---
name: vendor-po-desk
description: >-
  A purchase order desk for an Amazon vendor. It lists the purchase orders waiting for
  confirmation, checks every line against your own stock file (cases converted to single
  units, the same stock never used twice), proposes accept, part-accept or reject per
  line, and prepares the acknowledgement as a DataDoe Action - always a dry run first, and
  sent to Amazon only on your explicit approval. It also shows what Amazon received short
  on the purchase orders of the last 60 days: final on closed orders, overdue on open
  ones. Live from DataDoe. Use for "purchase orders", "PO", "confirm purchase orders",
  "acknowledge PO", "which POs do I confirm", "accept or reject", "PO fill rate",
  "received short", or "overdue purchase orders".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Vendor PO Desk
  access: write
  category: Inventory
  interface: mcp
  output: action
---

# Vendor PO Desk

Amazon sends a vendor purchase orders, and the vendor has to answer each line: accept,
accept part, or reject. This skill does the desk work. It lists what is waiting, sets
every line against the stock you give it, proposes an answer per line, and prepares the
acknowledgement. It also looks back: which confirmed units Amazon never received.

It writes only on your word. The acknowledgement is always shown as a dry run first. A
live acknowledgement replaces the answer Amazon already has for those lines, so nothing
is sent without an explicit approval of the exact payload.

## When to use this

- Every morning purchase orders arrive, to decide what to confirm.
- Stock is short and you need to split it over several purchase orders.
- You want to know which confirmed units Amazon has not received.
- Trigger phrases: "purchase orders", "confirm purchase orders", "acknowledge PO",
  "accept or reject", "received short", "overdue purchase orders".

## The framework. List, check, propose, acknowledge, look back

### 1. Which purchase orders

- **Waiting for confirmation** are the purchase orders with `purchase_order_state` `New`
  in `amazon_vendor_purchase_orders`. One row per purchase order: number, order date,
  window, fulfillment center (`ship_to_party_id`), lines, units.
- **None waiting is a result.** Many vendors confirm every morning, so the list is often
  empty. Say so in one line, with the date of the newest purchase order in the table:
  an old date can mean a quiet week or a sync that stopped. Give the look back if it was
  asked for, and ask whether to rehearse on the purchase orders that are still open.
  Say which confirmed purchase orders were left out of the rehearsal and why, by reason,
  naming up to 10.
- **None still open either:** say so. There is then no proposal and no dry run; the
  stock file is not used, and the look back is all there is to show.
- **Still open** takes both tables: `purchase_order_state` is not `Closed`, the
  purchase order is not `CLOSED` in `amazon_vendor_purchase_orders_status`, and its window
  has not ended. A purchase order can be `Acknowledged` in the first table and `CLOSED` in
  the second: Amazon has closed it, and it is not part of a rehearsal.
- **A rehearsal is called a rehearsal.** Its purchase orders are already confirmed. It
  goes as far as the dry run, and nothing of it is sent.
- **The window.** A purchase order carries a `ship_window` or a `delivery_window`
  (`start--end`). Use the one that is filled, and say which. Its end is the deadline;
  show the date as the table gives it (UTC). A window that ends at 00:00 has its last
  full day the day before: say so once.
- **Units.** Most lines are ordered in cases. Single units = `ordered_quantity` times
  `ordered_quantity_unit_size` when `ordered_quantity_unit_of_measure` is `Cases`. Adding
  raw quantities mixes cases with single units.

### 2. Against your stock

- **Stock comes only from the user's file:** ASIN and units available, in single units.
  DataDoe does not see the vendor's warehouse. Without a file, do not propose: list the
  purchase orders, say what the file must hold, and go on to "Look back" if asked.
- **Never use the same stock twice.** One ASIN often sits on several open purchase
  orders. Take the purchase orders in order of the end of their window, then the earlier
  `purchase_order_date` (date and time), then the number; inside a purchase order take
  the lines by `item_sequence_number`. Take each line's units off the stock before the
  next line is read.
- **What a line cannot take stays in stock.** Units that do not fill a whole case are
  left for the next purchase order.
- **An ASIN that is not in the file has no stock.** Those lines are rejected in the
  proposal and marked. Give their number, ASINs and units, and ask whether the file is
  complete before a payload rejects any of them.
- **Is the stock already promised?** A warehouse count still holds the units that were
  confirmed on earlier purchase orders and have not shipped. Ask whether the file is
  net of those. From the status table show, per ASIN of the proposal, the units accepted
  and not yet received on open purchase orders outside this proposal: stock at or below
  that figure may already be spoken for.

### 3. The proposal, per line

- **Accept** when the stock covers the line.
- **Accept part and reject the rest** when it covers some of it. A line in cases is split
  in whole cases only.
- **Reject** when there is none.
- **Backorder** only where Amazon allows it on that line (`is_back_order_allowed`).
  Never propose it elsewhere.
- Show the counts per purchase order, and of the lines that are not fully accepted the
  20 with the most rejected units over all purchase orders (a tie goes to the earlier
  purchase order). Then say per purchase order how many more there are. The full list
  goes into a file, or into the chat when the user asks for it. Cut product names at
  about 60 characters.
- **Money: the cost is per ordered unit.** `net_cost_amount` is the price of one unit
  of the order: of one case on a line ordered in cases, of one piece on a line ordered
  in eaches. Money is the quantity in the unit of the order times `net_cost_amount`.
  Never multiply the cost by single units: on a line in cases of 12 that counts the
  price twelve times. `net_cost_unit_of_measure` only tells a price by weight (a
  weight unit such as `KILOGRAMS` or `POUNDS`) from the rest (`EACH`). Leave lines
  priced by weight out of the money and say how many they are. An empty unit is a row
  stored before DataDoe kept the unit: read it like `EACH`, and say how many lines
  that is when there are any.

### 4. The acknowledgement

The Action is `AMAZON_VENDOR_PURCHASE_ORDERS_ACKNOWLEDGE`: up to 5 purchase orders in one
Action. Load its schema with `actions_details_schema_get` before the first call. The
call is `actions_start` with `type`, `sellerOrVendorId`, `dryRun` and `details`, and
`details` holds one list, `acknowledgements`.

- **Only purchase orders in state `New` are sent.** A purchase order that is already
  confirmed gets a dry run in a rehearsal and no live call. A live call for one needs
  the user to name that purchase order and say that the answer Amazon has is to be
  replaced; show first what Amazon has for each line today (accepted, rejected and
  received, from the status table). Never for a purchase order that is `CLOSED` there.
- **One entry per purchase order:** `purchaseOrderNumber`, `sellingParty.partyId` (the
  `selling_party_id` of the purchase order), `acknowledgementDate` (the time the payload
  is built, UTC) and `items`.
- **One item per line:** `itemSequenceNumber` (as text, `"1"`), `amazonProductIdentifier`
  (the ASIN), `vendorProductIdentifier`, `orderedQuantity` exactly as ordered (`amount`,
  `unitOfMeasure`, `unitSize`, the first and the last as numbers), and
  `itemAcknowledgements`. The date ends in `Z`.
- **A part-accepted line is two acknowledgements:** `acknowledgementCode` `Accepted`
  with the accepted quantity and `Rejected` with the rest. Each `acknowledgedQuantity`
  is in the unit of the order, with the same `unitOfMeasure` and `unitSize`.
- **No quantity of 0.** A fully accepted line carries only `Accepted`, a fully rejected
  line only `Rejected`.
- **A rejected quantity needs a `rejectionReason`:** `TemporarilyUnavailable`,
  `InvalidProductIdentifier` or `ObsoleteProduct`. For a line rejected for stock the
  reason is `TemporarilyUnavailable`; ask when it could be another.
- **Every line of the purchase order is in the payload,** the fully accepted ones too.
- Optional fields (scheduled ship and delivery dates, the vendor's address and tax
  number, the discount multiplier, net cost and list price) stay empty unless the user
  gives them. Say which are empty.
- **In a rehearsal, show what Amazon has today** for each line of the picked purchase
  order (accepted, rejected and received, from the status table), next to the payload:
  the payload would replace that answer.

**Dry run, then approval, then the write.**

1. `actions_start` with `dryRun: true`. Expect `status: VALIDATED`, `valid: true`,
   `actionId: null`. A dry run checks the request inside DataDoe: its shape, the limits
   and the permissions. It does not ask Amazon, and nothing is sent.
2. Show the payload in plain words (per purchase order: lines accepted, part-accepted,
   rejected, units) and any warning the dry run returned. A warning that the account is
   Read only, or that the Action type is off, means the live call would be rejected: say
   where to change it and stop. The live call sends the payload of the dry run
   unchanged.
3. **Send only when the user approves that payload in so many words.** Then call
   `actions_start` again with `dryRun: false` and an `idempotencyKey`, and poll
   `actions_get` until it finishes. It returns Amazon's transaction id per purchase
   order.
4. **A transaction id is a receipt, not a confirmation.** Amazon takes the
   acknowledgement in, gives the id, and processes it afterwards. It can still fail
   there. Read every id with the read Action `AMAZON_VENDOR_TRANSACTIONS_GET` (up to 10
   ids in `transactionIds`) and report Amazon's status per purchase order:
   - `Success`: Amazon has the answer.
   - `Failure`: Amazon rejected it. The purchase order is not confirmed: give Amazon's
     errors.
   - `Processing`: not decided yet. Read it again. Amazon treats an acknowledgement
     that is still `Processing`, and has not become `Failure`, 15 minutes after it was
     sent as processed: say how long ago it was sent, and call it confirmed only then.
5. **Part of an Action can fail.** When the Action ends as `COMPLETED_WITH_ISSUES`,
   some purchase orders went to Amazon and others did not. Report the ones that failed
   apart from the rest, with the error. To send them again, send only those: a new
   payload, a new dry run, a new approval and a new `idempotencyKey`. Never send the
   whole request again.
6. **Safe retry:** one new `idempotencyKey` per live call. If the live call times out or
   returns no answer, send exactly the same request with the same key: DataDoe returns
   the original Action and does not acknowledge twice. A changed proposal always gets a
   new key and a new dry run.
7. The first live acknowledgement on an account: one purchase order, not five.

### 5. Look back: what Amazon received

The purchase orders of the last 60 days, today included, from
`amazon_vendor_purchase_orders_status`. The window is not in that table: take it from the
purchase order export, by purchase order number.

- **Totals:** purchase orders, and units ordered, accepted, rejected and received, in
  single units, each quantity converted with its own unit columns; an empty quantity is
  0. Accepted is given as a share of ordered, received as a share of accepted. Use the
  quantities of this table, not the confirmation-rate or fill-rate columns of the sales
  tables.
- **Short per line:** a line is short when `received_quantity` is below
  `accepted_quantity`, and its short units are the difference. Count per line: totals
  hide short lines, because other lines are received over. Give the units received over
  as their own number.
- **Accepted above ordered is not a shortage by itself.** A vendor can confirm more than
  Amazon ordered. A short line on which Amazon received at least the ordered quantity
  goes into its group, and is counted a second time on its own: Amazon has what it
  ordered, so these units are missing only if the higher quantity was shipped and
  invoiced. On some accounts this is most of the "short" units.
- Every short line falls into one of four groups, by its purchase order:
  - **Final:** `purchase_order_status` is `CLOSED` in the status table. The state of the
    purchase order table is not the same thing.
  - **Overdue:** open, and the window ended more than 14 days before today. Amazon may
    still book them in.
  - **Watch list:** open, and the window ended in the last 14 days. Not a shortage yet.
  - **Still inside the window:** open, and the window has not ended. Nothing is late.
- Only the first two are shortages. Give the other two as units, apart.
- **Which purchase orders:** under the final and the overdue group list the purchase
  orders with the most short units, up to 10 each. The short lines go into a file.
- **No receipt at all:** name the open purchase orders on which nothing was received
  and whose window has ended, the overdue ones first. Closed purchase orders on which
  every line was rejected are counted, not named.
- State the newest purchase order date and the latest `last_receive_date` in the data.
- A window that is a ship window is the time to ship, not to arrive: say so next to
  "overdue" when the account has no delivery window.
- These numbers move within a day: Amazon books receipts all the time. State the day and
  the period.

## What it does not do

- **See your warehouse.** Stock is what the file says.
- **Ask Amazon whether it would accept an acknowledgement.** A dry run is DataDoe's
  check.
- **Change a purchase order,** its quantities, prices or windows.
- **Shipments, labels and invoices.** Those are other Actions.
- **Direct fulfilment orders, and seller accounts.**

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- **One vendor account per run,** by the exact name the user gives.
- **The Action** must be on for the organization (Settings > Actions) and the account
  must not be Read only for a live call. A dry run works either way and says so. The
  read Action `AMAZON_VENDOR_TRANSACTIONS_GET` must be on too: without it the outcome of
  a live call cannot be read.
- **Export rules:** each `exports_create` call needs `limit` and `outputType`. Look the
  table up with `exports_sources_get` and take `id`, `enabled` and `requiresDatePeriod`.
  An export whose `rowCount` equals its `limit` is cut off: 60 days of purchase orders
  can pass 5,000 lines, so read them in date parts that do not overlap.
- **Dates:** both tables filter on `date`, the day of the purchase order.

### The exports

| For | Source | Request |
| --- | --- | --- |
| purchase orders | Vendor Purchase Orders (`amazon_vendor_purchase_orders`) | the last 60 days; `purchase_order_number`, `item_sequence_number`, `purchase_order_state`, `purchase_order_date`, `ship_window`, `delivery_window`, `selling_party_id`, `ship_to_party_id`, `asin`, `vendor_product_identifier`, `ordered_quantity`, `ordered_quantity_unit_of_measure`, `ordered_quantity_unit_size`, `is_back_order_allowed`, `net_cost_amount`, `net_cost_currency`, `net_cost_unit_of_measure`, `list_price_amount`, `list_price_currency` |
| status and receiving | Vendor Purchase Order Status (`amazon_vendor_purchase_orders_status`) | the same dates; `purchase_order_number`, `item_sequence_number`, `purchase_order_status`, `asin`, `ordered_quantity`, `ordered_quantity_unit_of_measure`, `ordered_quantity_unit_size`, `accepted_quantity`, `accepted_quantity_unit_of_measure`, `accepted_quantity_unit_size`, `rejected_quantity`, `rejected_quantity_unit_of_measure`, `rejected_quantity_unit_size`, `received_quantity`, `received_quantity_unit_of_measure`, `received_quantity_unit_size`, `receive_status`, `last_receive_date` |
| product names | Vendor Listings (`amazon_vendor_listings`) | `child_asin`, `item_name`; an ASIN can have several rows, take the first name |

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> the vendor account, by its exact name. A seller account:
   stop.
2. Export the purchase orders. List the ones in state `New`; with none, say so and offer
   the rehearsal. For a rehearsal export the status table too, and drop the purchase
   orders that are `CLOSED` there.
3. Ask for the stock file if none is attached. Convert every line to single units.
4. Allocate the stock in order of window end, and build the proposal per line.
5. Show the counts per purchase order and the 20 largest lines not fully accepted; the
   full list as a file.
6. For the purchase orders the user picks (up to 5 per Action): build the payload, load
   the schema, run the dry run, show the result. Stop.
7. Only on an explicit approval of that payload, and only for purchase orders in state
   `New` (a confirmed one only under the rule of section 4): the live call with an
   `idempotencyKey`, then `actions_get` until it finishes.
8. Read every transaction id with `AMAZON_VENDOR_TRANSACTIONS_GET` and report Amazon's
   status per purchase order. Report the purchase orders that failed inside the Action
   apart from the rest.
9. "Look back" when asked, or after the proposal: the status export, the totals, and the
   four groups.

## Output format

```
VENDOR PO DESK - <account> - <date>
Waiting for confirmation: <n> purchase orders, <n> lines, <units> units.
<number> | ordered <date> | window ends <date> (<ship or delivery>) | <fulfillment center> | <lines> lines | <units> units
(with none waiting: REHEARSAL - <n> purchase orders that are already confirmed and still open, in the same rows)
(Left out: <number>, <why>)

PROPOSAL (stock file: <n> ASINs, <units> units)
<number>: accept <n> lines, part <n>, reject <n> | <units> accepted, <units> rejected
  <ASIN> <name> | ordered <units> | stock before this line <units> | accept <units>, reject <units>
  ... and <n> more lines not fully accepted, <units> units rejected
Lines with an ASIN that is not in the stock file: <n> lines, <n> ASINs, <units> units. Is the file complete?
Already confirmed on other open purchase orders and not received: <n> ASINs of this proposal, <units> units. Is your stock net of these?
At net cost: <amount> accepted, <amount> rejected. Lines priced by weight, left out: <n>.

ACKNOWLEDGEMENT - DRY RUN
<number>: <n> lines. Validated by DataDoe, nothing sent to Amazon.
Empty optional fields: <...>. Warnings: <...>
Reply "send" to send exactly this to Amazon. It replaces the answer Amazon has for these lines.
(in a rehearsal, instead of the line above: Rehearsal - these purchase orders are already confirmed, nothing is sent.)

ACKNOWLEDGEMENT - SENT (after a live call only)
<number>: transaction <id> | Amazon: <Success | Failure: <Amazon's errors> | Processing, sent <n> minutes ago>
Not sent, failed inside the Action: <number> - <error>
A transaction id is a receipt. A purchase order is confirmed when Amazon's status is Success, or still Processing 15 minutes after it was sent.

LAST 60 DAYS (<first date> to <last date>)
<n> purchase orders. Ordered <units>, accepted <units> (<share>), rejected <units>, received <units> (<share> of accepted).
Received short, final: <n> closed purchase orders with a short line (of <n> closed), <n> lines, <units> units.
  of which Amazon received the full order (accepted was above ordered): <n> lines, <units> units
  <number> | window ended <date> | <fulfillment center> | <n> lines, <units> units short
Overdue: <n> open purchase orders with a short line (of <n>) whose window ended before <date>, <n> lines, <units> units.
  of which Amazon received the full order (accepted was above ordered): <n> lines, <units> units
  <number> | window ended <date> | <fulfillment center> | <n> lines, <units> units short
Watch list, not counted: <n> open purchase orders, <units> units.
Still inside the window, not counted: <n> open purchase orders, <units> units.
Received over: <n> lines, <units> units.
No receipt at all: <numbers>. Closed with every line rejected: <n>.
Newest purchase order: <date>. Latest receipt in the data: <date>.
```

## Worked example (illustrative)

Three purchase orders wait, and the stock file has 600 units of one ASIN that is ordered
on all three: 20 cases of 12 (window ends Tuesday), 25 cases of 12 (Wednesday) and 15
cases of 12 (Wednesday, ordered later).

- First purchase order: 240 units, accepted in full. 360 left.
- Second: 300 units, accepted in full. 60 left.
- Third: 180 units, 60 left: accept 5 cases, reject 10 with `TemporarilyUnavailable`.

The payload for the third purchase order has two acknowledgements on that line:
`Accepted` 5 cases and `Rejected` 10 cases.

## Quality self-check

- Is every quantity in single units where units are added, and in the unit of the order
  inside the payload?
- Was each unit of stock used once, in order of window end?
- Is backorder proposed only where `is_back_order_allowed` is true?
- Does the payload hold every line of each purchase order, and a reason for every
  rejected quantity?
- Was the dry run shown before any live call, and did the user approve that exact
  payload?
- Did the live call carry a new `idempotencyKey`, and a retry the same one?
- After a live call: was every transaction id read, and is a purchase order called
  confirmed only on Amazon's status, never on the id alone?
- Are the purchase orders that failed inside the Action reported apart, and sent again
  only on a new dry run and a new approval?
- Does the answer say that a dry run does not ask Amazon?
- Is money the quantity in the unit of the order times the cost, never single units
  times the cost?
- Is every purchase order of a rehearsal open in both tables, and is the answer clear
  that nothing of a rehearsal is sent?
- Look back: short counted per line, closed taken from the status table, the watch list
  and the purchase orders still inside their window kept apart?
- Look back: are the short lines on which Amazon received the full order counted on
  their own?

## Common mistakes

- Sending an acknowledgement for a purchase order that is already confirmed. It replaces
  the vendor's answer.
- Adding ordered quantities without converting cases.
- Promising the same stock to two purchase orders.
- Splitting a case.
- Proposing backorder on a line where Amazon does not allow it.
- Leaving the fully accepted lines out of the payload.
- Reading a validated dry run as Amazon's agreement.
- Reading a transaction id as Amazon's confirmation. Amazon can still reject the
  acknowledgement after it gave the id.
- Sending the whole request again when one purchase order of five failed.
- Promising stock that is already confirmed on an earlier purchase order and has not
  shipped.
- Calling open purchase orders inside 14 days of their window a shortage.
- Taking "closed" from the purchase order table for the look back.
- Rehearsing on a purchase order that the status table already shows as closed.
- Multiplying the net cost by single units on a line ordered in cases.
- Calling a purchase order overdue while its window still runs.
- Calling a line short when the vendor confirmed more than was ordered and Amazon
  received the whole order.

## Notes

- Tables: `amazon_vendor_purchase_orders`, `amazon_vendor_purchase_orders_status`,
  `amazon_vendor_listings`.
- The status table has a row for a purchase order only after the purchase order itself
  was synced. A purchase order without status rows is named, not counted as received
  nothing.
- For Amazon's demand forecast against stock and open purchase orders, use the Vendor
  Forecast Cover Check.
