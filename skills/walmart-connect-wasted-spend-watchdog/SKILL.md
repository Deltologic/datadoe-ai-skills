---
name: walmart-connect-wasted-spend-watchdog
description: >-
  Find where a Walmart Connect (Walmart Sponsored Search) budget goes without sales:
  the search terms with clicks and no attributed sales, the ones that sell but cost more
  than your break-even, what automatic campaigns spend outside search results where
  Walmart reports no search term, and the same spend by keyword and by advertised item -
  each with the money on it and what you can do about it in Walmart Connect. It says
  where a negative keyword is possible at all (Walmart allows them only on Sponsored
  Products campaigns with fixed bidding), never proposes your own keyword or brand as a
  negative, keeps the last 14 days out because their sales are still coming in, and
  judges a row only when it has enough clicks. Live from DataDoe, read-only, Walmart US.
  Use for "Walmart wasted ad spend", "Walmart Connect audit", "Walmart PPC audit",
  "which Walmart search terms lose money", "Walmart negative keywords", "Walmart ACoS
  too high", "Walmart ROAS too low", or "where is my Walmart ad budget going".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Walmart Connect Wasted Spend Watchdog
  access: read
  category: PPC & Ads
  interface: mcp
  output: report
---

# Walmart Connect Wasted Spend Watchdog

Walmart Connect is Walmart's ad platform: Sponsored Products, Sponsored Brands and
Sponsored Videos, paid per click. This skill reads a seller's Walmart Connect data and
shows where the budget went without sales: search terms with clicks and no attributed
sales, terms that sell above the seller's break-even, and the part of an automatic
campaign's spend that runs outside search results. It puts a dollar figure on each
group, ranks by money, and says for every row what can be done in Walmart Connect and
what cannot. Live from DataDoe, runs in chat, read-only: it starts no Action and changes
nothing on Walmart.

## When to use this

- A weekly or monthly clean-up of Walmart Connect campaigns.
- ROAS is falling or ACoS is rising and you want to know where.
- After a launch, when automatic campaigns have run for a few weeks.
- Before you change bids or budgets, to see where the waste is first.
- Trigger phrases: "Walmart wasted ad spend", "Walmart Connect audit", "Walmart PPC
  audit", "which Walmart search terms lose money", "Walmart negative keywords", "Walmart
  ACoS too high", "Walmart ROAS too low", "where is my Walmart ad budget going".

## The framework. Count the spend once, judge only what has enough clicks, say what Walmart lets you do

"The test account" below is the one advertiser account these rules were built on. An
**automatic campaign** has `ad_campaign_targeting_type` `auto`, a **manual campaign**
`manual`; a **Target ROAS campaign** has `ad_campaign_bidding_strategy` `TROAS`.

1. **One sales figure, and the report names it.** The Walmart Connect tables carry one
   attribution window: sales within 14 days of the click, online only. `ad_sales` is the
   advertised item plus other items of the same brand bought after the click;
   `ad_sales_same_sku` is the advertised item alone; `ad_orders` counts both. The skill
   uses `ad_sales`, Walmart's total attributed sales, and says so in the report. A row
   has **no sales** only when its `ad_sales` is 0, so a click that sold another item of
   the brand is not waste. ACoS = spend / `ad_sales`, ROAS = `ad_sales` / spend, both
   computed from summed columns, never averaged. A row with no sales has no ACoS: print
   "-".
2. **The last 14 days of data are kept out.** A click can gain a sale for 14 days, and
   DataDoe reads the last 31 days again every day. So the **judged window** ends 14 days
   before the latest day with data (`last_day`): by default the 60 days from `last_day -
   73` to `last_day - 14`. The **open days** are `last_day - 13` to `last_day`. They get
   one line of the report and one use: a row with no sales in the judged window that
   sold in the open days is not listed as waste (rule 6).
3. **Count the spend once: search terms, plus what automatic campaigns spend outside
   search results.**
   - Search term rows hold all the spend of a manual campaign (Sponsored Products with
     keywords, Sponsored Videos), whatever the placement.
   - For an automatic campaign they hold the `Search In-grid` placement only. For the
     rest of its spend (`Carousel`, `Buybox`, `Browse In-grid`, `Homepage`) Walmart
     reports no search term, so no negative keyword reaches it. On the test account the
     search term rows of every automatic campaign added up to its `Search In-grid` spend
     to the cent, and about a third of all spend ran on the other placements.
   - So the total is built from two parts that do not overlap: the search term rows of
     all campaigns, and the placement rows of automatic campaigns other than `Search
     In-grid`. Keywords and advertised items are the same spend grouped another way:
     the report shows them and never adds them to the total.
4. **A row is judged only when it has enough clicks.** Thresholds of this skill, not of
   Walmart:
   - Under **10 clicks** a row is **long tail**: judged as a group, never row by row.
   - The **click bar** of a row is the number of clicks at which a click-to-order rate
     would have produced 3 orders: `bar = the larger of 10 and 3 x clicks / orders,
     rounded up` (compute it from the whole numbers, so that an exact 60 stays 60).
     For a search term or keyword row the rate is the **search rate** of its ad group:
     `orders / clicks` over the ad group's search term rows in the judged window when
     those rows hold 10 orders or more, otherwise the same ratio over all search term
     rows of the account. For a placement or item row it is the **account rate**: all
     orders / all clicks of the ad group table, which gives one **account bar**. The
     reason: at one order in seven clicks, ten clicks with no order happen by chance
     about one time in five, and an item that sells once in twenty clicks needs sixty
     clicks before silence means something.
   - **No sales**: clicks at or over the bar and `ad_sales` = 0.
   - **Too few clicks to tell**: 10 clicks or more, `ad_sales` = 0, under the bar.
   - **Above break-even**: `ad_sales` > 0, the ACoS rounded to one decimal is higher
     than the break-even, and either 3 orders or more, or clicks at or over the bar. The
     rounding keeps a row at 30.02% out when the break-even is 30%.
   - **Too few orders to tell**: `ad_sales` > 0, ACoS above the break-even in the same
     way, fewer than 3 orders and clicks under the bar.
   - Everything else with 10 clicks or more is fine and is not listed.
5. **Money, and whether a row has a lever of its own.** A no-sales row costs its whole
   spend. A row above break-even costs its **overspend**: spend minus break-even ACoS x
   `ad_sales`. Next to it print two prices per click: what the row paid (spend / clicks)
   and what it can carry (`ad_sales` / clicks x break-even ACoS). Add the unrounded
   values of the rows, round each group's sum to cents, half up, and build every figure
   that is a sum on the page from its printed parts, so that the page adds up.
   - The money is what the rows cost above what their sales carry. It is not a promise
     of savings, and the report gives no forecast of sales gained or lost by a change.
   - A row has **a lever of its own** when the change touches that row alone: a negative
     keyword, a placement bid multiplier, or the bid of a keyword that is itself without
     sales or above break-even (also for a longer term that came through it). Every
     other lever is **shared**: the bid of an item, a campaign's ROAS goal or the bid of
     a keyword that is fine as a whole moves spend that is fine as well. The report says
     how much of the live total has a lever of its own. On the test account that was
     less than a tenth of it.
6. **Sold in the open days.** Before a row is called "no sales" or "too few clicks",
   look it up in the open days: when the same row has `ad_sales` > 0 there, it sold
   after the judged window. Take it out and count it on the line "sold in the open
   days". On the test account about one in five such search term rows went that way.
   For a placement, a keyword and an item the lookup is made only for a row with no
   sales at or over its bar (steps 10c, 11b, 12b); one that sold goes on the last line of
   its group.
7. **The break-even comes from the seller.** After step 3, ask once for one of: a
   break-even ACoS, a break-even ROAS (ACoS = 1 / ROAS), or the margin before ads as a
   share of the price (break-even ACoS = that margin). With no answer use **30%** and
   print it as "assumed, not your margin". Do not build a margin from DataDoe's Walmart
   cost fields: on two Walmart seller accounts the stored product cost was empty and
   Walmart's commission per SKU was not a fee rate. The ROAS goal of a Target ROAS
   campaign (`ad_campaign_troas`) is a goal the seller set for that campaign, not a
   break-even: print it next to the campaign's name and judge the rows by the
   break-even.
8. **What can be done depends on the campaign. Walmart allows negative keywords only on
   Sponsored Products campaigns with fixed bidding.** Walmart's documentation says so
   for manual and automatic campaigns, names no other ad type, and says that a campaign
   that leaves fixed bidding loses its negative keywords. On the test account every
   campaign with spend ran on dynamic bidding, Target ROAS or video, so no negative
   keyword was possible on any of them, and the table of negative keywords was empty.
   So read `ad_campaign_type`, `ad_campaign_targeting_type` and
   `ad_campaign_bidding_strategy` first and take the lever from this table:

   | Campaign | A search term with no sales | A search term above break-even |
   | --- | --- | --- |
   | `sponsoredProducts`, `auto`, `FIXED` | add it as a negative exact keyword on the ad group | it sells, so no negative: lower the bid of the ad group's items, which moves the ad group's other terms too |
   | `sponsoredProducts`, `manual`, `FIXED` | add it as a negative exact keyword on the ad group (a spelling of the keyword itself: rule 9) | lower the bid of the keyword it came through, which moves that keyword's other terms too |
   | `sponsoredProducts`, `auto`, `DYNAMIC` | no negative keyword possible on dynamic bidding; the spend can be reached only through the ad group's items (lower the bid or pause the item), which moves the ad group's other terms too | lower the bid of the ad group's items, which moves the ad group's other terms too |
   | `sponsoredProducts`, `auto`, `TROAS` | no negative keyword possible on Target ROAS; Walmart sets the bids towards the campaign's ROAS goal ({goal} today), so the levers are the goal and pausing the item | the levers are the campaign's ROAS goal ({goal} today) and pausing the item |
   | `sponsoredProducts`, `manual`, `DYNAMIC` or `TROAS` | no negative keyword possible on this bidding strategy; the lever is the bid of the keyword it came through, which moves that keyword's other terms too | lower the bid of the keyword it came through, which moves that keyword's other terms too |
   | `video` | no negative keyword documented for video campaigns; the lever is the bid of the keyword it came through, or pausing it | lower the bid of the keyword it came through, which moves that keyword's other terms too |
   | any other type or bidding strategy | print the type and the strategy as written and "check in Walmart Connect which levers this campaign has" | the same |

   Never write "add a negative keyword" on a campaign whose row of the table says it is
   not possible. When the ROAS goal of a Target ROAS campaign is under the break-even
   ROAS, add "the goal is under your break-even ROAS: raising it is the first step".
   Moving an item to a fixed-bid campaign so that negatives can be added is the seller's
   decision: the report names it once, in its closing lines, not on every row.
9. **Your own keyword is never a negative.** In a manual campaign a search term comes
   through a keyword (`ad_keyword`, `ad_match_type`). Walmart stores keywords in a
   normalized form and matches other spellings to them: on the test account an exact
   keyword matched its plural, its past tense and a hyphenated spelling. A negative
   keyword is normalized too, so a negative for such a spelling could silence the
   keyword itself. A term **is the keyword itself** when the match type is `exact`, or
   when it has no more words than the keyword (count words after turning hyphens into
   spaces): the keyword in another spelling or word order. Such a row never gets a
   negative. Look at the keyword as a whole (workflow step 10) and write one of:
   - the keyword is itself without sales or above break-even: "came through your
     keyword {keyword} ({match type}), which is itself {without sales | above
     break-even}: see group 4". The row stays in the total and its lever is the
     keyword's bid.
   - otherwise the keyword is fine as a whole, or too small to judge (under its bar, too
     few orders, or not in the export of step 10): **no action**. The row is taken out of
     groups 1 and 2 and of the total, live or not, and counted on the line "spellings of
     your own keywords".
10. **A brand term is a question for the seller.** `approved_brand_names` holds the
    brand names Walmart approved for the advertiser. A search term that contains one of
    them (compare in lower case with all spaces removed on both sides, so that a brand
    written in one word matches) is a **brand term**. It is never proposed as a
    negative and never counted as waste: a brand term that would be in group 1 or 2 is
    taken out of the group and of the total, live or not, and listed on the brand line
    with its figures: the seller's own brand is the seller's call. A brand term with too
    few clicks or orders stays on that line. The same holds for a term the seller names
    as an own product.
11. **Say nothing about relevance.** Do not call a term irrelevant, a competitor or a
    mistake from its text. The report states clicks, spend and sales. Add one fact to a
    row with no sales when it exists: the same term text sells in another ad group that is
    live, on a row with 10 clicks or more and an ACoS at or under the break-even. Name the
    one with the most sales as "sells in {campaign} / {ad group}" and add "+ {k} more"
    when there are others. A place that is not live or itself above break-even is not
    named. On the test account most no-sales terms sold somewhere else in the account:
    the term was fine, the item it was shown for was not the one the shopper bought.
12. **Not live is history.** `ad_campaign_status`, `ad_group_status` and
    `ad_keyword_status` are the state today, not on the day of the spend. A row is
    **not live** when its campaign is not `live`, or its ad group is not `enabled`, or -
    for a keyword row and for a search term that came through a keyword - the keyword
    is not `enabled`. Brand terms and no-action spellings leave the groups first (rules 9
    and 10). For every row that stays, in every group, the not-live test decides the
    sentence before any other: "not live: nothing to do unless you restart it". Its money
    stays in the totals, as measured. The "Live today" line gives the part of the total
    that is live, how many campaigns with spend are not live, and the last day they spent:
    a campaign paused last week for the season is not the same as one that stopped months
    ago.
13. **Advertised items: the same spend by item, and the items that cannot sell today.**
    The item rows hold all the spend of all campaigns. Use them for two things:
    - the same judgement per item (no sales, above break-even), as a view that is not
      added to the total;
    - **cannot sell**: an advertised item whose latest row in Walmart's ad catalog says
      out of stock or unpublished. Print the stock, the day of that row, the item's
      spend in the judged window and in the open days, and the last day it spent. This
      is the state on the catalog day, not proof that the spend was wasted: on the test
      account an item with no stock had no spend on the two days the catalog showed it
      out. When the item spent after the catalog day, say "spent after this day: check
      the stock". A bid change is not the first step for an item that has no stock: the
      row says "check the stock first".
    A row with product name `Logo` and no `sku` appeared in the video campaigns of the
    test account: it is a part of the video ad, not a catalog item. Print it as "Logo
    (video ad)", with "-" for the stock and no item action.
14. **Negative keywords already in place.** `walmart_ads_negative_keywords` lists them,
    current state. Before a negative keyword is proposed for a term, look for a row with
    the same campaign, the same ad group or no ad group, state `enabled`, and a text
    equal to the term (`negativeExact`) or contained in it as whole words
    (`negativePhrase`). When one exists, write "already listed as a negative keyword:
    the spend is from before it, or this spelling slips past it" in place of the
    proposal. **The table was empty on the test account**, so this check was never seen
    at work.
15. **Stops and empty groups.** A group with no row prints its heading and "none". A
    run that cannot go on prints one stop line, then the Notice line when there is
    something for it, and nothing else: no header, no groups, no closing lines. The stop
    lines are in workflow steps 1, 2 and 3.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- Marketplace: Walmart US only, USD: spend, sales and bids are dollars. The account must
  have a Walmart Ads connection: `walmartAdsConnection` is filled in
  `sellers_and_vendors_list`, on an account whose `accountType` is `WALMART_SELLER` or
  `WALMART_ADS_ONLY`. The advertising sources are selected with the account's own id,
  like every other source, and have `type: WALMART_ADS`. Walmart tables are available
  when Walmart data access is enabled for the organization. An export reads Walmart
  accounts or Amazon accounts, never both in one request.
- **Export rules:**
  - Every `exports_create` call needs `sourceId` (the `id` of the source from step 2),
    `columns`, `limit` and `outputType`. In an aggregated export `columns` holds the
    `groupBy` fields and the aliases of the aggregations. Use the alias names this skill
    gives. Every export of this skill is CSV; where a step names no limit, use `limit
    5000`. The column names in this skill are fixed: call `exports_source_get` only
    when an export is rejected for a column.
  - **The four sums** are `sum(ad_spend)` as `spend_sum`, `sum(ad_clicks)` as
    `clicks_sum`, `sum(ad_sales)` as `sales_sum`, `sum(ad_orders)` as `orders_sum`.
  - A filter is an object: `{"combinator": "and", "rules": [{"field": "ad_spend",
    "operator": ">", "value": "0", "not": false}]}`. `value` is text, also for a number.
    An `in` filter takes a comma-separated list. A filter works on rows; `having` has
    the same shape and works on the aliases of a group.
  - The response of `exports_create` carries `status` and `rowCount`. An export can come
    back `PENDING` for about a minute: poll `exports_get`, do not resend. Exports that
    do not depend on each other can be created together. Read a finished export with
    `exports_raw_download` (inline) or `exports_raw_url_get` (a link, valid for five
    minutes).
  - An export with 0 rows is an empty file with no header line: take the row count from
    `rowCount`.
  - Read columns by name and parse CSV with a CSV parser: a row export starts with
    account columns you did not ask for, and names hold commas. Keep ids as text. A
    `min` or `max` of `date` comes back as `YYYY-MM-DD`.
  - Cap: 5,000 rows per CSV export. When an export returns exactly its limit, it is
    cut: run it again once per campaign with `ad_campaign_id` as a filter, and once per
    ad group when a campaign alone returns the limit.
  - `approved_brand_names` arrives as a **JSON string** holding a list: parse it.
- Dates: **today** is the day of the run. Print dates as `YYYY-MM-DD`, money with a
  dollar sign, thousands separators and two decimals, ACoS as a percent with one
  decimal, ROAS with two decimals.
- Values seen on the test account (compare without regard to case; print any other
  value as it is written):
  - `ad_campaign_type`: `sponsoredProducts`, `video`.
  - `ad_campaign_targeting_type`: `auto`, `manual`.
  - `ad_campaign_bidding_strategy`: `FIXED`, `DYNAMIC`, `TROAS`.
  - `ad_campaign_status`: `live`, `paused`, `completed`, `proposal`.
  - `ad_group_status` and `ad_keyword_status`: `enabled`, `paused`.
  - `ad_match_type`: `exact`, `phrase`, `broad`, and `unknown` on the rows of automatic
    campaigns.
  - `ad_placement_classification`: `Search In-grid`, `Carousel`, `Buybox`, `Browse
    In-grid`, `Homepage`.
- Data sources (resolve each by table name with `exports_sources_get`). All but the last
  two need a date period (`from`, `to`):
  - `walmart_ads_performance_by_ad_group_by_date` - one row per day, campaign and ad
    group. Used for the days with data, the total spend, and the state of every
    campaign and ad group: `date`, `ad_campaign_id`, `ad_campaign_name`,
    `ad_campaign_type`, `ad_campaign_targeting_type`, `ad_campaign_status`,
    `ad_campaign_bidding_strategy`, `ad_campaign_troas`, `ad_group_id`, `ad_group_name`,
    `ad_group_status`, `ad_spend`, `ad_clicks`, `ad_sales`, `ad_orders`. Names, types,
    statuses and the bidding strategy are today's values on every row.
  - `walmart_ads_search_terms_by_campaign_by_date` - one row per day, campaign, ad
    group, keyword, match type and search term: `ad_search_term`, `ad_keyword_id`,
    `ad_keyword`, `ad_match_type`, `ad_keyword_status`, `source_report`, `ad_spend`,
    `ad_clicks`, `ad_sales`, `ad_orders`. `source_report` is `keyword` for manual
    campaigns and `itemKeyword` for automatic ones, whose rows have no keyword
    (`ad_keyword` and `ad_match_type` read `unknown`, `ad_keyword_id` is empty). The
    table has no bidding strategy and no ad group status: they come from the ad group
    table. Three limits, from the table's description: Walmart reports a row only with
    more than 10 impressions, spend or sales, so a clicked term is always there; a
    search term is cut at 60 characters; and on item pages the term can be an item id
    (digits only), which was not seen on the test account.
  - `walmart_ads_targeting_by_campaign_by_date` - one row per day, campaign, ad group
    and keyword of manual campaigns: `ad_keyword_id`, `ad_keyword`, `ad_match_type`,
    `ad_keyword_status`, `ad_keyword_bid` (today's bid, in dollars), `ad_spend`,
    `ad_clicks`, `ad_sales`, `ad_orders`. Automatic campaigns are not in it.
  - `walmart_ads_placement_by_campaign_by_date` - one row per day, campaign and
    placement: `ad_placement_classification`, `ad_spend`, `ad_clicks`, `ad_sales`,
    `ad_orders`. Video campaigns were not in it on the test account.
  - `walmart_ads_performance_by_item_and_date` - one row per day, campaign, ad group and
    advertised item, also on days with impressions and no spend: `item_id`, `sku`,
    `product_name`, `ad_spend`, `ad_clicks`, `ad_sales`, `ad_orders`. It has no status
    of the item or of its ad.
  - `walmart_ads_item_catalog_by_date` - Walmart's ad catalog, one row per day and item:
    `date`, `item_id`, `product_name`, `availability_status` and `published_status` (`1`
    or `0`), `inventory_count`. The latest day was three days behind today on the test
    account, and history starts on the day DataDoe first read it.
  - `walmart_ads_advertiser_attributes` - one row per connection, no date period:
    `advertiser_name`, `advertiser_type`, `approved_brand_names`.
  - `walmart_ads_negative_keywords` - one row per negative keyword, current state, no
    date period: `ad_campaign_id`, `ad_group_id` (empty for a campaign-level one),
    `ad_keyword_text`, `ad_match_type` (`negativeExact`, `negativePhrase`),
    `ad_keyword_state`. Empty on the test account (rule 14).
- A source with `enabled: false` was switched off by the user (DataDoe, Settings >
  Data); `accessAllowed: false` means your role cannot read it. Put either on the Notice
  line with what the report loses: without the targeting table there is no group 4 and
  a spelling of a keyword reads "keyword not judged"; without the placement table there
  is no group 3 and the Total says "without the spend outside search results"; without
  the item table there is no group 5; without the catalog no stock; without the
  advertiser attributes no brand terms; without the negative keyword table no check of
  rule 14. Do not render zeros for a missing table. Without the ad group table or the
  search term table the skill stops (step 2).

## Step-by-step workflow (MCP-native)

1. **Account.** `sellers_and_vendors_list`, every page (`meta.hasNextPage`). A Walmart
   account has `accountType` `WALMART_SELLER` or `WALMART_ADS_ONLY`. Look at
   `walmartAdsConnection` first.
   - No Walmart account: print "DataDoe shows no Walmart account for this organization:
     none is connected, or Walmart data access is not enabled. This skill runs on a
     Walmart account only." and stop.
   - The account asked for, or the only Walmart account, has `walmartAdsConnection:
     null`: print "{account} has no Walmart Connect (Walmart Ads) connection in DataDoe,
     so there is no Walmart Connect data to read. If you advertise on Walmart Connect,
     link Walmart Ads to this account in DataDoe, under Sellers & Vendors, and run this
     again once the first load has finished." When another Walmart account has the
     connection, add "Your account {name} has a Walmart Ads connection: ask me to run it
     there." Stop.
   - No account was named and none of several Walmart accounts has the connection: print
     the same line once, with the names of all of them as {account}, and stop.
   - No account was named and exactly one Walmart account has the connection: take it
     and name it in the header. Several have it: ask which one; with nobody to ask, list
     them and stop.
   - On `walmartAdsConnection`: `needsReauthorization: true` means the data stopped
     updating; an `initialLoadStage` other than `COMPLETE` means the history is still
     loading. Put either on the Notice line.
2. **Sources.** `exports_sources_get` with the account id, one call per table name of
   the Configuration section, `pageSize 3`. Read the first page only: take the candidate
   whose `tableName` equals the name (it came first in every call on the test account),
   keep its `id` as the `sourceId`, and read `enabled` and `accessAllowed` on it.
   - The call fails because the connection is not ready, or no candidate has the name of
     the ad group table: print "{account} is connected to Walmart Connect, and DataDoe
     shows no advertising tables for it yet{: the first load is still running}. Run this
     again later." and stop.
   - The ad group table or the search term table is switched off or not readable: print
     "{table} is {switched off for this account (DataDoe, Settings > Data) | not
     readable with your role}: without it this report cannot be built." and stop.
3. **Days.** `exports_create` on `walmart_ads_performance_by_ad_group_by_date`, `from` =
   today minus 365 days, `to` = today, `groupBy [date]`, the four sums, `orderByColumn
   date`, `orderByDirection ASC`, `limit 1000`.
   - No rows: print "{account} is connected to Walmart Connect, and DataDoe holds no ad
     activity for it in the last 365 days." and stop.
   - `last_day` = the latest `date`, `first_day` = the earliest. Set the open days and
     the judged window by rule 2. The seller can ask for another length: N days end at
     `last_day - 14` and start at `last_day - 13 - N`. The history holds about 90 days
     at the first connection and grows from there.
   - `first_day` is after `last_day - 14`: print "{account}: all the Walmart Connect
     data DataDoe holds is from {first_day} to {last_day}, inside the 14 days that are
     not judged yet. Run this again after {first_day + 14 days}." with the open-days
     line of the report, and stop.
   - The window would start before `first_day`: start it at `first_day` and put "only
     {n} days of history: the judged window starts on {first_day}" on the Notice line.
   - `last_day` more than 3 days before today: put "the latest ad data is from
     {last_day}" on the Notice line.
   - Add up the spend and the sales of the judged window and of the open days from these
     rows. Judged spend 0: print "{account} is connected to Walmart Connect, and no ad
     spend was recorded between {first day of the judged window} and {its last day}."
     with the open-days line of the report, and stop.
   - Now ask for the break-even (rule 7).
4. **Campaigns and ad groups.** `exports_create` on the same table, `from` and `to` =
   the judged window, `groupBy [ad_campaign_id, ad_campaign_name, ad_campaign_type,
   ad_campaign_targeting_type, ad_campaign_status, ad_campaign_bidding_strategy,
   ad_campaign_troas, ad_group_id, ad_group_name, ad_group_status]`, the four sums. One
   row per ad group. From it: the total spend, the account rate and the account bar
   (rule 4), which campaigns can take a negative keyword (rule 8), which rows are not
   live (rule 12), and how many campaigns with spend are not live and what they spent.
5. **Brand names and negative keywords in place.** Two small exports, no date period.
   - `exports_create` on `walmart_ads_advertiser_attributes`, columns `advertiser_name`,
     `advertiser_type`, `approved_brand_names`, `limit 10`. No brand names: skip the
     brand test and say so on the Notice line.
   - `exports_create` on `walmart_ads_negative_keywords`, columns `ad_campaign_id`,
     `ad_group_id`, `ad_keyword_text`, `ad_match_type`, `ad_keyword_state`. Used for
     rule 14.
6. **Search term totals per ad group.** `exports_create` on
   `walmart_ads_search_terms_by_campaign_by_date`, judged window, `groupBy
   [ad_campaign_id, ad_group_id]`, the four sums and `countDistinct(ad_search_term)` as
   `terms`. From it: the search term spend of the account and of each campaign, the
   number of term rows, and the search rate and click bar of each ad group (rule 4).
   When the account has no order at all in these rows, every bar is 10: put "no
   attributed order from search terms in the judged window" on the Notice line.
7. **Search term rows.** Two exports on the same table and window, both with `groupBy
   [ad_campaign_id, ad_group_id, ad_search_term]` and the four sums. Keep that grain: a
   negative keyword blocks a term for the whole ad group, so keyword and status columns
   do not belong in this `groupBy`.
   - 7a. `having clicks_sum >= 10`: the rows that are judged one by one.
   - 7b. `having clicks_sum < 10` and `sales_sum > 0`: the long-tail rows that sold.
   - The **long tail** is the totals of step 6 minus the sums of 7a: its spend, its
     sales and its number of rows (`terms` minus the rows of 7a). The long-tail spend
     **with no sale** is the long-tail spend minus the spend of the rows of 7b, on the
     long-tail rows minus the rows of 7b.
8. **Sold in the open days.** The same table, `from` and `to` = the open days, `groupBy
   [ad_campaign_id, ad_group_id, ad_search_term]`, `sum(ad_sales)` as `sales_sum`,
   `having sales_sum > 0`. Used for rule 6.
9. **Classify the rows of 7a** by rule 4, with the bar of each row's ad group and after
   rule 6, and mark the brand terms (rule 10). The spellings of a keyword, the not-live
   mark and the sentences need steps 10 and 12: write them after step 12. A term of
   exactly 60 characters is cut: print it with "(cut at 60 characters)" and propose no
   negative for it, because its full text is unknown. A term of digits only is an item
   id: print "item page, no search term" and propose no negative.
10. **Keywords of manual campaigns.**
    - 10a. `exports_create` on `walmart_ads_targeting_by_campaign_by_date`, judged
      window, `groupBy [ad_campaign_id, ad_group_id, ad_keyword_id, ad_keyword,
      ad_match_type, ad_keyword_status, ad_keyword_bid]`, the four sums, `having
      clicks_sum >= 10`. Classify each keyword by rule 4 with the bar of its ad group.
      This is group 4 of the report.
    - 10b. Only when 7a has rows in manual campaigns: `exports_create` on the search
      term table, judged window, filter `source_report = keyword` and `ad_group_id in`
      the ad groups of those rows, `groupBy [ad_campaign_id, ad_group_id,
      ad_search_term, ad_keyword_id, ad_keyword, ad_match_type, ad_keyword_status]`,
      `sum(ad_clicks)` as `clicks_sum`. Join it to the rows of 7a on campaign, ad group
      and term: it says through which keyword each term came. A term that came through
      several keywords: take the one with the most clicks and name the others. Then
      apply rule 9 with the keyword's verdict from 10a.
    - 10c. Only when 10a has a keyword with no sales at or over its bar: the targeting
      table, open days, `groupBy [ad_campaign_id, ad_group_id, ad_keyword_id]`,
      `sum(ad_sales)` as `sales_sum`, `having sales_sum > 0`, for rule 6.
11. **Outside search results.**
    - 11a. `exports_create` on `walmart_ads_placement_by_campaign_by_date`, judged
      window, `groupBy [ad_campaign_id, ad_placement_classification]`, the four sums.
    - For every automatic campaign compare its `Search In-grid` spend with its search
      term spend of step 6. They should be equal. A difference of more than 1% of the
      campaign's spend goes on the Coverage line.
    - The rows of automatic campaigns with a placement other than `Search In-grid` are
      group 3, "outside search results". A row with under 10 clicks is not judged.
      Classify the others by rule 4 with the account bar. Money by rule 5.
    - 11b. Only when 11a has such a row with no sales at or over the bar: the same
      table, open days, same `groupBy`, `sum(ad_sales)` as `sales_sum`, `having
      sales_sum > 0`, for rule 6.
    - The lever: Walmart documents bid multipliers for the placements Buy-Box, Search
      Ingrid, Home Page and Stock Up on automatic campaigns, and says they are not
      supported on Target ROAS campaigns. So for `Buybox` and `Homepage` on a campaign
      that is not `TROAS` write "lower the bid multiplier of this placement; check the
      multiplier set today in Walmart Connect" (DataDoe does not hold it). For
      `Carousel`, `Browse In-grid` and any other placement, and on a `TROAS` campaign,
      write "no setting for this placement alone: it follows the bid of the items" or,
      on Target ROAS, "it follows the campaign's ROAS goal".
12. **Advertised items.**
    - 12a. `exports_create` on `walmart_ads_performance_by_item_and_date`, judged
      window, `groupBy [ad_campaign_id, ad_group_id, item_id, sku, product_name]`, the
      four sums, `having clicks_sum >= 1`. An item that comes back twice in one ad group
      (its name changed) is one row: add it up. A row with under 10 clicks is not
      judged; classify the others by rule 4 with the account bar. This is group 5.
    - 12b. The same table, open days, `groupBy [ad_campaign_id, ad_group_id, item_id]`,
      `sum(ad_spend)` as `spend_sum`, `sum(ad_sales)` as `sales_sum`. Used for rule 6
      and for the open-days spend of an item.
    - 12c. The same table, `from` = the first day of the judged window, `to` =
      `last_day`, **row filter** `ad_spend > 0`, `groupBy [ad_campaign_id, ad_group_id,
      item_id]`, `max(date)` as `last_spend_day`. The row filter matters: the table
      holds days with impressions and no spend, and a `having` on the sum would return
      the last day with a row, not with spend.
    - 12d. `exports_create` on `walmart_ads_item_catalog_by_date`, `from` = today minus
      6 days, `to` = today, filter `item_id in` the item ids of 12a and 12b without the
      `Logo` rows (200 per export), columns `date`, `item_id`, `product_name`,
      `availability_status`, `published_status`, `inventory_count`. Per item take the
      row with the latest `date`. An item is **out of stock** when `availability_status`
      is `0` and **unpublished** when `published_status` is `0`. An item with no row has
      no known state: print "not in Walmart's ad catalog" and do not guess. No rows at
      all: put "Walmart's ad catalog is not in DataDoe for this account" on the Notice
      line and leave the "cannot sell" lines out.
    - When every item of an ad group in 12a is out of stock or unpublished, add "check
      the stock first: no item of this ad group could be sold on {catalog date} (group
      5)" to the sentence of its live search term rows, and count their money on the
      "Live today" line.
13. **Add up and report.**
    - Search terms with no sales: the spend of those rows, without brand terms and
      without spellings of a keyword that get no action (rules 9 and 10), live or not.
    - Search terms above break-even: the overspend of those rows, with the same two
      kinds left out.
    - Outside search results: the spend of its no-sales rows plus the overspend of its
      rows above break-even.
    - **Total** = the three, added as printed. The **live part** = the same three sums
      over rows that are live (rule 12; a placement row has no ad group: its campaign
      decides), added as printed in the headings of groups 1 to 3. Of the live part, the
      money with **a lever of its own** (rule 5) = live rows whose sentence proposes a
      negative keyword or a placement bid multiplier, and live rows whose keyword (step
      10b) is itself without sales or above break-even. The shared part = the live part
      minus that figure.
    - Not in the total, each on its own line: brand terms, spellings with no action,
      rows that sold in the open days, rows with too few clicks or too few orders, the
      long tail, the open days, group 4 and group 5.
    - Rank every group by its money, largest first: spend for rows with no sales,
      overspend for rows above break-even. Print the 10 largest rows of a list and one
      line "+ {k} more rows, ${x}" for the rest: the sum in the heading minus the printed
      rows.

## Output format

Leave out nothing: a group with no row prints its heading and "none". One line per row,
fields joined with " · ", and facts added to a sentence joined with "; ". Print campaign
names as they are written. An item is its SKU first, then its product name cut at 60
characters: names of one brand often differ only at the end. `{campaign}` is the
campaign's name, followed by "(ROAS goal {g})", two decimals, for a Target ROAS campaign.
Write the singular after a count of 1 ("1 row", "1 order").

```
Walmart Connect Wasted Spend · {account} · advertiser {advertiser_name} · judged {from} to {to} ({n} days) · data to {last_day}
Notice: {connection needs reauthorization | history still loading | {table} is switched off: {what the report loses} | the latest ad data is from {last_day} | only {n} days of history: the judged window starts on {first_day} | no brand names from Walmart: brand terms are not marked | no attributed order from search terms in the judged window | Walmart's ad catalog is not in DataDoe for this account}
Basis: sales = Walmart's total attributed sales within 14 days of the click (the advertised item plus other items of the brand, online only) · break-even ACoS {be}% (ROAS {r}) - {from you | assumed, not your margin} · the open days ({from} to {to}) are kept out: their sales are still coming in
Total: ${total} of ${spend} ad spend ({pct}%) cost more than its sales carry - ${a} on search terms with no sales + ${b} over break-even on search terms that sell + ${c} outside search results
Live today: ${live} of the total sits in campaigns and ad groups that are live · ${own} of it has a lever of its own (a negative keyword, a placement multiplier or the bid of a keyword that fails as a whole); ${shared} can be reached only through a bid or a goal that also carries spend that is fine{ · ${z} of it sits on search terms of ad groups whose items could not be sold on {catalog date}: check the stock first}{ · {k} of your {n} campaigns with spend are not live today (${x} of the judged spend, last spend {date})}
Coverage: search terms hold ${t} ({p}%) of the spend · ${o} ({p}%) ran outside search results in automatic campaigns, where Walmart reports no search term{ · ${u} is in neither}{ · {campaign}: search terms ${x} and Search In-grid ${y} do not add up}
Negative keywords: Walmart allows them on Sponsored Products campaigns with fixed bidding only - {{k} of your {n} campaigns with spend: {names} | none of your {n} campaigns with spend} · {DataDoe lists {m} negative keywords | DataDoe lists no negative keyword for this account}

1. SEARCH TERMS WITH NO SALES, AT OR OVER THEIR CLICK BAR: {n} rows, ${a} (${x} live today) | none
  All search terms with no sale in the judged window took ${all} ({pct}% of the search term spend): ${h} on {n} rows with 10 clicks or more, ${l} on {m} long-tail rows.
  {term} · {campaign} / {ad group} · ${s} · {c} clicks (bar {bar}) · {what you can do}
  + {k} more rows, ${x}
  Sold in the open days, so not listed: {n} rows, ${x} ({k} of them at or over their bar, ${y})
  Too few clicks to tell (10 or more, no sales, under the bar): {n} rows, ${x} - not in the total

2. SEARCH TERMS THAT SELL ABOVE BREAK-EVEN: {n} rows, ${b} over break-even on ${s} of spend (${x} live today) | none
  {term} · {campaign} / {ad group} · ${s} spend, ${v} sales, ACoS {a}%, {o} orders · ${over} over break-even · paid ${cpc} a click, can carry ${be_cpc} · {what you can do}
  + {k} more rows, ${x}
  Too few orders to tell (above break-even on fewer than 3 orders, under the bar): {n} rows, ${x} over break-even - not in the total
  Brand terms, your call: {n} rows, ${x} with no sales and ${y} over break-even - not in the total: {term} {${s} with no sales | ${over} over break-even}, ... | none
  Spellings of your own keywords, no action: {n} rows, ${x} with no sales and ${y} over break-even - not in the total | none
  Long tail (under 10 clicks each): {n} rows, ${s} spend, ${v} sales, ACoS {a}% - {under the break-even as a group: no action row by row | above the break-even as a group: no single term explains it, the lever is the bid of the items and keywords} · ${l} of it on {m} terms with no sale, which at under 10 clicks each cannot be told from chance

3. OUTSIDE SEARCH RESULTS (automatic campaigns, no search term): ${c} = ${x} with no sales + ${y} over break-even, of ${o} spent there (${z} live today) | none
  {campaign} · {placement} · ${s} spend, {c} clicks, ${v} sales, ACoS {a}% · {${s} with no sales | ${over} over break-even} · {what you can do}
  Fine, not judged or sold in the open days: {n} rows with spend, ${x} spend

4. THE SAME SPEND BY KEYWORD (manual campaigns; not added to the total): {n} keywords with no sales, ${x} · {m} above break-even, ${y} over (${z} live today) | none
  {keyword} ({match type}) · {campaign} / {ad group} · bid today ${bid} · ${s} spend, {c} clicks, ${v} sales, ACoS {a}% · {${s} with no sales | ${over} over break-even} · paid ${cpc} a click, can carry ${be_cpc} · {what you can do}
  Too few clicks or orders to tell, or sold in the open days: {n} keywords, ${x} spend

5. THE SAME SPEND BY ADVERTISED ITEM (all campaigns; not added to the total): {n} rows with no sales, ${x} · {m} rows above break-even, ${y} over (${z} live today) | none
  {sku} · {product} · {campaign} / {ad group} · ${s} spend, {c} clicks, ${v} sales, ACoS {a}% · {${s} with no sales | ${over} over break-even} · stock on {catalog date}: {in stock, {u} units | out of stock | unpublished | not in Walmart's ad catalog | -} · {what you can do}
  Under 10 clicks, too few to tell or sold in the open days: {n} rows, ${x} spend
  Cannot sell (catalog of {date}): {sku} · {product} - {out of stock, {u} units | unpublished} · ${s} in the judged window, ${o} in the open days, last spend {date | none in these days}{ · spent after this day: check the stock} · in {campaign} ({live | not live}){, {campaign} ({live | not live})} | none
  Stock is the state on the catalog day, not on the days of the clicks.

Open days ({from} to {to}, not judged): ${spend} spend, ${sales} sales so far.
To add negative keywords to a campaign on dynamic bidding or Target ROAS, the campaign would have to run on fixed bidding: a decision of its own, and Walmart removes a campaign's negative keywords when it leaves fixed bidding.
Nothing was changed. You apply these changes in Walmart Connect.
```

How to fill the lines:

- **Notice** - only when there is something to say; several notices are joined with
  " · ".
- **Total** - `{pct}` is the total over the ad spend of the judged window (step 4), one
  decimal. When the total is 0, write "No spend in the judged window met the tests for
  waste" in place of the sum, and keep the rest of the report. Without the placement
  table add "without the spend outside search results".
- **Live today** - `${live}` is the sum of the three live figures in the headings of
  groups 1 to 3, and `${own}` + `${shared}` = `${live}`. `${z}` is the live money of the
  rows that carry the stock note of step 12; the placement rows of group 3 have no ad
  group and cannot be split this way. The last spend of the campaigns that are not live
  is their latest `last_spend_day` of step 12c. Leave a part out when it has nothing to
  say.
- **Coverage** - the shares are over the ad spend of step 4. "${u} is in neither" only
  when the two parts do not add up to that spend. With no automatic campaign write "all
  spend ran in manual campaigns: search terms hold all of it".
- **Negative keywords** - `{n}` counts the campaigns with spend in the judged window,
  `{k}` those of type `sponsoredProducts` with `FIXED` bidding. When `{k}` is above 0
  and the table is empty, add "look in Walmart Connect before you add one".
- **Group 1, the line "All search terms ..."** - `${h}` is the spend of every row of 7a
  with no sales, whatever its bucket; `${l}` and `{m}` come from step 7; `${all}` is
  the two together, and `{pct}` its share of the search term spend of step 6.
- **What you can do** - one sentence. Brand terms and no-action spellings are out of
  the groups before this. The order of the tests, in every group: not live (rule 12) ->
  the keyword itself (rule 9) -> the campaign's row in the table of rule 8, and where
  that row proposes a negative keyword, first the cases of step 9 and rule 14. The first
  that fits decides the sentence. "sells in" (rule 11, group 1 only) and the stock note
  of step 12 are added to it, except on a row that is not live.
- **Sold in the open days** - `${x}` is the spend of those rows in the judged window.
- **Group 2 heading** - `${s}` is the spend of all rows of the group, printed or not.
- **Paid and can carry** - two decimals; three when the two print the same.
- **Brand terms and spellings** - rows that would have been in group 1 or 2, live or
  not. Name up to five brand terms with their money. They are not in the lists above
  them.
- **Group 3** - list the rows with no sales and above break-even; every other row with
  spend of automatic campaigns outside `Search In-grid` goes on the last line of the
  group. `${o}` is all the spend of those placements.
- **Group 4** - list the keywords with no sales and above break-even. The sentence: no
  sales - "pause the keyword or lower its bid"; above break-even - "lower the bid
  towards ${be_cpc}", and when the bid today is already under what the row paid a
  click, add "today's bid is already under what a click cost" (the bid can have been
  lowered since, and dynamic bidding can pay above the bid: do not say which). These
  levers are the keyword's own.
- **Group 5** - list the rows with no sales and above break-even; a row is one item in
  one ad group. After the not-live test, an item that is out of stock or unpublished
  gets "check the stock first (see Cannot sell)" and no bid sentence. Otherwise the
  sentence follows the campaign: automatic on `FIXED` or `DYNAMIC` - "lower the item's
  bid or pause the item in this ad group"; Target ROAS - "the levers are the campaign's
  ROAS goal ({g} today) and pausing the item"; a manual or video campaign - "the bid
  sits on the keywords of this ad group (group 4); the item can be paused"; `Logo` - "no
  item action". One "Cannot sell" line per item that is out of stock or unpublished and
  had spend in the judged window or the open days: add its spend over all its campaigns,
  take the latest `last_spend_day`, and name every campaign with its state. Print the
  product name of the item row with the most spend; the catalog's name only when there
  is no item row.
- **The sentence on fixed bidding** - only when a live row of group 1 sits in a
  Sponsored Products campaign that is not on fixed bidding and is not a spelling of its
  own keyword. A term that sells gets no negative on any bidding strategy.
- **A seller with nothing to report** - a run that reached step 13 with empty groups:
  keep every line and heading, with "none". The report is then short.

## Worked example (illustrative)

Made-up numbers and made-up search terms. A seller of lunch boxes asks where the Walmart
Connect budget goes and gives a break-even ACoS of 25% (ROAS 4.00). The latest day with
data is two days ago, so the judged window is the 60 days that end 16 days ago. Spend in
it: $4,200, in five campaigns: two automatic ones on dynamic bidding, one automatic on
fixed bidding, one manual on fixed bidding, one video campaign. All five are live.

Search terms hold $3,100 (73.8%) of the spend; $1,100 (26.2%) ran outside search results
in the three automatic campaigns. 3,400 term rows exist, 210 of them with 10 clicks or
more. An ad group that sells once in eight clicks has a bar of 24 clicks; one that sells
once in thirty has a bar of 90.

- Group 1: all terms without a sale took $840 (27.1% of the search term spend): $330 on
  22 rows with 10 clicks or more and $510 on 2,300 long-tail rows. Of the 22 rows, 6 are
  listed, $190. The largest, "metal lunch pail" with 61 clicks and $48 in the fixed-bid
  automatic campaign, gets "add it as a negative exact keyword on the ad group"; the
  same term sells in another ad group, and the report says so. "kids bento box", 40
  clicks and $31 in an automatic campaign on dynamic bidding, gets "no negative keyword
  possible on dynamic bidding; the spend can be reached only through the ad group's
  items". One row holds the seller's brand name: $15, on the brand line, not in the
  total. Two rows sold in the open days ($40). 13 rows have fewer clicks than their bar
  ($85). 190 + 15 + 40 + 85 = 330.
- Group 2: 18 rows, $310 over break-even on $1,150 of spend. "lunch box" in the manual
  campaign came through the exact keyword "lunch box": 900 clicks, $430 spend, $1,290
  sales, ACoS 33.3%, $107.50 over. It paid $0.48 a click and can carry $0.36. The
  keyword is itself above break-even, so the sentence is "came through your keyword
  lunch box (exact), which is itself above break-even: see group 4" - never a negative.
- The long tail: 3,190 rows under 10 clicks, $960 spend, $4,700 sales, ACoS 20.4%. As a
  group it is under the break-even: no action row by row, although $510 of it went to
  terms with no sale.
- Group 3: the Carousel placement of one automatic campaign spent $520 for $1,480 of
  sales, ACoS 35.1%: $150 over break-even, and "no setting for this placement alone".
  The Homepage placement had 30 clicks, $14 and no sales, against an account bar of 26
  clicks: $14, "lower the bid multiplier of this placement".
- Total: $664 of $4,200 (15.8%) = $190 + $310 + $164, all of it live. $262 has a lever
  of its own: the negative keywords of the fixed-bid campaigns, the Homepage multiplier
  and the keyword "lunch box". $402 hangs on item bids that also carry spend that is
  fine.
- Group 4 shows the keyword "lunch box" again, with its bid of $0.55, and says that it
  is the same spend. Group 5 shows one item above break-even and one item that was out
  of stock on the catalog day and last spent four days ago.

The report closes with the open days ($980 spend, $4,400 sales so far) and "Nothing was
changed."

## Quality self-check

- Did I name the sales figure (`ad_sales`, 14 days after the click, advertised item plus
  other items of the brand) and the break-even, and say whether the break-even is the
  seller's or assumed?
- Did I end the judged window 14 days before the latest day with data, and print the
  open days on their own line?
- Did I build the total from search term rows and outside-search placement rows only,
  and keep keywords and items out of it?
- Did I check for every automatic campaign that its search term spend equals its
  `Search In-grid` spend?
- Did I compute a click bar per ad group from its own search rate, and one account bar
  for placements and items?
- Did I keep rows under their bar, brand terms and no-action spellings out of the total,
  each on its own line?
- Did I take out the rows that sold in the open days?
- Did I say how much went to terms with no sale in all, the long tail included, and not
  only the rows over their bar?
- Did I read the campaign type and the bidding strategy before writing "negative
  keyword", and write it only for Sponsored Products on fixed bidding?
- Did I take brand terms and no-action spellings out first, then put the not-live test
  before every other sentence in every group, and print the live part of the total and
  the last day the paused campaigns spent?
- Do the figures on the page add up: Total = its three parts, live = the three live
  figures, own + shared = live?
- Did I say how much of the live total has a lever of its own?
- Did I use a row filter, not `having`, for the last day an item spent?
- Did I print the stock with its catalog day, "spent after this day" where it applies,
  and "check the stock first" in place of a bid change for an item without stock?
- Did I say "DataDoe lists no negative keyword" when that table is empty, instead of
  "you have none"?
- Did I print "none" under every empty group?
- Did I avoid every judgement of a term from its text, and every forecast of sales?
- Did I compute ACoS and ROAS from sums, and add before rounding?
- Did I close with "Nothing was changed"?

## Common mistakes

- Telling a seller to add negative keywords to a campaign on dynamic bidding, Target
  ROAS or video. Walmart does not allow it there.
- Calling the spend that has no search term a data gap. In an automatic campaign it is
  the spend outside search results.
- Adding group 4 or group 5 to the total: the same dollars counted twice.
- Calling a term dead after ten clicks in an ad group that sells once in thirty clicks.
- Reading "2 rows with no sales" as "almost nothing went to terms that did not sell":
  most of that spend sits in the long tail, where no single term can be judged.
- Presenting the total as a saving. Most of it can be reached only through a bid that
  also carries good spend.
- Judging the open days: their sales are not all in yet.
- Listing a row as dead that sold last week.
- Proposing a negative for a spelling of an exact keyword. It can silence the keyword.
- Proposing a brand term as a negative, or calling a term irrelevant from its text.
- Reading `ad_sales_same_sku` = 0 as "no sales" when `ad_sales` is above 0.
- Grouping the search term export by keyword or status columns and judging the pieces.
- Recommending a change in a paused campaign, in any group, as if it saved money today.
- Listing a row whose ACoS equals the break-even after rounding.
- Telling the seller to lower the bid of an item that is out of stock.
- Writing "the bid was lowered since": on dynamic bidding a click can cost more than the
  bid.
- Closing with the sentence on fixed bidding when no live row could use a negative.
- Taking the last day an item spent from a `having` on the sum: it returns the last day
  with a row.
- Writing "you have no negative keywords" from an empty table.
- Calling an out-of-stock item's past spend wasted: the catalog shows one day, not the
  day of the click.
- Printing a break-even built from stored cost or commission fields.
- Offering to make the change. This skill reads only.

## Notes

- Read-only. It starts no Action and changes nothing on Walmart. DataDoe has no Walmart
  Connect write Actions today, so the seller applies every change in Walmart Connect.
- Walmart US only. Spend, clicks, sales and orders are Walmart's own figures. The click
  bar, the 10-click floor, the 3-order test, the 14 open days, the 30% default
  break-even, the overspend and the split into own and shared levers are this skill's.
- What Walmart allows (negative keywords on fixed-bid Sponsored Products only, bid
  multipliers per placement, none on Target ROAS) is taken from Walmart's advertising
  documentation as read when this skill was written. Walmart changes these rules:
  when Walmart Connect shows a lever this skill says is missing, Walmart Connect is
  right.
- The rules were built on one advertiser account. Sponsored Brands campaigns, a
  Sponsored Products campaign on fixed bidding with spend, item ids as search terms,
  rows of the negative keyword table and an account of type `WALMART_ADS_ONLY` were not
  seen.
- Outside this skill: Walmart Marketplace Search Engine Marketing (the `walmart_sem_*`
  tables, ads Walmart runs for the seller off Walmart), Walmart Connect Display, budget
  and out-of-budget analysis, bid suggestions per keyword, and total sales next to ad
  sales.
- A DataDoe skill, built on DataDoe `walmart_ads_search_terms_by_campaign_by_date`
  (search terms), `walmart_ads_performance_by_ad_group_by_date` (spend, state and
  bidding strategy), `walmart_ads_placement_by_campaign_by_date` (spend outside search
  results), `walmart_ads_targeting_by_campaign_by_date` (keywords and bids),
  `walmart_ads_performance_by_item_and_date` and `walmart_ads_item_catalog_by_date`
  (advertised items and their stock), `walmart_ads_advertiser_attributes` (brand names)
  and `walmart_ads_negative_keywords`.
