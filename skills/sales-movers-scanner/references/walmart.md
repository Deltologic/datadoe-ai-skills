# Walmart (`WALMART_SELLER`)

- **Sales, in the report:** "Walmart: GMV, item price plus shipping paid by the buyer, after
  cancellations and refunds, without tax".
- **Second part:** `cancelled and refunded`. Next: read the reasons in Seller Center.
- **Levers:** `value` = `items + shipping` and `units` = `line_units`, both from the order lines. For
  single days, weeks and the overview use `placed_units`; the two can differ by a few percent.
- **Currency:** USD.
- **Product id:** SKU.

**Why the order lines.** `gmv_value` falls when refunds rise, with the same orders. On some accounts
Walmart takes the refund off the day of the order, so the refund column reads near zero and the loss
looks like fewer orders. An order line keeps its full value.

## Exports

All tables are standard.

- **Daily totals:** `walmart_item_performance` over the 90 days that end today (or from the start of the
  look-back). `groupBy`: `seller_or_vendor_id`, `date`. `sum` of `gmv_value` as `sales`,
  `authorized_units` as `placed_units`, `total_product_visits` as `visits`, `product_level_pageviews` as
  `page_views` and `total_ly_gmv_value` as `year_ago`: Walmart's own sales of the same weekday a year
  before, for the year-earlier line.
- **Period totals:** two exports per period, `groupBy`: `seller_or_vendor_id`, `sku`.
  - `walmart_item_performance`: `sum` of `gmv_value` as `sales`, and of `visits` and `page_views` as
    above.
  - `walmart_order_items`: `sum` of `item_price_value` as `items`, `item_shipping_price_value` as
    `shipping`, `quantity` as `line_units`. `item_price_value` is the price of the whole line, not of
    one unit. Walmart keeps 180 days of orders. Against a year ago this export is empty: leave it out,
    and take the daily totals of the prior period in an export of its own.
- **Span:** `walmart_item_performance`, filter `authorized_units` `>` `0`, same `groupBy`. `sum` of
  `gmv_value` as `sales`, `max` of `date` as `last_sold`. `having`: `sales` above the threshold.
- **Daily rows:** `walmart_item_performance`, filter `sku` `in` the products. `groupBy`:
  `seller_or_vendor_id`, `date`, `sku`, `product_name`. `sum` of `sales`, `placed_units` and `visits` as
  above.
- **Visits check:** `walmart_item_performance` over both periods, filters `total_product_visits` `>` `0`
  and `authorized_units` `=` `0`, `groupBy`: `seller_or_vendor_id`, `count` of `sku` as `visit_rows`.
- **Stock and Buy Box by day:** `walmart_pricing_insights`, from the start of the look-back to today,
  same filter. Columns `seller_or_vendor_id`, `date`, `sku`, `inventory_count` (the stock),
  `buy_box_win_rate` (text, 0 to 100). The history starts when DataDoe first read it, often after the
  periods.
- **Listing now:** `walmart_listings` (`seller_or_vendor_id`, `sku`, `product_name`, `published_status`,
  `availability`) and `walmart_unpublished_items` (`seller_or_vendor_id`, `sku`, `unpublished_date`,
  `unpublish_reasons`), same filter, no `from` or `to`.

A SKU with a comma does not work in an `in` filter. Read it with `=` in its own export.

## Last complete day

The newest `date` of the account. The report is 2 to 4 days behind, and its newest day is complete. A
date without a row had no orders: it is a zero, not a missing day.

## Visits

Two things make visits unusable:

- **For the account:** the visits check returns no row for it. Some accounts get no row for a day with
  visits only, so the visits follow the orders by construction.
- **For a SKU:** units on fewer than three quarters of the days of a period (a day with visits and no
  order is often left out, so the visits of a slow SKU are too low), fewer than 1 or more than 3 page
  views per visit in a period, or a ratio that changes by 1.5 times or more between the periods.

## Off days, why, Buy Box, price

- **Off day:** no unit and no visit, or no row at all. If the visits of the account are unusable, or if
  the SKU had units on fewer than half of the days of the stronger period (*dark now*: of the prior
  period and of the look-back), this only means a day without an order. Then use cause 3 and *dark now*
  only with a known reason.
- **`{why}`**, the first that holds:
  1. `no longer in the catalog`: no row in `walmart_listings`.
  2. `out of stock`, from the stock of the off days up to the newest daily row, if the first figure is
     within 7 days after the product stopped.
  3. `unpublished`: `published_status` is not `PUBLISHED`, and `unpublished_date` is not after its first
     off day in the two periods. Print the reason. A later date: go on, and print it as "unpublished
     since {date}, after it stopped".
  4. `out of stock now`: no unit since the product stopped, up to the newest daily row, and its newest
     `inventory_count` is 0, or it has none and `availability` is `Out_of_stock`. Restock first, but say
     that the data does not show when the stock ran out.
  5. `cause unknown`. If it is published and has stock, say so: these can also be days without an order.
- **Buy Box figure:** the average `buy_box_win_rate` over the days with stock, and only if both periods
  have such days. An offer without stock keeps its win rate.
- **Price:** `value` holds the shipping the buyer paid. If `items` per unit moved by less than 1%, call
  the lever `shipping paid by buyers`, in the figures and as a cause. Take "(price {%})" from `items`
  per unit too.

## Traps

- **Negative sales are real:** refunds of earlier orders. Never filter on `gmv_value`.
- **Disclose** always: "Walmart sales of the recent period can still go down with later cancellations
  and refunds. *Cancelled and refunded* also holds the small differences between Walmart's two reports."
- Do not divide by `total_units`: it is net of refunds and can be negative.
- **Go on with:** unpublished: Walmart Unpublished Items Check. Out of stock: Walmart WFS Restock
  Priority Alert, for items in WFS. Buy Box: Walmart Buy Box Win-Back. Conversion: Walmart Listing
  Quality Score Booster.
