# Amazon Vendor (`VENDOR`)

- **Sales, in the report:** "Amazon Vendor: what Amazon's customers paid for your shipped products,
  without tax. This is Amazon's revenue, not what Amazon paid you."
- **Second part:** `shipping`: orders shipped earlier or later than they were placed. Amazon ships
  little at weekends and nothing on holidays, and then catches up, so sales can move while demand does
  not. Next: compare the ordered part, and look at `open_orders` and the stock.
- **Levers:** `value` = `ordered`, `units` = `units`, both of customer orders. `visits` = glance views.
- **Currency:** the filled value of `manufacturing_retail_shipped_revenue_currency`. Rows where it is
  empty hold products that were seen or ordered but not shipped. Add them to the same account.
- **Product id:** ASIN.

## Exports

One standard table holds the figures: `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`.
**Use the `manufacturing_retail_` columns only.** The `sourcing_retail_` columns are a second view of
the same sales, and only the manufacturing view has customer orders and glance views.

| Alias | `sum` of |
|---|---|
| `sales` | `manufacturing_retail_shipped_revenue` |
| `ordered` | `manufacturing_retail_ordered_revenue_amount` |
| `units` | `manufacturing_retail_ordered_units` |
| `visits` | `glance_views` |
| `stock` | `manufacturing_retail_sellable_on_hand_inventory_units` |
| `open_orders` | `manufacturing_retail_unfilled_customer_ordered_units` |

- **Daily totals:** all six over the last 380 + 2`n` days up to yesterday. `groupBy`:
  `seller_or_vendor_id`, `date`, `manufacturing_retail_shipped_revenue_currency`.
- **Period totals:** `sales`, `ordered`, `units`, `visits`, one export per period. `groupBy`:
  `seller_or_vendor_id`, `child_asin`. `having` (`or`): `sales` `!=` `0`, `ordered` `!=` `0`. The views
  of products without sales are missing here, so take the account's visits from the daily totals.
- **Span:** filter `manufacturing_retail_ordered_units` `>` `0`, same `groupBy`, `ordered`, and `max` of
  `date` as `last_sold`. `having`: `ordered` above the threshold. For the candidates read "sales" as
  `ordered`.
- **Daily rows:** all six, and the `avg` of `lost_featured_offer` as `lost`, filter `child_asin` `in`
  the products. `groupBy`: `seller_or_vendor_id`, `date`, `child_asin`. There is no other stock export.
- **Names:** the table has none. One export of `amazon_products_by_child_asin`: columns `child_asin` and
  `product_name`, filter `child_asin` `in` the products, no `from` or `to`.

## Last complete day

The newest date with `sales` and `visits` above zero. Vendor data is 2 to 4 days behind. Do not test
days against a median: a date with rows but no sales is a real zero. A date with no rows at all is a
missing day.

## Off days, why, Buy Box

- **Off day:** no unit ordered, and no glance view or a `stock` of 0.
- **`stock` is a snapshot.** Never add it over days. On some days Amazon sends 0 or nothing for almost
  the whole account. If the account's `stock` of a day is under half of its median, that day has **no**
  stock figure: do not read it as out of stock. An empty value is no figure either.
- **More reasons:** none. Write `out of stock at Amazon`.
- **Buy Box figure:** 100 x `lost`, averaged over the days with `visits` as the weight: the share of
  views where another offer had the Featured Offer. Glance views count only the views where Amazon had
  it, so a loss shows up as **traffic**. A decliner loses it when the figure goes up. If `lost` is 0 or
  empty on every row, there is no Buy Box figure.

## Traps

- What Amazon paid the vendor is `manufacturing_retail_shipped_cogs`. Show it only if the user asks,
  under its own name.
- **Go on with:** out of stock or low stock: Vendor Forecast Cover Check. Cause unknown or traffic:
  Vendor Catalog Audit.
