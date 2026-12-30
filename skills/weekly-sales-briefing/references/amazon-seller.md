# Amazon Seller (`SELLER`)

- **Sales, in the card:** "Amazon Seller: shipped orders by order date, item price plus shipping paid
  by the buyer, before refunds" and then "tax included", or "without tax" for US and CA.
- **Total group:** "own sales, without tax" for US and CA. "Own sales, tax included" for all other
  marketplaces.
- **Currency:** the `currency` column. Ignore rows with an empty currency: they hold no sales.
- **Product id:** ASIN.

## Daily totals

Table `amazon_profit_by_date` (premium). `groupBy`: `seller_or_vendor_id`, `date`, `currency`. `sum` of
`total_sales` as `sales`, `total_units_sold` as `units`, `unshipped_sales` as `unshipped`,
`ordered_product_sales` as `ordered`.

## Last complete day

Orders count once they ship, so yesterday is usually still filling. Test each of the 50 days:

1. **The day is present** if one of these is true:
   - `sales` and `units` are both at least 60% of their median over the days that have rows.
   - The day is low, but Amazon confirms it: `ordered` is not empty, and `sales + unshipped` is at
     least 90% of `ordered`. This keeps real low days, such as Christmas or any day of a small
     account, from being taken for missing data.
2. **The day has shipped** if `unshipped` is at most 10% of `sales + unshipped`. A day can pass the
   first test and still be incomplete: a day at 74% of the median with 18.5% unshipped turned the
   weekly change from plus to minus.

The **last complete day** is the newest day that passes both tests and ends a run of at least 7
present days. A single present day after a hole is no anchor: skip it and use the run before the
hole. If there is no such run, use the newest day that passes both tests and call all three weeks
provisional.

The second test only picks the last day. Older days in the weeks need to be present, not fully
shipped: some orders ship late.

A day in one of the weeks that is not present is a missing day.

**Orders of this week that have not shipped yet** make this week look worse than it is. Take their
share of this week's `sales + unshipped`:

- Over 5%: **Disclose** "{amount} ordered this week has not shipped yet and is not counted".
- Over 10%: also call this week's comparisons provisional, and give the share as the reason. This
  happens on small accounts and on accounts that ship late.

## Products

Table `amazon_profit_by_sku_and_date` (premium). `groupBy`: `seller_or_vendor_id`, `currency`,
`child_asin`, `product_name`. `sum` of `total_sales` as `sales`, `total_units_sold` as `units`. Never
group by `date` as well: a week can exceed 11,000 rows.

## Traps

- `sellers_and_vendors_list` says `UK`, the tables say `GB`. Both mean the United Kingdom.
- **Sales without tax**, if the user asks: subtract the `sum` of `sales_tax`. The account then belongs to
  "own sales, without tax".
- **Orders** do not add up over products, because one order can hold several. Take `total_orders` from
  the daily table.
- **Sessions, page views, Buy Box**, if the user asks: they are per ASIN and day and repeat on every SKU
  row, so never `sum` them. Group by `date` and `child_asin`, use `max`, then add the days. They arrive up
  to 3 days after sales, sometimes much later, and Amazon revises them for 30 days. Use only days that
  have them, and say which days are missing.
