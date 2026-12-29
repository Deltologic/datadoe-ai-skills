---
name: walmart-listing-quality-booster
description: >-
  Find the Walmart listings whose Listing Quality score is holding back sales and what
  to fix on each one - content, reviews, price, shipping or stock - from Walmart's own
  0-100 score, its issues and its suggested actions. Splits the offers that can sell
  today from the ones that cannot, puts the offers that just ran out with sales at the
  top of the restock list and rolls the never-launched ones into one line (they drag
  the account score but put no sales at risk), ranks the live offers by 30-day GMV,
  reads the content issues per attribute and drafts the title and description fixes.
  Live from DataDoe, read-only, Walmart US. Use for "listing quality", "listing quality
  score", "LQ score", "why is my Walmart score low", "Walmart content score", "improve
  my Walmart listings", "why don't my Walmart items sell", or "Walmart listing audit".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Listing Quality Score Booster
  access: read
  category: Listings & Content
  interface: mcp
  output: report
---

# Walmart Listing Quality Score Booster

Walmart grades every offer from 0 to 100 (Listing Quality) and says, per offer, which
part is weak - content, ratings and reviews, price, shipping, or being published and in
stock - and what it suggests you do. This skill reads that grade for the whole catalog,
separates the offers that can sell today from the ones that cannot, ranks the live ones
by the sales they carry, opens the content score attribute by attribute, and drafts the
fixes. Live from DataDoe, runs in chat, read-only: it changes nothing on Walmart.

## When to use this

- Your Walmart Listing Quality score is low and you do not know which part causes it.
- Weekly "which listings should I fix first" pass over the catalog.
- After a bulk item setup or a content update, to see what Walmart still flags.
- Before spending on Walmart Connect ads for an item (Walmart flags low listing quality
  on advertised items).
- Trigger phrases: "listing quality", "listing quality score", "LQ score", "why is my
  Walmart score low", "Walmart content score", "improve my Walmart listings", "why
  don't my Walmart items sell", "Walmart listing audit".

## The framework. Split first, weigh second, then fix

1. **Split the catalog: can the offer sell today?** An offer is **live** when
   `latest_inventory_status = INSTOCK` and Walmart reports no publish or stock issue
   (`published_instock_issue = No Issue`). Everything else is **not live**. Do this
   before anything else, because the two groups need different fixes: for a not-live
   offer `published_in_stock_score` is 0 and no title rewrite makes it sell. Its fix is
   stock or publishing. Then split the not-live offers by their sales, because they are
   not one group:
   - **Just went dark** - `gmv_30_days_value` is above 0: the offer sold in the last 30
     days and stopped. These are sales being lost now, and they head the restock list.
     They can still carry price and shipping scores.
   - **Sold earlier** - no sales in the last 30 days, sales in the last 180 days.
   - **Never sold** - no sales in 180 days. Their price and shipping scores are usually
     empty (`extra_columns` carries `PRICE_COMPETITIVENESS_SCORE` and `SHIPPING_SCORE` =
     `N/A`, and their impacts read `ZERO`). They lower the account score and put no
     sales at risk.

   On one account more than nine in ten offers were out of stock and had never sold: the
   account scored under 40 while its few live offers scored around 70 to 80. On another
   account an offer that had just run out was among the best sellers of the last 30
   days.
2. **Never read the account score as a content grade.** `walmart_listing_quality_score`
   is one row for the account. On two accounts `listing_quality` equalled the plain
   average of the offer scores, or came within a tenth of a point of it, and
   `transactability_score` was the share of offers that were published and in stock, in
   percent. One of them had a `content_score` above 90 and an account score under 40:
   the account number mostly counted offers that could not sell. Say which part drags
   the account score, with the offer counts behind it.
3. **Impact is the weight, not the problem.** Each part carries a `*_score_impact`
   label in `extra_columns` (`HIGH`, `MEDIUM`, `LOW`, `ZERO`): how much that part counts
   for this offer. It is not a defect flag - `published_instock_score_impact` was `HIGH`
   on every offer, including the ones with `No Issue`. A part **needs work** only when
   the test in the table below says so. Inside one offer, order the parts that need work
   by how much there is to gain: the points missing (100 minus the score) times the
   weight, counting `HIGH` as 3, `MEDIUM` as 2, `LOW` as 1 and `ZERO` as 0. This is this
   skill's rule of thumb, not Walmart's formula: Walmart gives the labels, not numbers.
   It keeps a part at 94 with a `HIGH` weight from going ahead of a part at 0 with a
   `MEDIUM` weight.
4. **Rank offers by money, never by score.** Live offers: `gmv_30_days_value`
   descending, then `pageviews_30_days`. A low score on an offer nobody visits comes
   after a middling score on the best seller. Not-live offers: first the ones that just
   went dark, by `gmv_30_days_value`; then the ones that sold earlier, by their sales of
   the last 180 days, net of the refunds and cancellations booked in those days
   (`walmart_item_performance`); the ones that never sold are one roll-up line, not a
   list.
5. **Content: read the attribute scores, not the counters.** The per-attribute detail is
   in `walmart_item_listing_quality.score_details`. The row-level `content_issue_count`
   is not a substitute: on one account it was 0 on every row while every row carried
   issues inside `score_details`. Sort an offer's attributes by `score`, lowest first.
   A flag that sits on more than half of the catalog is a **catalog pattern**
   (`TITLE_FORMULA_VIOLATION` sat on more than nine in ten offers there, including ones
   with a content score of 96): report it once with its count, and per offer list it
   after the flags specific to that offer. Count offers, not entries: the same code can
   sit twice on one attribute, with different messages. A catalog pattern changes where
   a flag is reported, not whether it is worth fixing. **Check a flag against the
   current value before fixing it**: `attributeValue` is the text Walmart holds now, and
   a flag can outlive the edit that cleared it - one offer carried `TOO_LONG` (over 150
   characters) on a title of under 70 characters. Length, repeated words, capitalization
   and the words named in a spelling flag can all be checked from `attributeValue`; a
   flag the current value does not show is reported as "not reproduced on the current
   value", with nothing to change. `NOT_VALID` with no `attributeValue` means the
   attribute is empty, not wrong.
6. **Price: report the gap, do not cut the price here.** Walmart compares your price
   plus shipping with one named competitor (`competitor_name`, often `Amazon`). The
   score does not follow from the gap alone: on one account every offer priced exactly
   at the competitor's price scored 0, on another most offers at the same price scored
   100 and an offer priced above the competitor scored 0. So do not call a price
   competitive or not from the gap. Show your price, the competitor's, the gap and
   Walmart's score. `score_details.offer.price.asin` is the Amazon ASIN Walmart compares
   with: when the seller also sells on Amazon it can be their own listing, and then the
   fix is a pricing decision across both channels, not a Walmart price cut. Whether a
   lower price still leaves a margin is outside this skill.
7. **No invented uplift.** Walmart gives no sales estimate for a score change, so this
   skill gives none either. It says what Walmart flags, how much weight Walmart puts on
   it, and how much the offer sells today.

**When a part needs work**

Round a score to a whole number before testing it: a 99.97 is a full score.

| Part | Score column | Needs work when | Walmart's reason and action |
| --- | --- | --- | --- |
| Content and discoverability | `content_quality_score` | the score is below 100; which attribute and why comes from `score_details` (step 8) | `score_details.contentAndDiscoverability.issues[]` |
| Ratings and reviews | `ratings_reviews_score` | `ratings_suggested_action` is not `None` | `ratings_issue`, `ratings_suggested_action` |
| Price | `price_competitiveness_score` | the score is below 100 (empty = not scored) | prices, `competitor_name`, the gap |
| Shipping | `shipping_score` | `shipping_issue` is not `No Issue` | `shipping_issue`, `shipping_issue_suggested_action` |
| Published and in stock | `published_in_stock_score` | `published_instock_issue` is not `No Issue` | `published_instock_issue`, `publish_instock_suggested_action` |
| Post-purchase | `post_purchase_issues` | the count is above 0 | the orders are in Walmart's seller performance data, not here |

An issue text can be present with nothing to do: an offer with dozens of ratings and a
`ratings_reviews_score` above 90 still read `ratings_issue = Insufficient reviews`, with
`ratings_suggested_action = None`. Follow the action column, not the issue text.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD. The account must be a Walmart seller
  (`accountType = WALMART_SELLER` in `sellers_and_vendors_list`); Walmart tables are
  available when Walmart data access is enabled for the organization. An export reads
  Walmart accounts or Amazon accounts, never both in one request.
- **Export rules:** every `exports_create` call needs `columns`, `limit` and
  `outputType`. In an aggregated export `columns` holds the groupBy fields and the
  aliases of the aggregations; for a one-row result use JSON and `limit 1`. Look each
  table up with `exports_sources_get` (`exports_source_get` lists the columns when a
  name is rejected). An export can come back `PENDING`: poll `exports_get` until it is
  `COMPLETED`, do not resend. Read a one-row result with `exports_raw_download` and a
  row export with `exports_raw_url_get`, into a file.
- Data sources (resolve each by table name with `exports_sources_get`):
  - `walmart_listing_quality_report` - the core source. One row per offer and snapshot
    day (`date`; `requiresDatePeriod: true`). Scores: `listing_quality_score`,
    `content_quality_score`, `ratings_reviews_score`, `price_competitiveness_score`,
    `shipping_score`, `published_in_stock_score`. Money and traffic for the last 30 days:
    `gmv_30_days_value`, `orders_30_days`, `pageviews_30_days`, `conversion_rate_30_days`
    (a fraction: 0.07 is 7%). Price: `walmart_price_value`, `walmart_shipping_price_value`,
    `competitor_price_value`, `competitor_shipping_price_value`, `competitor_name`.
    Also `sku`, `item_id`, `product_name`, `rating_value`, `rating_count`,
    `latest_inventory_status` (`INSTOCK` / `OUTOFSTOCK`), `issue_priority` (Walmart's own
    `HIGH` / `MEDIUM` / `LOW`), `post_purchase_issues`, `score_update_timestamp`, and
    the text flags `customer_favorite`, `wfs_flag`, `fast_and_free_shipping`
    (`TRUE` / `FALSE` / `N/A` as text, not booleans).
    `extra_columns` arrives as a **JSON string** - parse it. Every value in it is a
    string, the day counts included (`"7"`). Keys seen:
    `content_quality_score_impact`, `rating_review_score_impact`,
    `price_competitiveness_score_impact`, `shipping_score_impact`,
    `published_instock_score_impact`, `ratings_issue`, `ratings_suggested_action`,
    `shipping_issue`, `shipping_issue_suggested_action`, `published_instock_issue`,
    `publish_instock_suggested_action`, `days_instock_last_7days`,
    `days_published_last_7days`, `manual_shipping_template`,
    `PRICE_COMPETITIVENESS_SCORE` and `SHIPPING_SCORE` (present with `N/A` when the part
    is not scored) and `seller_id` (Walmart's own id, not a DataDoe id). Walmart adds
    headers to this file without notice, so read keys you find and do not fail on a
    missing one.
    **Snapshot days are irregular**: on one account the last two weeks held only five
    snapshot days, with gaps of up to five days, and history started with the
    connection. Always find the latest `date` first; never assume yesterday exists.
  - `walmart_item_listing_quality` - the per-attribute detail. One row per SKU and day
    it was read (`requiresDatePeriod: true`); it can be a day or two ahead of the report.
    Use `sku`, `product_type` and `score_details` (a **JSON string**) only:
    - `contentAndDiscoverability.issues[]` - one entry per scored attribute:
      `attributeName` (`product_name`, `product_short_description`,
      `product_long_description`, `images`, and product-type attributes),
      `attributeValue` (the current value; for `images` the number of images; absent
      when the attribute is empty), `score` (0-100) and a nested `issues[]` of
      `{title, value}` - `title` is Walmart's code, `value` its message. The same code
      can appear twice on one attribute, and the wording of a message can differ between
      offers. Codes seen: `TITLE_FORMULA_VIOLATION`, `TOO_LONG`,
      `NOT_CAPITALIZED_PROPERLY`, `MISSING_KEY_ATTRIBUTES`, `IS_KEYWORDS_STUFFED`,
      `IS_PRODUCT_TYPES_STUFFED`, `IS_NUMBERS_STUFFED` (title); `WRITTEN_POORLY`,
      `CONTAINS_SPELLING_ERRORS`, `MISSING_KEYWORDS` (descriptions); `NOT_VALID`
      (a product-type attribute, with the valid values in the message).
    - `offer.price` - `price` and `competitorPrice` (objects: `{amount, currency}`),
      `competitorShipping` and `walmartShipping` (numbers), `score`, and `asin` (the
      Amazon ASIN Walmart compares with; present on about half the rows). `score` and
      `competitorShipping` can be null on not-live rows.
    - `ratingReviews` - `maxRating`, `ratingCount`.
    Do **not** take scores or money from this table: on one account `quality_score` and
    `quality_score_values` were empty on every row, `gmv_30_days_value` was 0 for an
    offer the report showed with sales, and `content_issue_count` was 0 everywhere.
    `isEditable` was `false` wherever it appeared - it does not mean the attribute
    cannot be fixed; ignore it. Rows are heavy (about 7 KB each): download them to a
    file and parse - never dump the JSON into context. JSON columns cannot be filtered
    server-side; filter on `sku`.
  - `walmart_listing_quality_score` - one row for the account, current state, no date:
    `listing_quality`, `content_score`, `rating_review_score`,
    `competitive_price_score` (can be empty), `shipping_score`, `offer_score`,
    `transactability_score`, `defect_ratio`, `item_defect_count`.
  - `walmart_item_performance` - one row per SKU and day (`requiresDatePeriod: true`;
    `sku`, `date`, `gmv_value`). Used only for the not-live offers: what each sold in
    the last 180 days and when it last sold. `gmv_value` is that day's sales minus the
    refunds and cancellations booked that day, so it can be zero or negative: sum it
    without a filter. Filter to `gmv_value > 0` only to find the last day with a sale:
    a SKU with no such row sold nothing in the window.
  - `walmart_wfs_inventory` (when any offer has `wfs_flag = TRUE`) - one row per SKU,
    current state, no date: `available_units`, `inbound_units`, `stock_status`
    (`In Stock`, `At Risk`, `Out of Stock`, `New To WFS`, `Long Term Out of Stock`
    seen), `days_of_supply`, `out_of_stock_date`. Empty for sellers without WFS. It is
    read several times a day, so it can be newer than the report snapshot.
- Export caps: 5,000 rows per CSV export, 1,000 per JSON. One snapshot day of the
  report is one row per offer, so a catalog above 5,000 offers is paged with `skip`
  (`orderByColumn sku`).
- A source with `enabled: false` was switched off by the user: say which table is off
  and what the report loses without it; do not render zeros.

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> pick the Walmart seller (`accountType =
   WALMART_SELLER`). No Walmart account: say so and stop - this skill does not run on an
   Amazon account. Several Walmart sellers: ask which one; the report covers one seller.
   `needsReauthorization: true` on `walmartSellerConnection` means the data stopped
   updating: say it before any number.
2. `exports_sources_get` -> resolve the tables above by table name and check `enabled`.
3. **Find the snapshot.** `exports_create` on `walmart_listing_quality_report`, `from` =
   30 days ago, `to` = today, aggregations `max(date)` as `last_day`, `min(date)` as
   `first_day` and `countDistinct(date)` as `snapshot_days`, no `groupBy`, the three
   aliases as `columns`, JSON, `limit 1`. Use `last_day` as the snapshot day and print
   its age. Older than 3 days: lead with
   "snapshot is {n} days old". No rows: the report has not been read yet for this
   account - say so and stop.
4. **Account line.** `exports_create` on `walmart_listing_quality_score` (no dates), the
   nine columns listed in Configuration, JSON, `limit 1`.
5. **Pull the snapshot.** `exports_create` on `walmart_listing_quality_report`, `from` =
   `to` = the snapshot day, CSV, `limit 5000`, `orderByColumn sku`, every column listed
   for this table in Configuration plus `extra_columns`. Parse
   `extra_columns` per row. One row per offer: if a SKU appears twice, keep the row with
   the later `score_update_timestamp` and say how many were dropped.
6. **Split** every offer into live / not live (framework rule 1). For not-live offers
   keep Walmart's reason and action (`published_instock_issue`,
   `publish_instock_suggested_action`) and read the last seven days: 0 to 6 in
   `days_published_last_7days` points at an unpublished item; 7 published days with 0
   in `days_instock_last_7days` at an offer out of stock all week; 7 published days
   with 1 to 6 in-stock days at one that ran out during the week. In the header the
   first reading counts as unpublished and the other two as out of stock. An item that
   has been unpublished for longer is not in the report at all: on one account the
   report held exactly the published offers of the catalog.
7. **Live offers.** Rank by `gmv_30_days_value`, then `pageviews_30_days`. For each,
   apply the needs-work table and order the parts that need work by points missing
   times weight (rule 3). Compute the price gap as (`walmart_price_value` +
   `walmart_shipping_price_value`) - (`competitor_price_value` +
   `competitor_shipping_price_value`); no competitor price means Walmart found no
   match - print "no competitor matched", not a gap of 0. A live offer whose content
   needs work but whose attribute detail is not pulled in step 8 reads "content
   {score} - attribute detail not pulled".
8. **Content detail.** First find the latest day of `walmart_item_listing_quality` the
   same way as in step 3. Then `exports_create` with `from` = `to` = that day, columns
   `sku`, `product_type`, `score_details`, CSV, and `filters: sku in` a comma-separated
   list (chunks of 100 SKUs, one export per chunk). Which SKUs: **all of them when the
   catalog has 200 offers or fewer** - then every live offer has its detail and the
   catalog patterns are counted over the whole catalog. Above 200 offers pull the top
   live offers only (default 10, the user may ask for up to 50) and count the patterns
   over those. A SKU missing on the latest day is read from the day before; say so.
   Download with `exports_raw_url_get` to a file and parse (CSV and JSON exports both
   carry `score_details` as a JSON string). Per offer list the attributes with a score
   below 100, lowest first, with each nested issue's code and message, and read
   `offer.price.asin`. Check every checkable flag against `attributeValue` (rule 5) and
   mark the ones the current value does not show. Take the text to rewrite from
   `attributeValue`, not from memory. Then, per code and attribute, count the offers
   that carry it - an offer counts once, however many entries it has - and always say
   which set the counts cover.
9. **Stock check** (when any offer has `wfs_flag = TRUE`). `exports_create` on
   `walmart_wfs_inventory`, columns `sku`, `available_units`, `inbound_units`,
   `stock_status`, `days_of_supply`, `out_of_stock_date`, CSV, `limit 5000`. For a live
   offer:
   - `stock_status` `At Risk` with units left: a stock warning with the units and the
     30-day GMV.
   - 0 units, an `out_of_stock_date` more than 7 days before the snapshot day, and
     `days_instock_last_7days` = 7 in the snapshot: no warning. Walmart counts the offer
     in stock without WFS units - on one account two such offers kept selling for weeks
     after WFS ran out. Print "WFS empty since {date}, still in stock on Walmart".
   - 0 units otherwise: a stock warning, "WFS shows no units". The report snapshot can
     be older than the stock read, so an offer can still read in stock in the snapshot
     while WFS already shows no units.

   For a not-live offer the Stock column reads "{u} units at WFS" when `available_units`
   is above 0 (one offer read out of stock in the report with a unit at WFS), otherwise
   "inbound: {n} units" when `inbound_units` is above 0, otherwise 0.
10. **Not-live offers.** Two exports on `walmart_item_performance`, `from` = 180 days
    ago, `to` = yesterday, `groupBy [sku]`, CSV, `limit 5000`:
    - without a filter: `sum(gmv_value)` as `net_180d` - the offer's net sales, after
      the refunds and cancellations booked in the window;
    - with the filter `gmv_value > 0`: `max(date)` as `last_sale` - the last day with a
      sale. Without the filter the latest row can be a refund, a cancellation or a day
      with no sale.

    Do not take the sales from the filtered export: a day's row is already net, so the
    filter drops every day on which refunds outweighed sales and overstates what the
    offer sold. Join both on `sku` and group the not-live offers (rule 1):
    - **Just went dark** = `gmv_30_days_value` above 0 in the snapshot. Rank by it.
      These come first. That column is Walmart's own figure, not the net sales of those
      days in `walmart_item_performance`: one offer showed a three-figure amount there
      while its sales and cancellations of the same days netted to zero. Print it as
      Walmart's figure and do not set it against the 180-day net sales.
    - **Sold earlier** = not in the first group, with a row in the filtered export. List
      them by 180-day net sales with the last sale date. Net sales of 0 or below mean
      everything the offer sold came back: keep the figure and list the offer last.
    - **Never sold** = in neither group above: report the count once, with their common
      WFS `stock_status` when there is one (on one account nearly all of them were
      `New To WFS` with 0 units - set up but never launched). Name the never-sold offers
      that have `inbound_units` above 0: they are being launched, and their content is
      worth fixing before the stock lands.

    A SKU with a row in the filtered export and no row in the snapshot is not in
    Walmart's report (step 6). Do not drop it: on one account such a SKU had sold more
    in the window than any not-live offer of the report. List these SKUs in one line,
    "Not in Walmart's report", highest net sales first, each with its net sales and
    last sale date. They are most likely unpublished and have no score to fix.
11. **Trend** (when step 3 found more than one snapshot day). Pull `sku`,
    `listing_quality_score` and the five part scores for the earliest snapshot day in
    the 30-day window. Report the average then and now, and the offers whose score
    moved 5 points or more, with the part that changed. One snapshot day: print "no
    earlier snapshot yet".
12. **Draft the fixes** for the top 5 live offers by GMV whose attribute detail was
    pulled. For each, draft every title or description field that carries a flag the
    current value still shows or that cannot be checked from the value - a catalog
    pattern counts too. Follow the copy rules below. One exception: when the only flag
    on a title is `TITLE_FORMULA_VIOLATION` and you do not have the formula, print
    "title unchanged - formula not checked" instead of a draft. Keep every fact from
    the current `attributeValue`; never add a claim, a size or a material that is not
    there. When two attributes of one offer state different facts (the title says 90
    pieces, a description 120), do not pick one: keep each field's own value in its
    draft, mark it, and ask the seller which is right.
13. **Report** in the output format.

## Copy rules for the drafts (only what Walmart's own messages state)

The rules below are the ones Walmart's issue messages spell out. Apply the ones flagged
on the offer; do not invent others.

- **Title length** - `TOO_LONG`: at most 150 characters. Print the draft's length.
- **Title capitalization** - `NOT_CAPITALIZED_PROPERLY`: each word starts with an upper
  case letter followed by lower case; articles such as "the" are lower case. The message
  names the words.
- **Title stuffing** - `IS_KEYWORDS_STUFFED`: no word repeated more than twice.
  `IS_PRODUCT_TYPES_STUFFED`: one product type, not several. `IS_NUMBERS_STUFFED`: do not
  list numbers more than twice in a row.
- **Title key attributes** - `MISSING_KEY_ATTRIBUTES`: the message lists the missing
  attributes; add the ones the product has.
- **Title formula** - `TITLE_FORMULA_VIOLATION`: the title should carry the attributes,
  in the order, of the formula in Walmart's Style Guide for the product type. The
  formula itself is **not in the data**. Ask the user for it (or the style guide page of
  `product_type`); without it mark the draft "formula not checked" and do not claim the
  flag is cleared.
- **Descriptions** - `WRITTEN_POORLY`: shorter words and shorter sentences.
  `MISSING_KEYWORDS`: the message names the missing keyword (for example the brand) and
  the field to add it to - Walmart calls the long description "Key Features" and the
  short description "Site Description". `CONTAINS_SPELLING_ERRORS`: the message names the
  words. First check that each word is still in the current value; a word that is not
  there is "not reproduced". A brand, material or place name can be flagged wrongly, so
  list the words that are there and ask before changing them.
- **Attribute values** - `NOT_VALID`: the message lists the valid values. Propose the
  one that fits the product; when none clearly fits, list them and ask. With no
  `attributeValue` the attribute is empty: say "not set" and propose a value the same
  way.
- **Images** - the `images` attribute carries the image count and a score, with no
  message. Report both. Walmart states no target count here, so do not name one.

## Output format

```
Walmart Listing Quality - {account} - snapshot {date} ({n} days old) · attribute detail read {date2}
Account score {S}/100 · content {c} · ratings and reviews {r} · price {p | no account score} · shipping {sh} · transactability {t}
{N} offers: {L} can sell today (score {min}-{max}) · {D} cannot ({d1} out of stock, {d2} unpublished): {k} sold in the last 30 days, {s} sold earlier, {z} never sold
Reading: {what drags the account score, with the offer counts behind it}

LIVE OFFERS - ranked by 30-day GMV
  SKU      Product          Score  GMV/30d  Views/30d  Conv   Fix first (Walmart's weight)   Walmart's issue -> action
  {sku}    {name}           {s}    ${g}     {v}        {c}%   price {ps} (HIGH)              ${p} vs ${cp} at {competitor} (ASIN {asin}) - gap ${gap}
  {sku}    {name}           {s}    ${g}     {v}        {c}%   reviews {rs} (HIGH)            {ratings_issue} -> {ratings_suggested_action}
  {sku}    {name}           {s}    ${g}     {v}        {c}%   content {cs} (LOW)             {attribute} {score}: {code}
  Stock warning: {sku} has {u} units left (WFS status "{stock_status}") - ${g}/30d stops when it runs out
  Stock warning: {sku} - WFS shows no units (WFS status "{stock_status}") while the snapshot reads in stock - ${g}/30d at risk
  WFS empty since {date}, still in stock on Walmart: {sku} - no warning

FIXES PER OFFER (top {K} live offers)
  {sku} - {name} ({product_type})
    Content {cs}: {attribute} {score} - {code}: {Walmart's message}
    Content {cs}: {attribute} {score} - {code}: not reproduced on the current value ({what the value shows}) - nothing to change
    Draft title ({n} chars{; formula not checked}): {title}
    Draft {Site Description | Key Features}: {text}
    Question: {attribute A} says {x}, {attribute B} says {y} - which is right?
    Reviews {rs} ({rating_count} ratings, {rating_value}): {ratings_issue} -> {ratings_suggested_action}
    Price {ps}: ${p} vs ${cp} at {competitor} - gap ${gap}{; ASIN {asin} - check whether it is your own Amazon listing}
    Shipping {ss}: {shipping_issue} -> {shipping_issue_suggested_action}

CANNOT SELL TODAY ({D} offers)
  Just went dark (sold in the last 30 days) - sales being lost now:
  SKU      Product          GMV/30d   Last sale   Stock                      Walmart's issue -> action
  {sku}    {name}           ${g}      {date}      {{u} units at WFS | inbound: {n} units | 0}   {published_instock_issue} -> {publish_instock_suggested_action}
  Sold earlier (in the last 180 days, not in the last 30) - sales net of refunds and cancellations:
  SKU      Product          Net/180d  Last sale   Stock                      Walmart's action
  {sku}    {name}           ${g}      {date}      {{u} units at WFS | inbound: {n} units | 0}   {publish_instock_suggested_action}
  Never sold: {z} offers ({common WFS status}) - they lower the account score and put no sales at risk. Launch them or retire them.
  Launching: {sku} has {n} units inbound - fix its content before the stock lands.
  Not in Walmart's report ({n} SKUs with sales in the last 180 days, likely unpublished - check their status): {sku} ${g} net, last sale {date} · {sku} ${g} net, last sale {date}

ACROSS THE CATALOG (one pattern, many offers; counted over {all {N} offers | the top {K} live offers})
  {code} on {attribute}: {n} of {m} offers - {Walmart's message; the most common wording when it differs between offers}

TREND since {first snapshot}: account average {a1} -> {a2} · moved 5+ points: {sku} {s1} -> {s2} ({part})
```

A group with no offers prints its heading and "none". The stock lines, the Launching line
and the "Not in Walmart's report" line appear only when there is something to print.

## Worked example (illustrative)

A seller's Walmart account shows a Listing Quality score of 41 and asks which listings
to rewrite. The snapshot is two days old and holds 60 offers. Only 6 are in stock; they
score 66 to 83. The other 54 are out of stock, and the account's content score is 90 -
so the report's first line says the 41 comes from offers that cannot sell, not from weak
content. Among the live offers the best seller ($1,180 in 30 days) leads. Two of its
parts need work: content at 94 with a `HIGH` weight and price at 0 with a `MEDIUM`
weight. Price comes first (100 points missing times 2 against 6 times 3). It is priced
exactly at the competitor's $14.99 on Amazon, and the ASIN Walmart compares with is the
seller's own Amazon listing - the report shows the gap of $0 next to Walmart's score and
flags a cross-channel pricing decision, without proposing a cut. One live offer has no
ratings: reviews score 0, and Walmart's suggested review programs are printed as
written. Another reads in stock in the snapshot while WFS, read today, shows no units
and nothing inbound, so its $310 a month gets a stock warning. In the content detail,
pulled for all 60 offers, the title formula flag sits on 57 of them and goes to the
catalog roll-up; a `TOO_LONG` flag on a title of under 70 characters is reported as not
reproduced on the current value, with nothing to change; a spelling flag names a
material that is in the text, so it is listed as a question; a product-type attribute
with no value is reported as not set, with one of Walmart's valid values proposed. Of
the 54 not-live offers one ran out last week and still shows $640 for the last 30 days:
it heads the restock list. One more sold $920 in the last 180 days, net of refunds,
before it ran out in October. The other 52 were never stocked and appear as one line:
launch or retire.

## Quality self-check

- Did I find the latest snapshot day with `max(date)` and print its age, instead of
  assuming yesterday?
- Did I split live from not-live before ranking anything, and keep not-live offers out
  of the content and price fixes?
- Did I put the not-live offers that sold in the last 30 days at the top of the restock
  list, instead of calling every out-of-stock offer "no sales at risk"?
- Did I explain the account score with offer counts (how many cannot sell), not present
  it as a content grade?
- Did I rank live offers by 30-day GMV and views, not by score?
- Did I treat `*_score_impact` as a weight, decide "needs work" from the table on
  rounded scores, and order the parts by points missing times weight?
- Did I take scores and money from the report and only `score_details` from the item
  table?
- Did I parse `extra_columns` and `score_details` as JSON strings, from a file, without
  dumping them into context?
- Did I ignore `content_issue_count` and `isEditable`?
- Did I count offers, not entries, for each code, and say which set the counts cover?
- Did I roll up a flag that sits on more than half of the offers instead of repeating it
  per offer?
- Did I check each checkable flag against the current `attributeValue` and report the
  ones that are not reproduced, instead of "fixing" them?
- Did I show the price gap and the competitor (and its ASIN) next to Walmart's score,
  without recommending a price cut or judging the price from the gap?
- Did I mark a title "formula not checked" when I did not have the style guide formula?
- Did every draft keep to the facts in the current attribute values, and did I ask
  about facts that differ between attributes?
- Did I sum `gmv_value` of `walmart_item_performance` without a filter, and take the
  last sale date from the export filtered to `gmv_value > 0`?
- Did I warn about a live offer that WFS shows with no units, unless WFS has been empty
  for more than a week while Walmart still reads the offer in stock?
- Did I list the SKUs that sold in the last 180 days and are missing from Walmart's
  report, instead of dropping them in the join?
- Did I avoid any estimate of sales gained from a higher score?

## Common mistakes

- Ranking by score: the lowest scores are usually offers that are out of stock and were
  never sold, and they would fill the whole list.
- Telling the seller to rewrite content because the account score is low, when the
  account's own content score is high and most offers cannot sell.
- Writing off every out-of-stock offer as "no sales at risk" - one that sold in the
  last 30 days is the most urgent line of the report.
- Reading `HIGH` impact as "this is broken" - it is the weight Walmart gives the part.
- Flagging a price score of 99.97 as a problem.
- Acting on `ratings_issue` when `ratings_suggested_action` is `None`.
- Using `walmart_item_listing_quality` for scores, GMV or issue counts.
- Deciding from the gap whether a price is competitive - parity scored 0 on one account
  and 100 on another. Print Walmart's score next to the gap.
- Recommending a price cut against a competitor that is the seller's own Amazon listing.
- Claiming a rewritten title clears `TITLE_FORMULA_VIOLATION` without the formula.
- Shortening a title because of `TOO_LONG` without counting it - the flag can be stale.
- Changing a flagged "spelling error" that is a brand or material name, or one that is
  no longer in the text.
- Counting issue entries instead of offers - a code can sit twice on one attribute.
- Naming a target number of images - Walmart's data gives a count and a score only.
- Reading `max(date)` of the performance table as the last sale without the
  `gmv_value > 0` filter - the latest row can be a cancellation, a refund or a day with
  no sale.
- Summing sales from rows filtered to `gmv_value > 0`. A day's row is already net of its
  refunds and cancellations, so the filter drops the days on which refunds outweighed
  sales and overstates what the offer sold.
- Dropping a SKU with sales because it has no row in the snapshot - the report leaves
  out unpublished items.
- Setting `gmv_30_days_value` against the net sales of `walmart_item_performance` - the
  two are on different bases.
- Writing "stops when it runs out" for an offer whose WFS stock ran out weeks ago and
  that still sells.
- Treating a missing snapshot day as a data failure, or comparing with "yesterday" when
  the last snapshot is three days older.
- Listing dozens of never-launched offers one by one above the few that sell.

## Notes

- Read-only. It drafts content and changes nothing on Walmart; you apply the drafts in
  Seller Center.
- Walmart US only. Scores, issues and suggested actions are Walmart's own, shown as
  Walmart writes them. The order of the fixes inside an offer is this skill's rule of
  thumb.
- Fixes outside this skill: restock quantities, a price decision with a margin floor,
  and enrollment in Walmart's review or shipping programs. The report names each and
  stops there.
- A DataDoe skill, built on DataDoe `walmart_listing_quality_report` (scores, weights,
  issues and actions per offer), `walmart_item_listing_quality` (content issues per
  attribute), `walmart_listing_quality_score` (account score), `walmart_item_performance`
  (earlier sales) and `walmart_wfs_inventory` (stock).
