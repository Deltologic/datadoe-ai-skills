# Walmart (`WALMART_SELLER`)

- **Sales, in the card:** "Walmart: GMV, item price plus shipping paid by the buyer, after
  cancellations and refunds, without tax".
- **Total group:** "own sales, without tax".
- **Currency:** USD. The table has no currency column.
- **Product id:** SKU.

## Daily totals

Table `walmart_item_performance`. `groupBy`: `seller_or_vendor_id`, `date`. `sum` of `gmv_value` as `sales`,
`total_units` as `units`.

## Last complete day

The **last complete day** is the newest `date` of the account. The report is 2 to 4 days behind, and
its newest day is already complete.

Do not test days against a median. A date without a row had no orders, so it counts as zero and is
not a missing day.

If the account is late, write "no Walmart sales reported since {date}" instead of "complete data ends
{date}": either there were no orders or the report is late, and this table cannot tell which.

## Products

Same table. `groupBy`: `seller_or_vendor_id`, `sku`, `product_name`. Same `sum` for `sales` and `units`.

## Traps

- **Negative sales are real:** refunds and cancellations of earlier orders. Keep them in every sum.
- **This week can still change.** The last 15 days are read again every day. On some accounts Walmart
  takes a refund off the day of the order, so a recent week can still go down. **Disclose** always:
  "Walmart sales of this week can still go down with later cancellations and refunds".
- `authorized_sales_value` is sales before cancellations and refunds. Do not mix it with `gmv_value`.
- The table exists only for organizations with Walmart data turned on.
