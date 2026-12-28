---
name: vendor-deductions-auditor
description: >-
  Show an Amazon vendor where the money between its invoices and its bank account went.
  From the payments Amazon made (Vendor Central remittances): a bridge from the goods
  invoices to the cash, with every deduction by type - quick-pay discount, contra-COGS
  trade terms, advertising, chargebacks, shortage and price claims, advances and returns;
  the shortage claims Amazon really still holds, by product, and the short lines that are
  coming; the rate each standing trade agreement takes, to hold against the contract and
  against Amazon's own estimate; and what the chargebacks are for and whether late
  receiving explains them. Live from DataDoe, read-only. Use for "vendor deductions",
  "short payment", "short pay", "remittance", "where did my money go", "shortage claim",
  "price claim", "chargebacks", "co-op", "contra-COGS", "trade terms", or "Amazon paid
  less than I invoiced".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Vendor Deductions Auditor
  access: read
  category: Profit & Finance
  interface: mcp
  output: report
---

# Vendor Deductions Auditor

Amazon pays a vendor less than the vendor invoiced, and the payment list in Vendor Central
never adds up why. This skill reads the payments Amazon made, sorts every line into what
it is, and answers four questions: where the money went, which shortage claims Amazon
still holds, what the trade agreements really take, and what the chargebacks are for.

It reads; it does not dispute. The data has no reason codes and no dispute status, so
every list here is a list to check in Vendor Central, with the document numbers to look up.

## When to use this

- The cash received is well below the invoices sent and nobody can say where the rest is.
- Before a trade-terms negotiation, to know the rate each agreement really takes.
- Monthly, to catch shortage claims while they can still be disputed.
- Chargebacks went up and you want to know for what.
- Trigger phrases: "vendor deductions", "short payment", "remittance", "where did my
  money go", "shortage claim", "chargebacks", "co-op", "contra-COGS", "trade terms".

## The framework. One check, then four questions

Run all four, or the one the user asks for. Each stands alone. A question whose data was
not read is reported as not run, never as "nothing found".

### 0. Is the payment data there

- **Vendor accounts only.** For a seller account, stop and say so.
- **Payments** are in `amazon_remittances` (one row per payment) and
  `amazon_remittance_items` (one row per line of a payment). They hold about a year.
- **Invoices** are in `amazon_invoices` and `amazon_invoice_items`. Their history is
  short: it starts about 90 days before the data was first loaded. An older invoice has
  payment lines but no invoice lines.
- **No rows at all is not "no deductions".** When the payment tables return nothing:
  - Read the `prerequisites` of both tables with `exports_source_get` and tell the user
    what they say. They name the condition under which a connection has no payment data
    until it is authorised again, and the Vendor Central role the authorising user needs
    (Finance and Accounting).
  - Do not go by `needsReauthorization` in `sellers_and_vendors_list`: it stays false in
    this case. Give the date the connection was last authorised (`lastAuthorizedAt`).
  - Check the two invoice tables as well, and name every table that is empty.
  - Check that the vendor sells: the monthly table of question 3 has shipped COGS for the
    same months. A vendor that ships and has no payment rows is missing data, not
    deductions.
  - Say how to fix it: on the Sellers & Vendors page, the refresh icon next to the Vendor
    Central connection, then authorise DataDoe in Amazon again (the DataDoe role needs
    the "Reauthenticate Sellers and Vendors" permission).
  - Questions 1 to 3 cannot run, and the chargebacks of question 4 cannot either. Offer
    the two parts that need no payment lines: Amazon's own contra-COGS estimate per month
    (question 3) and the late receiving per month and fulfillment center (question 4).
- **State the period.** Give the first and the last payment date. The first and the last
  month are usually partial: say so wherever months are compared.

### 1. The bridge from invoices to cash

**Three amounts on every line, and only one is cash.**

- `amount_paid` is the money this payment moved for the line. Over a payment it sums to
  `payment_amount`.
- `net_amount_paid` is `amount_paid` plus `terms_discount_taken`, the quick-pay discount:
  the line before the discount. The bridge adds this one up per row and takes the
  discount off in a row of its own.
- `total_amount` is the total of the document. A document can be settled over several
  payments and repeats its total on every line: never add totals up.

**Check before anything else:** for every payment, the `amount_paid` of its lines must
add up to its `payment_amount`, and the number of lines to its `line_item_count`. Give
the result ("60 of 60 payments add up"). If a payment does not add up, name it: the
bridge will not close, and the answer says by how much. A payment whose
`remittance_status` is still in progress is counted, and named with its amount: it can
still change.

**What a line is** is read from `invoice_type`:

| `invoice_type` | What it is | How to read it |
| --- | --- | --- |
| `Inventory` | goods invoices, and everything Amazon does to them | by the suffix of the invoice number, below |
| `Contra Cogs` | trade terms: the description starts with the kind (`SPA`, `Co-op`, `Damage Allowance`, `Price Protection`, ...), then the agreement number, then the document number | question 3 |
| `Amazon Marketing Services` | advertising invoices taken from the payment (`DFP for AR Invoice`), and money paid back (`Payback for AR Invoice`) | net of the paybacks |
| `Chargebacks` | operational fines; the description names the kind and the number of purchase orders and issues | question 4 |
| `Distributor returns` | vendor returns and the money paid back after a dispute | net |
| `Others` | provisions for receivables and their reversals, and anything else | list what the descriptions say |

A type that is not in this table goes into "anything else" with its amount and its
description. Nothing is dropped, and nothing is guessed.

**`Inventory` lines mix several things.** Amazon adds a suffix to the number of the
original invoice, and the last part of the suffix says what the line is:

| Last part of the suffix | What it is |
| --- | --- |
| none | the original invoice |
| `SC` | a shortage claim: Amazon says it received less than was invoiced |
| `SCR` | the reversal of a shortage claim |
| `PC` | a price claim |
| `PAM` | a payment ahead of matching: Amazon pays an advance on an invoice it has not finished matching |
| `PAMR` | the reversal of such an advance: Amazon takes it back |

- Suffixes chain: `SC`, then `SCR`, then `SCRSC`, then `SCRSCR`, and so on. Only the last
  part counts.
- Do not sort these lines by their description. A reversal carries the description of
  an invoice, so it looks like one.
- An invoice number can join several invoices with a hyphen. It is one original invoice.
- A suffix that is not in the table: keep the line under "anything else" and name the
  suffix. Do not guess what it means.

**The bridge.** Every line goes into exactly one row, so the rows add up to the cash:

| Row | What is added up |
| --- | --- |
| Goods invoices settled | `net_amount_paid` of the original invoices (including tax, before the discount) |
| Quick-pay discount | minus `terms_discount_taken` of every line |
| Contra-COGS | `net_amount_paid` of the `Contra Cogs` lines |
| Advertising | `net_amount_paid` of the `Amazon Marketing Services` lines |
| Chargebacks | `net_amount_paid` of the `Chargebacks` lines |
| Shortage claims, net of reversals | `net_amount_paid` of the `SC` and `SCR` lines |
| Price claims | `net_amount_paid` of the `PC` lines |
| Payments ahead of matching, net | `net_amount_paid` of the `PAM` and `PAMR` lines |
| Returns | `net_amount_paid` of the `Distributor returns` lines |
| Anything else | `net_amount_paid` of every other line |
| **Cash paid** | the sum, which must equal the sum of `payment_amount` |

- **Every row but the discount holds `net_amount_paid`,** the amount before the
  discount, and the discount row takes the discount of every line off once. The rows
  then equal the cash whatever a line is: an `Inventory` line with an unknown suffix
  carries a discount too, and with `amount_paid` in its row the discount would come off
  twice. On a line without a discount the two amounts are the same.

- Give each row in money and as a share of the goods invoices settled.
- Claims and reversals are one net figure. Next to it give the claims still standing
  (question 2): the net figure is small when Amazon reverses and raises again, and says
  nothing about what is open.
- Say how many payments paid nothing. A payment of 0.00 is not empty: invoices were due,
  and deductions used them up.
- One bridge per currency (`currency`). Never add currencies.
- The monthly bridge uses the month of the payment (`date`).

### 2. Shortage claims: what Amazon really holds, and what is coming

**Never add claims up.** As Amazon receives more units it reverses a claim in full and
raises a smaller one. Adding every `SC` line counts the same shortage several times.

- Group the `Inventory` lines by the original invoice number. The claim events of an
  invoice are the lines whose suffix is made of `SC` and `SCR` parts only; order them by
  the length of the suffix. The payment date does not give the order: a later claim can
  be paid before an earlier one.
- **An invoice has an open claim only when its last claim event is a claim** (the longest
  of those suffixes ends in `SC`, not in `SCR`).
- A claim taken over two payments is one claim: add up its `amount_paid`, and take the
  later payment as its date.
- For every open claim give: the claim as paid, the claim before the discount (its
  `total_amount`, once), the date of the last claim (the payment `date`), how many times
  a claim was raised on the invoice (the number of `SC` parts in the last suffix:
  earlier claims can be older than the payment data), and the purchase order. The
  purchase order is in the description of the original invoice line
  (`<purchase order>/<fulfillment center>/`), in the description of a reversal line of
  the same invoice, or in the `related_identifiers` of the invoice (`PURCHASE_ORDER_IDS`).
- **Older than 90 days** since the last claim: count them apart. They are the ones that
  will not move on their own.
- **Advances.** On an invoice with an open claim Amazon may have paid ahead of matching.
  The advance still out is the `amount_paid` of the `PAM` lines plus that of the `PAMR`
  lines of that invoice (a `PAMR` line is negative).
  **Cash really held back** = open claims minus the advances still out on those
  invoices. Say that an advance can be taken back.

**Which products.** For the open claims whose invoice is in `amazon_invoices` (join on
`invoice_number`, then `amazon_invoice_items` on `invoice_identifier`):

- A short line has `matched_quantity` below `quantity`. Missing units = the difference.
- Its value = missing units times `unit_cost_amount`, plus tax at the rate of the line
  (`tax_rate_codes` holds text such as `["DE 19"]`, the number is the rate; or the tax
  part of `total_amount_breakdown`).
- Product name from `amazon_vendor_listings` (`item_name`, joined on the ASIN).
- **Check per invoice** that the value of the short lines equals the claim before the
  discount; a few cents are rounding. Say where it does not: the claim then covers
  something the lines do not show.
- Say for which open claims there are no invoice lines (the invoice is older than the
  invoice history).

**What is coming.** Invoices with `invoice_status` `IN_PROGRESS`: which are matched short
so far, by how many units and how much, with the `due_date`. No claim exists yet; these
are the next ones. A line with nothing matched yet may only be waiting for its match:
give those lines apart from the partly matched ones, and call the total the most that
can come.

**What the purchase order says.** For every short line, of the open claims and of the
invoices in progress, read `amazon_vendor_purchase_orders_status` for the same purchase
order (`PURCHASE_ORDER_IDS` in the `related_item_identifiers` of the invoice line) and
ASIN: `accepted_quantity`, `received_quantity`, `receive_status`, `last_receive_date` and
`purchase_order_status`.

- Compare received with accepted, not with ordered.
- `purchase_order_status` is one value for the whole purchase order.
- **Purchase order quantities are in the unit of the order,** often cases. Convert
  `accepted_quantity` and `received_quantity` to single units before reporting units:
  the quantity times its unit size when its unit of measure is `Cases`.
- **`net_cost_amount` is the price of the ordered unit,** of one case on a line in
  cases. Value a purchase order quantity as the quantity in the unit of the order
  times `net_cost_amount`, never as single units times it.
- **Not when the price is by weight.** The status table does not hold the price unit.
  Before a value or a pair rests on `net_cost_amount`, read `net_cost_unit_of_measure`
  of the same line (`purchase_order_number`, `item_sequence_number`) in Vendor
  Purchase Orders. A weight unit such as `KILOGRAMS` or `POUNDS`: the amount is the
  price of that weight, so leave the line out of the values and the pairs and say how
  many lines that is. `EACH`, or empty on a row stored before DataDoe kept the unit:
  go on.
- **The invoice line has no unit column.** Tell its unit from the price before setting
  its quantities against the purchase order line. `unit_cost_amount` equal to
  `net_cost_amount`: the invoice counts in the unit of the order. `unit_cost_amount`
  times the case size equal to `net_cost_amount`: it counts single units. Neither:
  say that the two cannot be reconciled, and compare nothing on that line.

**Booked under the wrong product.** Read every line of those purchase orders, open or
closed, and look for lines where Amazon received more than was accepted. Units missing on
one product and extra units on another product of the same purchase order, at the same
unit cost (`net_cost_amount`), may be one receipt booked under the wrong ASIN.

- Pair them inside a purchase order by `net_cost_amount` and case size: the paired
  quantity is the smaller of the missing and the extra quantity at that cost, in the
  unit of the order.
- Give, per purchase order and in total, the paired units (in single units), their
  value including tax (the paired quantity in the unit of the order times
  `net_cost_amount`), and the share of the short value they cover. A pair of 2 cases
  of 12 is 24 units, not 2.
- Call it a lead, not a finding: the data shows equal costs and opposite quantities,
  not a booking error.

**Three lists to act on:**

1. Short lines with a same-cost overage on their purchase order: raise them now, with
   the packing list.
2. Other short lines on a closed purchase order: dispute with proof of delivery, or
   accept.
3. Other short lines on an open purchase order: Amazon may still receive. Wait, and say
   since when nothing was received.

The payment data has no dispute status. Say that an open claim may already have been
disputed.

### 3. Trade terms: the rate to hold against the contract

- **Period:** full calendar months only, as many as the payments cover. Name them.
- **What was deducted:** the `Contra Cogs` lines of payments in the period, `amount_paid`
  added up. By kind (the start of the description) and by agreement (the first number
  after the kind; the second number is the document). One document can be taken over
  several payments: its total repeats, its amounts paid do not.
- **Top agreements:** amount, share, documents, and the months that have a document
  (`invoice_issue_date`).
- **Standing agreements:** those with a document in at least three quarters of the
  months of the period (rounded up; a month counts by `invoice_issue_date`). For each,
  the rate = its deductions divided by the goods invoices settled in the months it ran,
  from its first document to its last. Goods invoices here are the original `Inventory`
  invoices, `invoice_amount` (before tax), each invoice counted once, in the month of its
  first payment. That rate is what the vendor holds against the contract.
- An agreement that ends where another of the same kind begins, at a similar rate, is
  probably the same terms under last year's number. Say so, and give the two together.
  An ending agreement often has a few small late documents: take its rate over the
  months that hold nearly all of its amount.

**Against Amazon's own estimate.** `amazon_vendor_sales_traffic_and_inventory_by_date_monthly`,
sourcing view, the same months: `sourcing_retail_shipped_cogs`,
`sourcing_retail_net_received_inventory_cost` and `sourcing_retail_contra_cogs_amount`.

- Compare for the whole period, not month by month: deducted against estimated, each as
  a share of shipped COGS and of net received cost. Deductions are booked when a payment
  takes them, the estimate when goods ship, so single months do not line up.
- Say how much the comparison moves when the deductions are shifted one month earlier or
  later, and say when a shifted window takes in a partial month.

**Tax.** Deduction lines show a `tax_amount` of 0, yet a deduction can include VAT.

- Test it on the advertising deductions: each should equal an invoice in
  `amazon_ads_billing` (`invoice_amount_due` plus `invoice_tax_amount_due`). The Ads
  invoice id is in the description of the deduction line. Ads Billing repeats an invoice
  on every row: keep one row per `invoice_id`. A deduction taken over several payments
  is compared by its document total. When they match with the tax added, the deductions
  on this account include VAT, at that rate.
- For the trade terms nothing in the data proves it. Give the rates and the comparison
  both ways, as taken and net of that VAT rate, and say which reading the numbers
  support. Do not state either as a fact.
- Without advertising deductions to test, or when the account has no Ads Billing table
  (no Amazon Ads connection), give the figures as taken and say that they may include
  VAT.

End with two sentences: is Amazon deducting more than its own report says?

### 4. Chargebacks: for what, is it getting worse, and why

- The `Chargebacks` lines of every payment. One chargeback is one `invoice_number`: a
  chargeback taken over two payments is one chargeback, its `amount_paid` added up and
  its issues counted once.
- The kind, and the number of purchase orders and issues, are in the description. It is
  written in the language of the marketplace, often with English in brackets. When the
  numbers cannot be read from the description, give money and count only and say so.
- **Per month of the chargeback** (`invoice_issue_date`): chargebacks, money, issues,
  money per issue.
- **Is it getting worse?** Compare the two latest months that have chargebacks with the
  months before, and say whether Amazon charges more per issue or more issues. A month
  without any chargeback may mean Amazon billed late: say that too.
- **The cause, for late-delivery chargebacks.** `amazon_vendor_purchase_orders` and
  `amazon_vendor_purchase_orders_status`, the purchase orders of the last 180 days. Use
  the window the purchase orders carry, `delivery_window` or `ship_window` (its end is
  the second date), and say which one it is. A line is late when its `last_receive_date`
  falls on a later calendar day (UTC) than the end of the window.
- Per month of the window end and per fulfillment center (`ship_to_party_id`): lines with
  a receive date, late lines, and how many are late by exactly one day. Then the
  purchase orders with the most late lines.
- **Two limits to say out loud.** The receive date is the day Amazon booked the units
  in, not the day the truck arrived. And a chargeback does not carry a purchase order
  number: do not match line by line, say whether the months point the same way.

## What it does not do

- **Dispute, or file anything.** DataDoe has no Action for vendor disputes.
- **Give the reason for a deduction.** There are no reason codes, no dispute status and
  no agreement texts in the data. The lists name the documents to open in Vendor Central.
- **Tie a payment line to a product.** Payment lines have no ASIN. Products come from the
  invoice lines, for the invoices that are still in the invoice history.
- **A vendor profit and loss.** Use the Vendor P&L Dashboard for that.
- **Direct fulfilment orders, and seller accounts.**

Say these when they apply, not as a list in every answer.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- **One vendor account per run.** Take the name the user gives exactly: organizations
  often hold accounts with similar names.
- **Read only.** Exports only. No Action is started and nothing is written.
- **Export rules:** each `exports_create` call needs `limit` and `outputType`. Look the
  table up with `exports_sources_get` (the display name as `query`) and take `id`,
  `enabled` and `requiresDatePeriod`; a table that is off is named, with where to turn it
  on (Settings > Data). An export whose `rowCount` equals its `limit` is cut off: read it
  again in date parts that do not overlap. Get large files with `exports_raw_url_get`.
- **Dates:** the payment tables filter on `date`, the day of the payment. To take every
  payment, ask for the last 400 days.
- **Work it out in code.** Sums over several hundred lines, suffix chains and pairings
  are not done by eye. When no code can be run, do one question on a short period and say
  that the figures were worked out by hand.

### The exports

| For | Source | Request |
| --- | --- | --- |
| payments | Remittances (`amazon_remittances`) | the last 400 days; `date`, `unique_payment_id`, `payment_number`, `payment_date`, `payment_amount`, `payment_currency`, `remittance_status`, `line_item_count` |
| payment lines | Remittance Items (`amazon_remittance_items`) | the same dates; `date`, `unique_payment_id`, `line_number`, `invoice_number`, `invoice_issue_date`, `invoice_type`, `description`, `total_amount`, `currency`, `invoice_amount`, `tax_amount`, `net_amount_paid`, `amount_paid`, `terms_discount_taken` |
| invoices | Invoices (`amazon_invoices`) | the last 400 days; `invoice_identifier`, `invoice_number`, `invoice_status`, `invoice_type`, `issue_date`, `due_date`, `invoice_amount`, `invoice_amount_currency`, `related_identifiers` |
| invoice lines | Invoice Items (`amazon_invoice_items`) | the same dates; `invoice_identifier`, `line_item_id`, `asin`, `ean`, `unit_cost_amount`, `quantity`, `tax_rate_codes`, `total_amount`, `total_amount_breakdown`, `matched_quantity`, `quantity_variance`, `related_item_identifiers` |
| purchase order status | Vendor Purchase Order Status (`amazon_vendor_purchase_orders_status`) | the purchase orders of the short lines, or about six months for question 4; `purchase_order_number`, `item_sequence_number`, `purchase_order_status`, `ship_to_party_id`, `asin`, `net_cost_amount`, `ordered_quantity`, `ordered_quantity_unit_of_measure`, `ordered_quantity_unit_size`, `accepted_quantity`, `accepted_quantity_unit_of_measure`, `accepted_quantity_unit_size`, `received_quantity`, `received_quantity_unit_of_measure`, `received_quantity_unit_size`, `receive_status`, `last_receive_date` |
| purchase orders | Vendor Purchase Orders (`amazon_vendor_purchase_orders`) | question 4, and the purchase orders of the short lines for the price unit; `purchase_order_number`, `item_sequence_number`, `purchase_order_date`, `ship_window`, `delivery_window`, `ship_to_party_id`, `asin`, `net_cost_unit_of_measure` |
| product names | Vendor Listings (`amazon_vendor_listings`) | `child_asin`, `item_name` |
| Amazon's estimate | Sales, Traffic & Inventory by Month (`amazon_vendor_sales_traffic_and_inventory_by_date_monthly`) | the months of question 3; `date`, `sourcing_retail_shipped_cogs`, `sourcing_retail_net_received_inventory_cost`, `sourcing_retail_contra_cogs_amount` |
| advertising invoices | Ads Billing (`amazon_ads_billing`) | the dates of the advertising deductions; `invoice_id`, `date`, `invoice_status`, `invoice_amount_due`, `invoice_tax_amount_due`, `currency_code` |

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> the vendor account, by its exact name. A seller account:
   stop.
2. **Which questions.** All four unless the user asked for some.
3. **Payments and payment lines.** Both exports, the last 400 days up to today. No rows:
   do what "Is the payment data there" says (prerequisites, the invoice tables, does the
   vendor sell, how to authorise again), offer the two parts that still work, and stop
   there unless the user takes the offer.
4. **The check.** Lines against payments. Then sort every line (type, suffix).
5. **Question 1.** The bridge in total and per month, the payments that paid nothing,
   and what is inside each row.
6. **Question 2.** The claim chains and the open claims. Then invoices and invoice
   lines, product names, the invoices in progress, the purchase order status for the
   short lines, the pairing, and the three lists.
7. **Question 3.** Trade terms by kind and agreement, the standing agreements and their
   rates, Amazon's estimate, the tax test.
8. **Question 4.** Chargebacks per month, then the purchase orders and their receiving.
9. **Report** (output format below), with the full lists as files.

## Output format

Plain text in chat, tables for the numbers, the long lists as CSV files. Amounts with
their currency. Lead with two or three sentences that answer the question, above the
block; then the check, then the detail.

```
VENDOR DEDUCTIONS - <account> - payments <first date> to <last date>
<n> payments, <n> lines. Check: <n> of <n> payments add up.

1. WHERE THE MONEY WENT
Goods invoices settled            <amount>   100%
Quick-pay discount                <amount>   <share>
Contra-COGS                       <amount>   <share>
Advertising                       <amount>   <share>
Chargebacks                       <amount>   <share>
Shortage claims, net              <amount>   <share>   (still standing: <amount> on <n> invoices)
Price claims                      <amount>   <share>
Payments ahead of matching, net   <amount>   <share>
Returns                           <amount>   <share>
Anything else                     <amount>   <share>   (<what the descriptions say>)
Cash paid                         <amount>   <share>
<n> payments paid nothing. <the three things to look at first>

2. SHORTAGE CLAIMS
Open: <n> invoices, <amount>. Older than 90 days: <n>, <amount>.
Advances still out on them: <amount>. Cash really held back: <amount>.
Adding every claim line up would give <amount>: <x> times too much.
<the largest open claims: invoice, purchase order, last claim date, times raised, amount, advance>
<products: ASIN, name, invoiced, matched, missing, value>
Coming: <n> invoices in progress matched short, <units> units, <amount>, due <dates>.
Paired with a same-cost overage: <units> units, <amount>, <share> of the short value.
<the three lists, top rows>
The data has no dispute status: an open claim may already be disputed.

3. TRADE TERMS, <months>
Deducted: <amount> on <n> documents and <n> agreements. By kind: <...>
Standing agreements: <kind, agreement, months, rate as taken, rate net of VAT>
Amazon's estimate: <amount>. Deducted is <x>% of it as taken, <x>% net of VAT.
<which reading the numbers support, and the answer in two sentences>

4. CHARGEBACKS
<n> chargebacks, <amount>, <n> issues. Kinds: <...>
<per month: chargebacks, amount, issues, amount per issue>
<worse or not, and whether per issue or in number>
Late lines: <n> of <n> with a receive date, <n> late by one day. <per fulfillment center>
<what to check first>
```

- A question that was not run is named, with the reason.
- With no payment data the answer has no bridge. It says, in this order: that nothing was
  checked (not that nothing was deducted), which tables are empty and for which dates,
  what their prerequisites say, when the connection was last authorised, how to authorise
  again, and what can still be shown.
- Every figure that depends on a reading the data cannot prove (VAT on trade terms, a
  receipt booked under the wrong ASIN, late billing) is called a reading or a lead.
- Do not print internal ids. Document numbers (invoice, claim, agreement, purchase
  order) are what the vendor needs.

## Worked example (illustrative)

A vendor with 60 payments in the period:

- The lines add up in 60 of 60 payments.
- Goods invoices settled 500,000; quick-pay discount -5,000; contra-COGS -90,000;
  advertising -20,000; chargebacks -3,000; shortage claims net -1,000; advances net
  +2,000; cash paid 383,000, which is 76.6% of the goods invoices.
- Shortage claims: the `SC` lines add up to -24,000, but only 12 invoices end in a
  claim, for -5,000. Advances still out on them are 2,000, so 3,000 is really held back.
- One standing co-op agreement took 25,000 on goods invoices of 420,000 before tax: 6.0%
  as taken, 5.0% net of 19% VAT. The contract says 5%.

## Quality self-check

- Do the lines of every payment add up to the payment, and does the answer say so?
- Does the bridge end exactly at the cash paid, in total and in every month?
- Was every amount added up from `amount_paid` or `net_amount_paid`, and no `total_amount`
  added across lines?
- Are claims shown net, with the claims still standing next to them, and is no claim
  counted twice?
- Is "cash really held back" the open claims minus the advances still out?
- Were purchase order quantities converted from cases before units were reported, and
  valued in the unit of the order? Were lines priced by weight left out?
- Do the short lines of each invoice add up to its claim, or does the answer say where
  they do not?
- Is the trade-terms comparison made over the whole period, and given both as taken and
  net of VAT?
- Are chargebacks counted once per chargeback, and compared with receiving by month, not
  line by line?
- Is every unrecognised type, suffix or description named with its amount?
- Does the answer say what the data cannot show: reasons, disputes, products on payment
  lines?

## Common mistakes

- Adding up `total_amount`. A document settled over several payments repeats it.
- Adding up shortage claims. Amazon reverses and raises again: only the last claim of an
  invoice stands.
- Sorting `Inventory` lines by description. A reversal reads like an invoice.
- Reading the net of claims and reversals as what is open.
- Forgetting the advances. An open claim with an advance paid is not cash held back.
- Calling an open claim undisputed. The data does not know.
- Comparing received units with ordered units. Compare with accepted.
- Reading a purchase order quantity in cases as single units, or multiplying
  `net_cost_amount` by single units. A pair of 2 cases of 12 is 24 units at the price
  of 2 cases.
- Putting `amount_paid` into a bridge row. The discount then comes off twice on any
  line that carries one.
- Comparing deductions with Amazon's estimate month by month.
- Stating that trade-term deductions include VAT, or that they do not.
- Matching a chargeback to a purchase order. It carries no purchase order number.
- Reading a month without chargebacks as a clean month.
- Reporting an account with no payment rows as an account with no deductions.

## Notes

- Tables: `amazon_remittances`, `amazon_remittance_items`, `amazon_invoices`,
  `amazon_invoice_items`, `amazon_vendor_purchase_orders`,
  `amazon_vendor_purchase_orders_status`, `amazon_vendor_listings`,
  `amazon_vendor_sales_traffic_and_inventory_by_date_monthly`, `amazon_ads_billing`.
- The line types, suffixes and description formats above were read on a full year of
  payments of a vendor in Germany. Another marketplace or vendor can show a type, a
  suffix or a wording that is not listed. That is why nothing unrecognised is dropped:
  it is shown under "anything else" with its amount.
- The invoice tables also carry settlement fields (`invoice_settlement_breakdowns`).
  The skill works from the payment lines, which add up to the payments.
- For the profit side of a vendor account, use the Vendor P&L Dashboard.
