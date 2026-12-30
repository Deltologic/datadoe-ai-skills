# Amazon Seller (`SELLER`)

- **Sales, in the report:** "Amazon Seller: shipped orders by order date, item price plus shipping paid
  by the buyer, before refunds" and then "tax included", or "without tax" for US and CA.
- **Second part:** `not shipped yet`. An order counts in `sales` once it ships. Next: wait two days and
  look again.
- **Levers:** `value` = `sales + unshipped`, `units` = `units_sold + unsent_units`, `visits` = sessions.
- **Currency:** the `currency` column. Leave out the rows where it is empty: they hold no sales and no
  sessions.
- **Product id:** child ASIN.

## Exports

- **Daily totals:** table `amazon_profit_by_date` (premium), the last 380 + 2`n` days up to yesterday,
  for the year-earlier figures too. `groupBy`: `seller_or_vendor_id`, `date`, `currency`. `sum` of
  `total_sales` as `sales`, `total_units_sold` as `units_sold`, `unshipped_sales` as `unshipped`,
  `unshipped_units` as `unsent_units`, `ordered_product_sales` as `ordered`, `asin_browser_sessions` as
  `web`, `asin_mobile_sessions` as `app`, `browser_sessions` as `account_web`, `mobile_sessions` as
  `account_app`.
- **Period totals:** table `amazon_profit_by_sku_and_date` (premium), one export per period. `groupBy`:
  `seller_or_vendor_id`, `currency`, `child_asin`. `sum` as above: `sales`, `units_sold`, `unshipped`,
  `unsent_units`. `having` (`or`): `sales` `!=` `0`, `unshipped` `!=` `0`. Never group by `date` here: a
  week can exceed 11,000 rows. Drop rows with an empty `child_asin`.
- **Span:** the same table, filter `total_units_sold` `>` `0`. `groupBy` as above. `sum` of
  `total_sales` as `sales`, `max` of `date` as `last_sold`. `having`: `sales` above the threshold.
- **Daily rows:** the same table, filter `child_asin` `in` the products. `groupBy`:
  `seller_or_vendor_id`, `date`, `child_asin`, `product_name`. `sum` of `sales`, `units_sold` and
  `unsent_units`, but **`max`** of `total_sessions` as `visits`, `total_page_views` as `page_views` and
  `avg_buybox_percentage` as `buy_box`. These three are per ASIN and repeat on every SKU row, so a `sum`
  counts them once per SKU. Then merge the rows of one ASIN and day, because some have an empty name:
  add up the sums, take the `max` of the three. The visits of a period are the daily `visits` added up.
- **Stock by day:** table `amazon_fba_inventory_health` (premium), the same days and filter. `groupBy`:
  `seller_or_vendor_id`, `date`, `child_asin`. `sum` of `available` as `stock`. Only products in FBA
  have rows, and the history starts when the account was connected.

## Last complete day

Orders count once they ship, and traffic arrives later than sales: 1 to 3 days as a rule, up to 13 days
measured, with holes. Test each day. Medians are over the 50 days that end yesterday, without the newest
3.

1. **Sales are present** if `sales` and `units_sold` are both at least 60% of their median. A lower day
   is present too if Amazon confirms it: `ordered` is not empty, and `sales + unshipped` is at least 90%
   of it. This keeps real low days, such as Christmas or any day of a small account, from being taken
   for missing data.
2. **Traffic is present** if `account_web + account_app` is above 0 and `web + app` is at least 98% of
   it, however low the day is. `web + app` adds up the sessions of the ASINs. They can be missing on a
   day when the account figure is full, and every product would then read as a traffic loss.
3. **The day has shipped** if `unshipped` is at most 10% of `sales + unshipped`.

The **last complete day** is the newest day that passes all three and ends a run of 2`n` days that pass
the first two, so that both periods are covered. If there is none in the last 14 days, a run of 7 is
enough. A day in the periods that fails the first or the second test is a missing day.

**Unshipped orders.** If `unshipped` is over 10% of the recent `sales + unshipped`, the comparison is
provisional. **Disclose** "{amount} of the recent period has not shipped yet and is not in the sales" if
it is over 1% of them.

## Off days, why, Buy Box

- **Off day:** no unit, and at least one of these: `stock` 0, no `visits`, `buy_box` 0. A day with units
  is never off, even with `stock` 0: the product can still sell as seller-fulfilled or from another
  country. If it sold although `stock` was 0 on every day of both periods, it has no stock figure. A
  product without stock keeps its visits, so without the stock figure it reads as a conversion or Buy
  Box problem.
- **More reasons:** none. With `cause unknown`, say that the listing may be inactive or suppressed.
- **Buy Box figure:** `buy_box` averaged over the days with `page_views` as the weight. A day without
  page views reads 0 and must not count.

## Traps

- `sellers_and_vendors_list` says `UK`, the tables say `GB`. Both mean the United Kingdom.
- Orders do not add up over products, because one order can hold several. Show units.
- Amazon revises traffic for 30 days, so a repeated report can differ a little.
- **Go on with:** out of stock: Restock Priority Alert. Cause unknown or traffic: Suppressed Inactive
  Listings Check. Buy Box: Buy Box Loss Root Cause. Conversion: Amazon Listing Optimizer.
