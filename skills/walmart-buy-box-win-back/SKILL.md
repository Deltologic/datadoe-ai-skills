---
name: walmart-buy-box-win-back
description: >-
  Find the Walmart offers that lost the Buy Box or only share it, how much each one
  sells, and whether price is the cause at all - or stock, an unpublished item, the
  shipping price or a repricer. Where price is the cause it proposes a price that matches
  the Buy Box winner's total, never below your cost floor, never on a SKU a repricer
  strategy manages and never aimed at your own Amazon listing, and can change it through
  DataDoe Actions - always a dry run and a before-and-after table first, and a real
  change only on your explicit approval. Without Walmart Actions it stays read-only and
  prints the prices to set in Seller Center. Live from DataDoe, Walmart US. Use for
  "Walmart Buy Box", "lost the Buy Box on Walmart", "Buy Box win rate", "win back the
  Buy Box", "who has my Buy Box", "match the Buy Box price", or "Walmart price update".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Buy Box Win-Back
  access: write
  category: Listings & Content
  interface: mcp
  output: action
---

# Walmart Buy Box Win-Back

On Walmart several sellers can sell the same item, and one offer gets the Buy Box: the
"Add to cart" button. This skill finds your offers that lost it or only share it, ranks
them by what they sell, and says for each one whether price is the cause at all. Where it
is, it proposes a price with its reasoning, and after your approval it can change the
price through a DataDoe Action. It never writes on its own: a dry run and a
before-and-after table come first. Live from DataDoe, runs in chat.

## When to use this

- Sales of a Walmart item dropped and you know of no stock-out.
- Weekly check of who holds the Buy Box on your best sellers.
- Another seller appeared on one of your items.
- Before a price change, to see what the Buy Box winner charges, shipping included.
- Trigger phrases: "Walmart Buy Box", "lost the Buy Box on Walmart", "Buy Box win rate",
  "win back the Buy Box", "who has my Buy Box", "match the Buy Box price", "Walmart price
  update".

## The framework. Can it win, is it price, then the price

1. **Can the offer win at all? Check this before price.** Only an offer that is published
   and in stock can hold the Buy Box: `published_status = PUBLISHED` and `availability =
   In_stock` in `walmart_listings`. On two accounts the Buy Box report held exactly those
   offers and no others. Everything else is a stock or publishing problem, and no price
   wins it back:
   - **Out of stock.** Pricing insights keep a win rate on offers with no stock. On one
     account the offer with the highest 30-day sales among those with a low win rate had
     been out of stock for more than a week and still showed a win rate above 25%, and
     on another an offer out of stock for almost two months showed 100. A win rate on an
     out-of-stock offer is history. Its fix is stock.
   - **Unpublished.** These offers have no Buy Box row and no pricing insights row.
2. **Two reads of the Buy Box, and they answer different questions.**
   `is_seller_buy_box_winner` in `walmart_buybox` (`Y` or `N`) says who held the Buy Box
   when Walmart built the report. `buy_box_win_rate` in `walmart_pricing_insights` is the
   share of the time you held it, in percent, over a window the data does not state. On
   one account two offers read `Y` with win rates near 40 and 50, and one read `N` with a
   win rate under 1. So an offer that can win is in one of three states:
   - **Lost** - `N`.
   - **Sharing** - `Y` and a win rate under 95.
   - **Holding** - `Y` and a win rate of 95 or more, or `Y` with no win rate to read.
   A low win rate on a `Y` row is not always sharing. An offer that came back in stock a
   day ago read `Y` with a win rate under 1: the rate covered its days without stock.
   The trend (step 12) tells the two apart.
3. **Price is the cause only when the totals say so.** Shoppers pay the item price plus
   shipping, so compare totals: yours (`seller_item_price_value` +
   `seller_ship_price_value`) with the winner's (`buy_box_item_price_value` +
   `buy_box_ship_price_value`). An empty shipping price counts as 0. See the cause table
   below. Only a lost offer whose total is above the winner's is a price case.
4. **The data gives the winner's price, not the winner.** There is no seller name and no
   list of the offers on the item. Write "the Buy Box winner", never "a competitor
   undercut you" and never a name.
5. **Walmart's suggested price is not a Buy Box fix by itself.** `suggested_price_value`
   comes with a driver (`BUYBOX_PRICE`, `COMPETITOR_PRICE`, `WALMART_SUGGESTED_PRICE`,
   `NONE`). On one account it was below the current price on offers that held the Buy Box
   all the time, and above the current price on offers that held it half of the time.
   Print it with its driver next to your own proposal. Never use it as the proposal.
6. **The competitor in the data is another website, not the Buy Box winner.**
   `competitor_price_value` is the price Walmart found on another site, most often
   Amazon; the item report holds the link. `is_price_competitive` and
   `price_competitive_score` are about that site: on two accounts the flag read `true`
   next to a score of 0. None of the three says who holds the Buy Box. The proposal is
   always aimed at the Buy Box winner's total, never at the competitor price. When the
   link is an Amazon listing it can be your own: a Walmart price under your own Amazon
   price is a decision for both channels, so ask before proposing it (step 13).
7. **A repricer strategy outranks a manual price.** Which SKU a strategy manages is in the
   item report (`Repricer Strategy` inside `extra_columns`), with the lowest and highest
   price the seller allows. The repricer columns of `walmart_pricing_insights` were empty
   on an account where two SKUs had a strategy - and those two were offers that shared
   the Buy Box at a matched price. A managed SKU gets no proposed price: the strategy
   would change a manual price again. Say which strategy manages it and whether its
   lowest allowed price is above the Buy Box price.
8. **Never below the floor.** A proposed price needs a floor: one the seller gives, in
   any form, or one built from the stored cost (Configuration). No floor, no proposal:
   print the winner's total and ask for a floor. A winner's total under the floor means
   this Buy Box is not worth winning at that price: say so and propose nothing.
9. **Rank by money, never by count or by win rate.** Money is the offer's own sales of
   the last 30 days, net of the refunds and cancellations booked in those days. An offer
   that lost the Buy Box all month sells little for that very reason, so print the page
   views of its product page next to the sales and use them as the second sort key. Do
   not turn page views into dollars. Do not rank by Walmart's `traffic` band: it read
   `VERY_HIGH` on nearly every row of one account, an offer with a couple of dozen page
   views in 30 days included.
10. **No estimate of sales gained.** Walmart's `potential_gmv_lift_value` was empty on
    every row of two accounts. When it is filled, print it as Walmart's figure. Never
    compute one, and never say the Buy Box will come back: a matched total removes the
    price gap, and the data does not show what else Walmart weighs.
11. **Write only on approval.** The price change is `WALMART_PRICES_UPDATE`: a dry run
    first, then the before-and-after table, then a live call only when the seller approves
    that table in so many words. When Walmart Actions are not available the skill stays
    read-only (see "Write step").

**The cause, for an offer that can win and is lost or sharing**

| Cause | Test | What follows |
| --- | --- | --- |
| Priced out | lost, your total above the winner's, your item price above the winner's item price | a proposed price, if the guardrails allow it |
| Shipping price | lost, your total above the winner's, your item price at or below the winner's item price | the gap is your shipping price. Fix the shipping price or template. No item price proposal |
| Matched price | your total equals the winner's | not a price case. On a `Y` row the Buy Box price is your own price. Do not undercut a matched price |
| Cheaper, still lost | lost, your total below the winner's | not price. The data does not hold the winner's delivery promise or seller standing. Print `buy_box_eligible` and who ships the offer, and stop |
| No Buy Box price | the winner's price is empty | nothing to compare. Say so |

No test account had a shipping price case or a "cheaper, still lost" case: both accounts
showed a shipping price of 0 or empty on every row.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD. The account must be a Walmart seller
  (`accountType = WALMART_SELLER` in `sellers_and_vendors_list`); Walmart tables are
  available when Walmart data access is enabled for the organization. An export reads
  Walmart accounts or Amazon accounts, never both in one request.
- **Export rules:**
  - Every `exports_create` call needs `columns`, `limit` and `outputType`. In an
    aggregated export `columns` holds the groupBy fields and the aliases of the
    aggregations. Where a step names no limit, use `limit 5000`.
  - A filter is an object: `{"combinator": "and", "rules": [{"field": "gmv_value",
    "operator": ">", "value": "0", "not": false}]}`. `value` is text, also for a number.
    An `in` filter takes a comma-separated list; a SKU with spaces works in it, a SKU
    with a comma does not - filter that one with `=` in its own export.
  - The response of `exports_create` already carries `status` and `rowCount`. An export
    can come back `PENDING` for up to about three minutes: poll `exports_get`, do not
    resend. Read a finished export with `exports_raw_download` (inline) or
    `exports_raw_url_get` (a link, valid for five minutes) and parse it from a file.
  - An export with 0 rows is an empty file with no header line (CSV) or `[]` (JSON):
    take the row count from `rowCount`.
  - Parse a CSV with a CSV parser and read columns by header name, never by position:
    account and product names hold commas, and a row export starts with account columns
    you did not ask for. Keep `sku` as text. A number in a JSON export can arrive as
    text: cast it.
  - Caps: 5,000 rows per CSV export, 1,000 per JSON. Page a longer result with `skip`
    and `orderByColumn sku`.
- Dates: **today** is the day of the run, **yesterday** the day before. The sales window
  is the 30 calendar days ending yesterday. Print a date as `YYYY-MM-DD` and a read time
  as `YYYY-MM-DD HH:MM UTC`.
- Thresholds (use these words in the report):
  - Win rate under 95 on a `Y` row = **sharing**. 95 or more = **holding**.
  - A proposed price more than 15% under the current price = **large gap**. This is this
    skill's rule of thumb. A winner's price that far down can be a different pack, a
    different condition or a price that is gone tomorrow: on one account a winner's
    price well under an offer was gone at the next daily read.
  - A Buy Box report read more than 48 hours before the run = **stale**: report it
    first, and do not offer the write step.
  - Stock under 10 units on a lost or sharing offer = **low stock**.
- Data sources (resolve each by table name with `exports_sources_get`). Only
  `walmart_pricing_insights` and `walmart_item_performance` need a date period:
  - `walmart_listings` - the catalog, one row per SKU, current state, read four times a
    day. `sku`, `product_name`, `published_status` (`PUBLISHED`, `UNPUBLISHED` seen),
    `lifecycle_status` (`ACTIVE`, `RETIRED`, `ARCHIVED` seen), `availability`
    (`In_stock`, `Out_of_stock`), `listing_price_value`, `cogs_present` (`true` /
    `false`), `cogs_total_value`, `dt_updated` (when DataDoe read the row, UTC).
    `cogs_total_value` is `0`, not empty, when no cost is stored: decide on
    `cogs_present`, never on the value.
  - `walmart_buybox` - Walmart's Buy Box report, one row per offer that is published and
    in stock, current state, read once a day. `sku`, `product_name`,
    `seller_item_price_value`, `seller_ship_price_value`, `is_seller_buy_box_winner`
    (`Y` / `N` as text), `buy_box_item_price_value`, `buy_box_ship_price_value`,
    `dt_updated`. The shipping prices were empty on every `Y` row and 0 on the `N` row,
    and on every `Y` row the Buy Box price was the seller's own price. This is the only
    table with both shipping prices, so proposals come from here, and **price now** is
    its `seller_item_price_value`.
  - `walmart_pricing_insights` - one row per published SKU and day it was read
    (`requiresDatePeriod: true`). `date`, `sku`, `current_price_value`,
    `buy_box_total_price_value`, `buy_box_win_rate` (percent as text: `100`, `0`,
    `42.5`), `competitor_price_value` (`-1` or empty = none), `suggested_price_value`,
    `suggested_price_driver`, `potential_gmv_lift_value`, `fulfillment`
    (`WALMART_FULFILLED` = shipped by Walmart, WFS; `SELLER_FULFILLED_WFS_ELIGIBLE` =
    shipped by the seller now), `inventory_count` (the units Walmart can sell now, from
    WFS or from the seller's own stock), `promo_status` (empty on every row of two
    accounts) and `walmart_funded_status` (`ACTIVE_OPT_IN`, `INACTIVE_OPT_IN`, `OPT_OUT`
    seen; read `ACTIVE_OPT_IN` as a Walmart-funded incentive that is active on the item:
    Walmart pays for a price under the seller's own). Three
    limits: it is read in parts, so a day can lack SKUs (on one account a fifth of the
    catalog was missing every day, an in-stock best seller on the latest day included);
    history starts on the day DataDoe first read the table for the account, which can be
    later than the day the account was connected (two days on one account, about two
    weeks on the other); and the win rate moves by several points from one day to the
    next. `buy_box_total_price_value` is empty on most out-of-stock rows: an empty
    value is "no Buy Box price", never 0. Do not use `price_differential`,
    `gmv_30_days_value` or the `repricer_*` columns from this table.
  - `walmart_item_report` - Walmart's item report, one row per SKU, current state, read
    once a day - it can be a day older than the Buy Box report, so print its read time
    (`dt_updated`). `sku`, `buy_box_eligible` (`Yes` on every row of two accounts) and
    `extra_columns`, a **JSON string** whose values are all strings. Keys used here:
    `Repricer Strategy` (the strategy's name; present only on managed SKUs), `Repricer
    Status`, `Minimum Seller Allowed Price`, `Maximum Seller Allowed Price`, `Competitor
    URL`, `Competitor Price`, `Competitor Ship Price`, `Competitor Last Date Fetched`,
    `Price Type` (`Base` on every row of two accounts), `Promo Start Date`, `Promo End
    Date`. Dates in it are `MM/DD/YYYY`. `Offer Start Date` and `Offer End Date` are the
    life of the offer, not a promotion. An Amazon link holds `amazon.com/dp/{ASIN}`,
    with `http` or `https` in front and often a query string behind: the ASIN is the 10
    characters after `/dp/`. eBay links were seen too. `Repricer Status` values seen:
    `Price Adjusted`, `Current Offer At Or Below Target`, `Price Adjusted By CAP`,
    `Price Adjusted By BCAP`. The last two also sat on SKUs with no strategy, on an
    account with no strategies at all: print them as written and do not read them as a
    repricer. Walmart adds headers to this file without notice: read the keys you find
    and do not fail on a missing one. Do not take the price or who ships the offer from
    this table.
  - `walmart_repricer_strategies` - one row per strategy, current state: `repricer_strategy`
    (the name the item report uses), `enabled`, `assigned_count`, `strategies` (a **JSON
    string**, such as `[{"adjustmentType":"UNIT","adjustmentValue":0.05,"strategyType":"Buy
    Box Price"}]`). The data does not say whether the adjustment is above or below.
    Empty for a seller with no strategies. On one account the item report named only the
    SKUs of an enabled strategy, while two switched-off strategies also had SKUs
    assigned: which SKUs those are, the data does not say.
  - `walmart_item_performance` - one row per SKU and day on which something was booked
    (`requiresDatePeriod: true`; `sku`, `date`, `gmv_value`, `product_level_pageviews`).
    `gmv_value` is that day's sales minus that day's refunds and cancellations, so it
    can be zero or negative: sum it without a filter. `product_level_pageviews` are the
    views of the product page, whoever holds the Buy Box. A day with nothing booked has
    no row - on one account a SKU had a row only on days with an order - so the sum of
    page views is a lower bound, and a SKU with no row has no figure: print `-`. The
    latest day can be behind today (two or three days on two accounts). Do not derive a
    referral fee from `commission_value`: on one account it ran from about 1% to 15% of
    GMV per SKU.
  - `walmart_wfs_inventory` - WFS stock, one row per SKU, current state: `sku`,
    `stock_status` (`In Stock`, `At Risk`, `Out of Stock`, `New To WFS`, `Long Term Out of
    Stock` seen), `available_units`, `inbound_units`, `out_of_stock_date` (`YYYY-MM-DD`,
    often empty). Empty for sellers without WFS. `out_of_stock_date` is the day the WFS
    stock ran out, not the day the offer stopped selling: one offer sold from the
    seller's own stock for weeks after it, and the only lost offer of one account had no
    WFS stock and dozens of units of its own. `availability` decides whether an offer is in
    stock; `inventory_count` gives the units.
- **Floor.** A proposed price is never below the floor. In this order:
  1. A floor the seller gives, per SKU or as a rule ("cost plus 20%", "80% of the price
     now"). A share of the price is taken on price now.
  2. `cogs_present = true`: floor = (`cogs_total_value` + the fulfilment cost per unit
     the seller gives) / (1 - referral fee rate). With no rate given, use 15% and print
     it as an assumption to confirm. With no fulfilment cost given, use 0 and print
     "floor covers product cost and referral fee only": WFS fees and the seller's own
     shipping cost are not in the data. Both are confirmed in step 16.
  3. Neither: no proposed price. Print the winner's total and "needs your floor".
  Round a floor up to the cent.
- **Write Action:** `WALMART_PRICES_UPDATE` (`actions_start`), `details` =
  `{"prices": [{"sku": "<sku>", "price": 24.99}]}`. The regular price in USD, whole
  cents, each SKU once, a SKU of at most 50 characters, at most 50 SKUs per Action.
  Never send the optional `promotion` object: this skill changes the regular price only.
  `sellerOrVendorId` is the Walmart account's id.
- A source with `enabled: false` was switched off by the user: say which table is off
  and what the report loses without it. `accessAllowed: false` means your role cannot
  read the table: say so. Without `walmart_buybox` or `walmart_listings` there is no
  report.

## Step-by-step workflow (MCP-native)

### Phase 1 - Find and diagnose (read)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). No Walmart account: say so and stop. Several: ask which one; the
   report covers one seller. On `walmartSellerConnection`, `needsReauthorization: true`
   means the data stopped updating and an `initialLoadStage` other than `COMPLETE` means
   the first load is still running: say either before any number.
2. `exports_sources_get` -> resolve the seven tables above, one call per table name.
   Each call returns several candidates: take the one whose `tableName` equals the name
   and read `enabled` and `accessAllowed` on that one.
3. **Catalog.** `exports_create` on `walmart_listings`, columns `sku`, `product_name`,
   `published_status`, `lifecycle_status`, `availability`, `listing_price_value`,
   `cogs_present`, `cogs_total_value`, `dt_updated`, CSV, `limit 5000`, `orderByColumn
   sku`. Count: all offers {N}; published and in stock {I}; published and out of stock
   {O}; unpublished {U} = every offer whose `published_status` is not `PUBLISHED`.
4. **Buy Box report.** `exports_create` on `walmart_buybox`, the columns from
   Configuration, CSV, `limit 5000`, `orderByColumn sku`. Take the read time from
   `dt_updated`. More than 48 hours before the run: stale. **No rows:** when {I} is 0,
   no offer is in stock - skip steps 7, 8, 10, 12, 13 and 14 and run the rest; when {I} is
   above 0, Walmart's report has not been read yet for this account - every in-stock
   offer goes to "no Buy Box row" in step 7. Either way there is no proposal.
5. **Sales.** Two exports on `walmart_item_performance`, `from` = yesterday minus 29
   days, `to` = yesterday, `groupBy [sku]`, CSV, `limit 5000`:
   - without a filter: `sum(gmv_value)`, `sum(product_level_pageviews)`, `max(date)`
     with aliases - net sales, page views, and each SKU's latest row;
   - with the filter `gmv_value > 0`: `max(date)` with an alias - the last day with a
     sale.
   The latest day with data is the highest `max(date)` of the first export: print it
   with the window. A SKU with no row sold nothing in the window: print $0 for its
   sales and `-` for its page views.
6. **Pricing insights.** First find the snapshot: `exports_create` on
   `walmart_pricing_insights`, `from` = 30 days ago, `to` = today, aggregations
   `max(date)`, `min(date)`, `countDistinct(date)` with aliases, no `groupBy`, the three
   aliases as `columns`, JSON, `limit 2` (the export has one row). Then pull the latest
   day: `from` = `to` = that day, the columns from Configuration, CSV, `limit 5000`,
   `orderByColumn sku`. Then the look-back: for every published in-stock SKU, and every
   out-of-stock SKU with net sales above 0 in step 5, that has no row on that day, run
   one more export with the same columns, `sku in` those SKUs, `from` = the latest day
   minus 7, `to` = the latest day minus 1, and keep each SKU's latest row. Print
   "(read {date})" next to a win rate that is not from the latest day. A SKU with no row
   at all has no win rate: print "not read".
7. **Split by step 3, then by state.** Join on `sku`. Offers that are published and in
   stock: `N` = lost; `Y` with a win rate under 95 = sharing; the rest of the `Y` rows =
   holding. A published in-stock offer with no Buy Box row goes to "no Buy Box row" with
   its pricing insights figures and gets no proposal: without the report there is no
   shipping price to compare. The catalog is read later in the day than the Buy Box
   report, so an offer restocked in between can be here for that reason alone. Offers
   that are out of stock or unpublished are not diagnosed for price, whatever their win
   rate.
8. **Cause.** For every lost and sharing offer compute both totals from the Buy Box
   report and apply the cause table. The gap is your total minus the winner's total.
   When your shipping price is above the winner's, say how much of the gap is shipping.
9. **Out of stock.** From step 3 take the published out-of-stock offers and join step 5.
   The ones with net sales above 0 in the window are the list, ranked by those sales,
   with the last day with a sale. The rest are one line with their count. From the
   offer's pricing insights row (step 6) add two notes, each only when it holds: a win
   rate above 0 -> "win rate {w}% is from before it ran out"; `buy_box_total_price_value`
   filled and `current_price_value` above it -> "priced ${gap} above the Buy Box price
   Walmart last recorded - check the price when stock is back", and with
   `walmart_funded_status = ACTIVE_OPT_IN` add "a Walmart-funded price cut is active, so
   that price may be the offer's own". No pricing insights row: no note. Propose no price
   for an offer that has no stock.
10. **Item report and strategies** (when any offer is lost or sharing). `exports_create`
    on `walmart_item_report`, `sku in` the lost and sharing SKUs (chunks of 100),
    columns `sku`, `buy_box_eligible`, `extra_columns`, `dt_updated`, CSV, `limit
    5000`. Parse `extra_columns` from the file. Then `exports_create` on
    `walmart_repricer_strategies`, columns `repricer_strategy`, `enabled`,
    `assigned_count`, `strategies`, JSON, `limit 1000`, and match a SKU's `Repricer
    Strategy` to `repricer_strategy` by name. For a managed SKU print the strategy, its
    rule as written ("{strategyType}, {adjustmentValue}" with `$` for `UNIT` and `%` for
    `PERCENTAGE`), whether it is enabled, and the lowest and highest allowed price.
    Compare the lowest allowed price with the Buy Box item price: when it is above, the
    strategy cannot follow the winner, and lowering it is the seller's decision. For an
    unmanaged SKU with a `Repricer Status` print "Repricer: none (Walmart status:
    {status})". A switched-off strategy with `assigned_count` above 0 gets one line:
    "{n} SKUs are assigned to the switched-off strategy {name}; the data does not say
    which". `buy_box_eligible` other than `Yes`: print it as the first cause of that
    offer.
11. **Stock detail** (when any offer is lost or sharing, or step 9 has a list).
    `exports_create` on `walmart_wfs_inventory`, `sku in` the lost, sharing and listed
    out-of-stock SKUs, columns `sku`, `stock_status`, `available_units`, `inbound_units`,
    `out_of_stock_date`, CSV, `limit 5000`.
    - Lost or sharing offer: the units are `inventory_count` from pricing insights, and
      who ships it is `fulfillment`. Shipped by Walmart: add the WFS `stock_status`.
      Shipped by the seller with a WFS row of 0 units: add "no WFS stock{ since
      {out_of_stock_date}}". Under 10 units: "low stock".
    - Listed out-of-stock offer: "0 units, {n} inbound", then "WFS stock out since
      {date}" when `out_of_stock_date` is filled. When that date is before the last day
      with a sale, add "sold from the seller's own stock until {last sale}". No WFS row:
      "0 units".
12. **Trend** (when step 6 found more than one snapshot day and any offer is lost or
    sharing). `exports_create` on `walmart_pricing_insights`, `from` = the latest day
    minus 13 days, `to` = the latest day, `sku in` the lost and sharing SKUs, columns
    `date`, `sku`, `current_price_value`, `buy_box_total_price_value`,
    `buy_box_win_rate`, `inventory_count`, CSV, `limit 5000`. Per SKU, over the {m} days
    it has a row:
    - the win rate on its first and its latest day;
    - on how many days the Buy Box price was under its price, the first such day, and
      whether the latest day is one of them. A first day that is the first snapshot day
      is not a start date: say "since at least";
    - how many times its own price changed;
    - **back in stock**: `inventory_count` was 0 on an earlier day. Then the win rate
      covers days without stock: on a sharing row print "back in stock since {the first
      day with units after the last day with 0}" instead of treating it as shared, and
      print the Buy Box price of the days it was under the offer's price;
    - **around 95**: the win rate was on the other side of 95 on the previous day. Print
      both values.
    One snapshot day: print "no earlier snapshot yet".
13. **Proposed price**, for the priced-out offers only. The **target** is the winner's
    total minus your own shipping price: the item price at which your total equals the
    winner's. It matches; it does not undercut. When the seller asks to go under the
    winner, subtract what they name and run the same checks. Check all seven reasons
    below for every priced-out offer and print every one that holds. An offer with any
    reason is left out of the proposal.
    1. **Repricer** - it has a `Repricer Strategy` (rule 7). When that strategy is
       switched off or not in `walmart_repricer_strategies`, say so: the seller can ask
       to include the SKU. No test account had such a SKU.
    2. **Promotion** - `promo_status` is not empty, `Price Type` is not `Base`, or today
       is between `Promo Start Date` and `Promo End Date`: a promotional price is
       running and the regular price is not what shoppers see. A promotion that ended
       before today is no reason. No test account had a running one.
    3. **Walmart-funded price cut** - `walmart_funded_status = ACTIVE_OPT_IN`: Walmart
       already pays for a lower price on this item, and the Buy Box price can be the
       offer's own funded price. The data cannot tell. The seller can ask to include it.
    4. **Price changed since the report** - `listing_price_value` differs from
       `seller_item_price_value`: the price was changed after the Buy Box report was
       built. Print both and wait for the next daily report.
    5. **Large gap** - the target is more than 15% under price now. The seller can ask
       to include the SKU by naming it.
    6. **Own Amazon listing** - `Competitor URL` is an Amazon listing. Compare the
       target with that listing's total (`Competitor Price` + `Competitor Ship Price`)
       and print the ASIN, the total and `Competitor Last Date Fetched`. Target equal
       to it: a note, no question. Target under it, or an old price (fetched more
       than 7 days ago, or pricing insights shows no competitor: `competitor_price_value`
       empty or `-1`): ask whether the listing is the seller's own. If it is, the SKU is
       left out until the seller decides the price for both channels. If it is not, it
       is no reason.
    7. **Floor** - there is no floor, or the target is under it (rule 8). When the only
       thing missing is the floor, print "needs your floor" with the winner's total and
       the other checks already passed.
    Print Walmart's `suggested_price_value` and driver next to every row. When it
    differs from the target, say so and keep the target.
14. **Can the skill write?** (when step 13 has a priced-out offer).
    `actions_details_schema_get` with `type: WALMART_PRICES_UPDATE`. Read the answer with
    the table in "Write step": read-only, preview only, or ready for a dry run. With a
    stale Buy Box report do not call it: the state is read-only, with the reason "the
    Buy Box report is more than 48 hours old".
15. **Report** in the output format, down to PROPOSED PRICES. This report never asks for
    an "apply": no dry run has run yet. When nothing is lost or shared, use the short
    form at the end of the output format. Then:
    - an offer is left out for "needs your floor" only -> ask for the floor. When the
      seller gives one, run step 13 again for those SKUs and print PROPOSED PRICES
      again;
    - there is a proposed price and the skill is not read-only -> go to Phase 2;
    - otherwise stop here.

### Phase 2 - Confirm

16. Ask which rows to change: all, or the SKUs. A floor, a fee rate or a fulfilment cost
    the skill assumed is confirmed here, and a question from step 13 is answered here.
    Do not go on without a selection. A reply of "apply" at this point is the selection,
    never the approval.

### Phase 3 - Apply (dry run, then live)

17. Build `details.prices` from the selected rows: `sku` as Walmart stores it, `price` =
    the proposed price. `actions_start` with `type: WALMART_PRICES_UPDATE`,
    `sellerOrVendorId`, `details` and **`dryRun: true`**. Expect `status: VALIDATED`,
    `validation.valid: true` and `actionId: null`. More than 50 SKUs: one Action per 50,
    and every dry run before anything else.
18. Print BEFORE AND AFTER with the dry run result, any `warnings` as written, and the
    header and last line the "Write step" table gives. A validated dry run means DataDoe
    accepts the request. It does not ask Walmart: it does not check that the SKU exists
    or what its price is now.
19. **Only in the ready state, and only when the seller approves that table in so many
    words** ("apply", "yes, change these prices"): `actions_start` again with the same
    `details`, `dryRun: false` and a new `idempotencyKey` (for example
    `buybox:<uuid>`). A changed list, a new read of the data, or a changed setting means
    a new dry run and a new approval. Several Actions are covered by one approval of the
    one table; send them one after another, each with its own key, and when one ends in
    `ERROR`, stop and report before sending the next.
20. Poll `actions_get` about every 30 seconds until the status is `COMPLETED`,
    `PARTIALLY_COMPLETED` or `ERROR`. Walmart usually processes a price feed within 15
    minutes. After 20 minutes without an end, stop polling, give the `actionId` and say
    the result can be read later. Report every SKU from `result.success[]` and
    `result.error[]` (see "Write step"). Then say when the result can be seen: the new
    price shows in `walmart_listings` after the next catalog read, and the Buy Box report
    is read once a day. Do not say the Buy Box is back.

## Write step: what the tools return, and what the skill prints

The write works only when Walmart Actions are on for the organization, the Action type is
on, the account is Read and write, and the seller granted DataDoe full access to prices.
Tell the cases apart from the answers. An error arrives as text that starts with `Tool
failed: toolName=...`. There are three states:

- **Ready** - the live call can run after the approval.
- **Preview only** - the dry run validates, the live call would be rejected.
- **Read-only** - no dry run is possible or useful. Do not call `actions_start`, or
  stop after the answer that says so.

| What comes back | State | Header | Last line |
| --- | --- | --- | --- |
| `actions_details_schema_get` answers with `data: null` and a summary that the feature is in private beta | read-only | PROPOSED PRICES - read-only: Walmart Actions are not available for this organization | the Seller Center lines |
| `data.accessAllowed: false`, or the error "Your roles do not allow this Action." | read-only | PROPOSED PRICES - read-only: your role cannot start this Action | the Seller Center lines |
| `data.enabled: false` | preview only | BEFORE AND AFTER - dry run validated, cannot send: the Action type is off | "An Organization owner turns it on in the DataDoe app under Settings > Actions. Then ask for a new dry run." Then the Seller Center lines |
| the dry run is `VALIDATED` with a `warnings` entry that the access level of the account is Read only | preview only | BEFORE AND AFTER - dry run validated, cannot send: the account is Read only | the warning as written (it names the page where the access level is changed, or says why it cannot be changed there). "That is your decision. After a change ask for a new dry run." Then the Seller Center lines |
| the error "This Walmart account has not granted DataDoe full access to Walmart price ..." | read-only | PROPOSED PRICES - read-only: DataDoe has no write access to prices on this Walmart account | "Reconnect the Walmart account in DataDoe with full access to price." Then the Seller Center lines |
| the error "Walmart seller must be reconnected before Actions can run." | read-only | PROPOSED PRICES - read-only: the Walmart account must be reconnected | the Seller Center lines |
| the error "This Action is disabled for the selected Seller or Vendor." | read-only | PROPOSED PRICES - read-only: Actions are off for this account | the Seller Center lines |
| `validation.valid: false`, or an error that names a field of `prices` | - | - | fix the payload and run the dry run again. Each SKU once, a price above 0 in whole cents, no spaces around the SKU |
| `VALIDATED`, no warning, and the schema answered `data.enabled: true` | ready | BEFORE AND AFTER - dry run validated, ready to send | the cost line, then: Reply "apply" to change these prices on Walmart, or edit the list first. |

- The Seller Center lines: "Set each price in Walmart Seller Center: on the item's row in
  the item list, or with Walmart's bulk price update file for many SKUs."
- The cost line: a live Action spends AI Tokens. The description of `actions_start` gives
  the price (3 AI Tokens for an Action of up to 100 items when this was written). A dry
  run is free.
- The connection and the price access are checked before the access level. So a
  validated dry run has passed both, and an error from one of them hides a Read only
  warning: after a reconnect, run the dry run again.
- After the seller says a setting or the connection was changed, run the dry run again
  and send only when it comes back ready, and after a new approval.
- Never change an access level, an Action setting or a connection yourself to make the
  write possible.
- Seen on a live account: the schema answer with `enabled: true`, and the validated dry
  run with the Read only warning. The other rows are written from how DataDoe answers
  and were not triggered on a test account.

**After a live call.** `result` holds `walmartFeedId`, `walmartFeedStatus`,
`successCount`, `errorCount`, `success[]` (`sku`) and `error[]` (`sku`, `code`,
`message`). The code says what to do with a failed SKU:

- `WALMART_REJECTED` - Walmart refused it. Print Walmart's message. Sending the same
  price again fails again. Walmart accepts a price change only 24 hours after an item
  was created.
- `WALMART_RATE_LIMITED` - send it again later.
- `NOT_ATTEMPTED` - it was never sent. Safe to send again once the cause in `message`
  is fixed.
- `WALMART_OUTCOME_UNKNOWN` - Walmart did not report the outcome. The price may have
  changed: check it on Walmart before sending anything again.

**Safe retry.** One new `idempotencyKey` per live call. If the live call times out or
returns no answer, send exactly the same request with the same key: DataDoe returns the
first Action and does not send the prices twice. `ACTION_IDEMPOTENCY_CONFLICT` means
the key was used for a different request: stop and read the first Action with
`actions_get`. A deliberate second send needs a new dry run, a new approval and a new
key.

**Undo.** Keep the "price now" column. Putting a price back is the same Action with the
old price, after the same dry run and the same approval.

## Output format

Leave out a line, or a part of a line, that has no value.

```
Walmart Buy Box - {account} - Buy Box report read {YYYY-MM-DD HH:MM UTC}{ - STALE} · pricing insights {date} · item report read {YYYY-MM-DD HH:MM UTC} · sales {from} to {to} (latest day with data {d})
{N} offers: {I} published and in stock · {O} published, out of stock · {U} unpublished
Of the {I} that can win: {h} hold the Buy Box · {s} share it (win rate under 95%) · {l} lost it · {x} have no Buy Box row
Reading: {one or two sentences - how many of the lost and sharing offers are a price case, and where the money is}

LOST THE BUY BOX ({l}) - ranked by 30-day sales, then page views
  SKU     Product      Sales/30d  Views/30d  Win rate{ (read {date})}  Your total    Winner's total   Gap     Cause            Walmart suggests
  {sku}   {name}       ${g}       {v | -}    {w}%                      ${p} + ${s}   ${bp} + ${bs}    ${gap}  priced out       ${sp} ({driver})
  {sku}   {name}       ${g}       {v | -}    {w}%                      ${p} + ${s}   ${bp} + ${bs}    ${gap}  shipping price   {none | ${sp} ({driver})}
    Repricer: {strategy} ({rule}, {enabled | switched off}), allowed ${min}-${max}{ - lowest allowed price is above the Buy Box price} | none (Walmart status: {status})
    Stock: {u} units{, low stock}, shipped by {Walmart (WFS status {stock_status}) | the seller{, no WFS stock since {date}}} · Buy Box eligible: {value}
    Trend ({m} snapshot days): win rate {w1}% on {d1} -> {w2}% on {d2} · Buy Box price under yours on {n} days, since {at least }{d}{, not on the latest day} · your price changed {k} times

SHARING THE BUY BOX ({s}) - holds it now, win rate under 95%. Not a price case: the Buy Box price is your own price
  SKU     Product      Sales/30d  Views/30d  Win rate{ (read {date})}   Price    Managed by                 Note
  {sku}   {name}       ${g}       {v | -}    {w}%                       ${p}     {strategy | no repricer}   {back in stock since {date}: the win rate covers days without stock{; Buy Box price was ${b} on {date}} | around 95%: {w1}% on {d1}, {w2}% on {d2}}
    {the Repricer, Stock and Trend lines as above}

OUT OF STOCK, SOLD IN THE LAST 30 DAYS ({k} of {O}) - stock is the fix, not price
  SKU     Product      Sales/30d  Last sale   Stock                                                             Note
  {sku}   {name}       ${g}       {date}      0 units{, {n} inbound}{, WFS stock out since {date}}{, sold from the seller's own stock until {date}}   {win rate {w}% is from before it ran out}{ · priced ${gap} above the Buy Box price Walmart last recorded{ - a Walmart-funded price cut is active, so that price may be the offer's own}}
  + {r} more out-of-stock offers with no sales in the window (the report does not check whether they ever had stock)
UNPUBLISHED: {U} offers ({a} archived, {r} retired, {o} other){ - {n} sold in the window: {sku} ${g}}. No Buy Box while unpublished.
NO BUY BOX ROW: {x} published in-stock offers are not in Walmart's Buy Box report: {sku} (pricing insights: price ${p}, Buy Box ${b}, win rate {w}%)
REPRICER: {n} SKUs are assigned to the switched-off strategy {name}; the data does not say which

PROPOSED PRICES ({p} of {m} priced-out offers) - {not sent: no dry run yet | read-only: {reason}}
  SKU     Product      Price now  Proposed  Change   Winner's total  Floor (source)                                         Sales/30d  Walmart suggests
  {sku}   {name}       ${old}     ${new}    -${d}    ${t}            ${f} ({your floor | cost + {r}% fee{, assumed}})         ${g}       ${sp} ({driver})
    {Equal to the linked Amazon listing {asin}: ${a}, fetched {date}}
  Left out: {sku} - {every reason that holds: managed by repricer {strategy} | promotion running | Walmart-funded price cut active | price changed since the report (${old} -> ${now}) | large gap ({pct}%) | under the linked Amazon listing {asin} (${a}, fetched {date}): is it yours? | Buy Box total ${t} is under your floor ${f} | needs your floor (winner's total ${t}; the other checks passed)}
  Matching the total removes the price gap. It does not promise the Buy Box, and no sales estimate is given.
  {Tell me which rows to change: all, or the SKUs. I run a dry run and show a before-and-after table before anything is sent. | the last line from "Write step"}

BEFORE AND AFTER - dry run validated, {ready to send | cannot send: {reason}}   (only after step 17)
  SKU     Product      Price now  New price  Change
  {sku}   {name}       ${old}     ${new}     -${d}
  Dry run: VALIDATED, {k} prices, no Action created. It checks the request inside DataDoe; it does not ask Walmart.
  {Warning: {the warning as written}}
  {the last line from "Write step"}

AFTER THE CHANGE (only after a live call)
  Feed {walmartFeedId}: {successCount} changed, {errorCount} failed
  {sku}: ${old} -> ${new} changed | {code}: {message}
  Check again after the next daily Buy Box read.
```

**The short form, when nothing is lost or shared.** The third line reads "No offer is
losing the Buy Box: all {h} offers in Walmart's Buy Box report hold it{ · {x} published
in-stock offers have no Buy Box row}". The "Reading" line says where the money is: the
out-of-stock list, or nothing. The LOST, SHARING, PROPOSED PRICES and BEFORE AND AFTER
blocks are left out. The out-of-stock block stays. When some win rates were read on an
earlier day, add "{n} of the {h} win rates were read on {date}".

## Worked example (illustrative)

A seller has 40 Walmart offers: 22 published and in stock, 12 out of stock, 6
unpublished. The Buy Box report was read this morning, the item report yesterday. Of
the 22, 18 hold the Buy Box, 3 share it and 1 lost it. The lost one sold $640 in 30 days
on 410 page views: its total is $31.49 + $0 against the winner's $29.99 + $0, a gap of
$1.50, with a win rate of 4%. That is priced out. It has no repricer strategy, no
promotion and no Walmart-funded price cut, the catalog shows the same $31.49, and the
target of $29.99 is 5% under it. The item report links an Amazon listing at $29.99,
fetched yesterday: equal to the target, so it is a note and no question. A cost is
stored at $17.00, and with the assumed 15% fee and no fulfilment cost the floor is
$17.00 / 0.85 = $20.00, printed with both assumptions. The target is above it, so
$29.99 is proposed. Walmart's own suggestion is $29.99 with the driver
`COMPETITOR_PRICE`: the same number, printed next to it. Two of the three sharing offers
are at the Buy Box price with win rates of 44 and 58, and the item report shows a
strategy on the Buy Box price for both: the report names the strategy and its limits
and proposes nothing. The third reads a win rate of 2%, and the trend shows 0 units two
days ago: it is back in stock, not sharing. The largest number in the report is not in
those tables: an offer that sold $9,800 in 30 days shows a win rate of 31%, but it has
been out of stock for nine days with nothing inbound, so it heads the out-of-stock list,
and its price, $1.00 above the last Buy Box price, is a note for when it is back. The
schema answer shows the Action type enabled, so the report ends by asking which rows to
change. The seller says "all" and gives $3.40 a unit for fulfilment: the floor becomes
($17.00 + $3.40) / 0.85 = $24.00, still under the target. The dry run of the one price
comes back `VALIDATED` with a warning that the account is Read only. The skill prints
BEFORE AND AFTER with "cannot send: the account is Read only", the warning as written
and the Seller Center lines, and stops. Nothing was sent.

## Quality self-check

- Did I split the catalog into published and in stock, out of stock and unpublished
  before reading any win rate?
- Did I take the state from the Buy Box report (`Y` / `N`) and use the win rate only to
  tell sharing from holding?
- Did I check the trend before calling a `Y` row with a low win rate "sharing", and name
  the ones that are back in stock?
- Did I compare totals, item price plus shipping, count an empty shipping price as 0,
  and read an empty Buy Box price as "no Buy Box price", not as 0?
- Did I write "the Buy Box winner" and never name or guess who it is?
- Did I rank by 30-day net sales and then page views, not by win rate and not by
  `traffic`?
- Did I sum `gmv_value` without a filter, take the last sale from the filtered export,
  and print `-` for page views with no row?
- Did I take the units of a lost or sharing offer from `inventory_count`, not from the
  WFS row, and say who ships it?
- Did I read the repricer from the item report's `extra_columns`, not from pricing
  insights, and leave managed SKUs out of the proposal?
- Did I print the read time of the item report?
- Did I decide "cost present" on `cogs_present`, not on a `cogs_total_value` of 0?
- Is every proposed price at or above the floor, and did I print where the floor came
  from and every rate or cost I assumed?
- Did I aim the proposal at the winner's total, and print Walmart's suggested price as
  information only?
- Did I check all seven reasons for every priced-out offer and print each one that
  holds?
- Did I print the linked Amazon listing with its fetch date, and ask before proposing a
  price under it?
- Did I propose nothing for an offer that is out of stock, unpublished or without a Buy
  Box row?
- Did I read the schema answer before the first report, so that it never invites an
  "apply" before a dry run?
- Did I print the state of the write step (ready, preview only, read-only) with the
  header and last line of its row, and change no setting to make the write possible?
- Was the live call sent only in the ready state, after an approval of the
  BEFORE AND AFTER table, with a new `idempotencyKey`?
- Did I say what the live call costs before the approval?
- Did I avoid any estimate of sales gained and any promise that the Buy Box comes back?
- Does the "nothing is lost" path print its own first lines and the out-of-stock offers?

## Common mistakes

- Reading a low win rate as a price problem on an offer that is out of stock, or that
  came back in stock yesterday.
- Calling an offer lost because its win rate is low while the report reads `Y`.
- Cutting the price of an offer at a matched price. Its Buy Box price is its own price.
- Comparing item prices only, when the winner ships for free and you do not.
- Using `competitor_price_value`, `is_price_competitive` or `price_competitive_score`
  as the Buy Box verdict. They describe another website.
- Proposing Walmart's suggested price as the fix. It was under the price of offers that
  already held the Buy Box.
- Looking for the repricer in `walmart_pricing_insights`. Its columns were empty where
  the item report showed a strategy.
- Reading `Price Adjusted By CAP` as a repricer strategy.
- Sending a manual price for a SKU a strategy manages. The strategy changes it again.
- Printing the WFS units under an offer the seller ships himself: "0 units" next to an
  offer that is in stock.
- Reading the WFS `out_of_stock_date` as the day the offer stopped selling.
- Filtering sales to `gmv_value > 0`. A day's row is already net of its refunds and
  cancellations, so the filter drops whole days and turns three sales and three
  cancellations into three sales.
- Treating `cogs_total_value = 0` as a cost of zero, and proposing any price above it.
- Taking a referral fee rate from `commission_value` in the sales data.
- Ranking by the `traffic` band, or listing every out-of-stock offer above the ones that
  can win.
- Saying who the winner is, or that a competitor undercut the seller.
- Stopping at the first reason an offer is left out. The seller then gives a floor and
  learns about the large gap afterwards.
- Printing 'Reply "apply"' under a table no dry run has checked, or taking an "apply"
  given there as the approval.
- Reading a validated dry run as Walmart's agreement. It checks the request inside
  DataDoe only.
- Switching the account to Read and write, or turning the Action type on, to finish the
  job. Both are the seller's settings.
- Promising the Buy Box, or estimating the sales a lower price brings.
- Adding a `promotion` to the Action. That starts a Reduced or Clearance price.

## Notes

- Write skill. It reads first and changes a price only through `WALMART_PRICES_UPDATE`,
  after a dry run and an explicit approval. Without Walmart Actions it is a read-only
  report with the prices to set by hand.
- Walmart US only. The win rate, the suggested price and the competitor price are
  Walmart's own figures, shown as Walmart writes them. The thresholds (95 for sharing,
  15% for a large gap, 48 hours for a stale read, 10 units for low stock) and the floor
  formula are this skill's rules.
- The price it proposes is the regular price. Promotions, Walmart-funded incentives,
  shipping templates, repricer strategies and restocking are outside this skill: the
  report names each and stops there.
- A run reads about ten exports, and each one spends AI Tokens, as a live Action does. A
  dry run is free.
- A DataDoe skill, built on DataDoe `walmart_buybox` (who holds the Buy Box and at what
  total), `walmart_pricing_insights` (win rate, stock and Walmart's suggested price),
  `walmart_listings` (status, stock flag, cost), `walmart_item_report` (repricer,
  competitor link), `walmart_repricer_strategies`, `walmart_item_performance` (sales and
  page views), `walmart_wfs_inventory` (WFS stock) and the `WALMART_PRICES_UPDATE`
  Action.
