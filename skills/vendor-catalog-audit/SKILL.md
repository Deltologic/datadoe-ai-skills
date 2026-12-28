---
name: vendor-catalog-audit
description: >-
  Audit an Amazon vendor's whole catalog in one pass and rank the gaps by the sales that
  sit on them: listings with no backend keywords, a title over Amazon's 75-character
  cap, fewer than five bullet points or no main image, the listings Amazon itself flags
  with errors, and which best sellers have no A+ content or no Brand Story. Ends with
  the three things to fix first, by money. Reads the vendor listings and the last 30
  days of ordered revenue from DataDoe; changes nothing. Use for "vendor catalog audit",
  "listing gaps", "which listings are missing keywords", "listing errors on my vendor
  account", "A+ coverage", "which products have no A+", "Brand Story coverage",
  "catalog health", or "what should I fix first in my catalog".
metadata:
  author: DataDoe
  check-more-skills-at: https://app.datadoe.com/hub/ai-agents-and-skills
  title: Vendor Catalog Audit
  access: read
  category: Listings & Content
  interface: mcp
  output: report
---

# Vendor Catalog Audit

A vendor's catalog has hundreds of listings, and nobody looks at all of them at once.
This skill does: it checks every listing for four gaps, reads the errors Amazon holds
against each listing, checks A+ content and Brand Story on the best sellers, and puts
the last 30 days of ordered revenue next to all of it. The result is a short list of
what to fix first, by the sales it touches.

It reads only. It writes no listing text, links no A+ content and sends nothing to
Amazon.

## When to use this

- Before a peak or a range review, to see where the catalog is thin.
- After taking over a vendor account, to see what state it is in.
- A vendor manager says "your content is weak" and you want the list.
- Trigger phrases: "catalog audit", "listing gaps", "missing keywords", "listing
  errors", "A+ coverage", "Brand Story coverage", "what do I fix first".

## The framework. Gaps, errors, A+, then money

### 1. The catalog and its sales

- `amazon_vendor_listings` has one row per vendor code and SKU. A listing is one row.
  Give the number of listings, ASINs, vendor codes and brand values.
- **One ASIN, several listings.** An account with more than one vendor code often has
  the same ASIN listed under each. Give the listings per vendor code and the number of
  ASINs with more than one listing. Revenue belongs to the ASIN and is counted once.
- Brands are raw values. Spelling variants of one name are separate values, and some
  listings have none: say so, do not merge them silently. For an ASIN with several
  listings take the brand of the listing that has one.
- An ASIN **sells** when its ordered revenue of the 30 days is above 0. Shares are
  shares of all ordered revenue of those days. A negative total (returns) stays in the
  sum.
- **Sales** are ordered revenue per ASIN from the daily table
  `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`, manufacturing view:
  `manufacturing_retail_ordered_revenue_amount`. Never add the sourcing view to it.
- **The latest 30 days the table holds.** Retail data runs a few days behind. Find the
  latest day with rows first, take the 30 days that end there, and say which days they
  are. The newest day can be partly loaded: say so when it has far fewer ASINs than
  the days before.
- Ordered revenue is what Amazon's customers ordered at Amazon's price. It is not what
  Amazon paid the vendor.
- Days without orders come with an empty currency: add the rows up per ASIN. More than
  one currency: stop and say so.
- An ASIN with sales and no listing row cannot be tested: give those ASINs their own row
  in the gap table, with their revenue, so that the rows add up to the total. The row
  takes every unlisted ASIN whose total is not 0, a negative one too. A listing with no
  ASIN is counted and left out.

### 2. Four gaps

| Gap | Test |
| --- | --- |
| No backend keywords | `generic_keyword` is empty |
| Title over the cap | the title is longer than 75 characters, on a listing that is not media |
| Fewer than five bullet points | fewer than five of `bullet_point_1` to `bullet_point_5` are filled |
| No main image | `main_image_url` is empty |

- **A gap is judged per ASIN.** Amazon shows one product page per ASIN, whatever the
  number of listings behind it. An ASIN has a gap when every one of its listings has
  it: no keywords on any of them, a title over the cap on all of them, fewer than five
  bullet points on each. A field that is filled on one listing counts as filled. Which
  listing Amazon uses is not in the data, so say how many ASINs have keywords, or five
  bullet points, on one listing and not on another.
- **Per gap, two counts:** the listings that have it (the work list) and the ASINs on
  which no listing fills it. Then, for those ASINs: how many sell, the revenue on them
  and its share of the 30 days. With one listing per ASIN the two counts are the same.
- Then one row for the ASINs with at least one gap, one for the ASINs with none, and
  one for the ASINs with sales and no listing. These three add up to the total. The
  four gap rows overlap, because an ASIN can have several gaps. In the first two of
  these rows the listings count is the listings that themselves have a gap, or none.
- **The title.** Amazon's title cap is 75 characters including spaces, for all
  categories except media, enforced from 27 July 2026, and Amazon can rewrite a longer
  title on its own. Measure `listing_name`, the title Amazon shows, and `item_name` when
  it is empty. Say how many are over, and how many of those are over 150. The two
  columns can differ: say how many listings are over the cap by `item_name` only.
- **Media listings are left out of the title test.** The cap does not apply to books,
  music and video. Tell them by `amazon_product_type`: `ABIS_BOOK`, `ABIS_MUSIC`,
  `MUSIC_POPULAR`, `MUSIC_CLASSICAL`, `PHYSICAL_MOVIE`, `PHYSICAL_TV_SERIES`, `VIDEO_DVD`
  and `VIDEO_VHS` are media product types. A media listing has no title gap, whatever
  the length of its title; the other three gaps are tested as usual. Say how many
  listings were left out and name their product types, so the user can see what was
  treated as media. When a product type is unclear, ask or leave it in and say so.
- **The item highlight** (`title_differentiation`) is shown next to the title in search
  results, and Amazon ties it to the cap: its own listing error asks for an item name
  of at most 75 characters "to use item highlights". Count the listings that have one.
  A title inside the cap with no item highlight is room to use, not a gap. That error
  can also sit on a listing whose titles are both inside the cap: say so, the table
  cannot explain it.
- **Revenue on a gap is not money lost.** It is the sales of the ASINs that have the
  gap. Say this once, next to the table.
- **Where the money sits.** When most of a gap's revenue is on a handful of ASINs,
  name them: three products with one bullet point each can be the whole gap.
- **Not gaps, and never reported as such:**
  - **A missing description.** `product_description` is empty on vendor listings while
    the text sits in the listing attributes. The column says nothing.
  - **`listing_is_buyable` false.** It is false on every vendor listing, because Amazon
    publishes no offer for a vendor.

### 3. Amazon's own errors

- A listing has an error when `issues_error_count` is above 0. `issues` holds them: each
  issue has a `code`, a `message`, a `severity`, the `attributeNames` it is about and,
  when Amazon acted on it, `enforcements`.
- Count the listings with at least one issue of severity `ERROR`, and the revenue of
  their ASINs, each ASIN once.
- **Up to five codes,** of the issues with severity `ERROR`, ranked by the revenue on
  their listings, then by the number of listings: Amazon's message, the listings, the
  revenue on them, and the attributes named most often (up to four). The message is in
  the language of the marketplace and carries a SKU, an attribute or a price: give one
  pattern per code, in the user's language. Say how many other codes there are. A
  listing can carry several codes, so the code rows overlap.
- **What Amazon did about it** is in `enforcements.actions` of an issue, as `action`.
  `ATTRIBUTE_SUPPRESSED`: Amazon hides that attribute value. `SEARCH_SUPPRESSED`: the
  product is hidden from search. `LISTING_SUPPRESSED` (also `listing_is_suppressed`) and
  `CATALOG_ITEM_REMOVED`: the product is not shown. Count the listings for each, over
  the issues of every severity in the errors export, and say how many of them are on
  ASINs that sell. A listing can be suppressed by a warning with no error: the errors
  export takes the suppressed listings in for that reason. Listings that carry only
  warnings are not read, so the number of hidden attributes is a floor: say so.
- **Filled, and hidden by Amazon.** A listing whose backend keywords or item highlight
  is filled can still have that attribute hidden (`ATTRIBUTE_SUPPRESSED` on
  `generic_keyword` or `title_differentiation`). The gap test counts the field as
  filled, and the gap table stays as it is. Count these listings and their revenue next
  to the errors, and give the keyword gap a second time with them added: the ASINs
  with no keywords Amazon uses. The fix is the error, not new text.
- When the error that asks for a shorter item name sits on a listing whose own titles
  are inside the cap, look at the other listing of the same ASIN: its `item_name` can
  be the long one.
- A code on many listings that sell nothing is housekeeping: it comes after the codes
  with revenue, whatever its count.

### 4. A+ content and Brand Story on the best sellers

- Take the 30 best-selling ASINs of the same 30 days. An ASIN with no listing has no
  name and no brand: show the ASIN alone.
- Read their publish records with the Action `AMAZON_APLUS_CONTENT_PUBLISH_RECORDS_FIND`.
  It only reads. Check it first with `actions_details_schema_get`: it must be a read
  Action and switched on. When it is off, leave this section out and say where to turn
  it on (Settings > Actions). One Action for all the ASINs, not one per ASIN: `details`
  is `{"asins": [...]}`. Read the result with `actions_get` when it has finished.
- **The result has two lists.** Amazon is asked per ASIN. An ASIN whose lookup worked
  is in `success`, with a `publishRecordList`. An ASIN whose lookup failed is in
  `error`, without one, and the Action then ends as `COMPLETED_WITH_ISSUES`.
- **A failed lookup is "not checked", never "no A+ content".** An ASIN in `error`, or
  in neither list, is shown as not checked, with Amazon's error, and stays out of the
  A+ and Brand Story counts and out of "Fix first". The counts are then "of the <n>
  checked". When the whole Action fails, leave the section out and say why.
- A record says: this content is published on this ASIN, in this marketplace, in this
  language (`locale`). `contentType` `EMC` is A+ content of a vendor, `BrandStory` is a
  Brand Story. An ASIN in `success` with an empty list has nothing published.
- **The language of the marketplace** is the test: `de_DE` on Amazon.de, `en_GB` on
  Amazon.co.uk, `fr_FR`, `it_IT`, `es_ES`, `en_US` on Amazon.com. A marketplace can
  carry versions in several languages; say which one was tested.
- Per ASIN: A+ content in that language, yes or no; Brand Story in that language, yes
  or no. Then the best sellers with no A+ content, with their revenue and their share
  of the revenue of the 30.
- **Per brand:** how many of its best sellers have a Brand Story and how many do not.
  Put spelling variants of one brand into one row here, and say that you did.
  A brand whose products partly have one can link the rest to it. A brand with none on
  its best sellers may need one made first: the test covers the best sellers only.
  The document is the `contentReferenceKey` of the record. When the best sellers of one
  brand carry different Brand Story documents, or share one with another brand, say so.
- **What the records do not show:** what is in the content, when it was published,
  whether it is displayed today, drafts and content waiting for approval, and content
  published from another account. Say so.

### 5. What to fix first

- Put the four gaps and the error codes side by side, by the revenue on them. Name the
  three to fix first and, for each, where to start: the listings that carry most of
  that revenue. When the next candidate is within a point of the third, name it too.
- Add the best sellers with no A+ content when there are any: on a best seller that is
  usually the cheapest fix of all.
- This is where the skill stops. See "What it does not do" for the write steps.

## What it does not do

- **Change anything.** No listing text, no images, no A+ links.
- **Write the missing keywords or bullet points.** Ask for them after the audit; they
  must come from what the listing itself states.
- **Images and A+ content:** use the Listing Images & A+ Updater.
- **Say whether a keyword brings traffic.** Amazon gives vendors no search query data.
- **Tell what changed last week.** The listings table is the state of today.
- **Seller accounts.** Use the Suppressed & Inactive Listings Check and the Listing
  Optimizer.

## Configuration

- MCP base: `https://mcp.datadoe.com/mcp/v1`
- **One vendor account per run,** by the exact name the user gives. Read only.
- **Export rules:** each `exports_create` call needs `limit` and `outputType`; use CSV.
  Look the table up with `exports_sources_get` and take `id`, `enabled`,
  `requiresDatePeriod` and `exportRowLimits` (`exports_source_get` lists the columns when
  a name is rejected). An export whose `rowCount` equals its `limit` is cut off: read
  the rest with `skip`. In a grouped export `columns` holds the groupBy fields and the
  aliases of the aggregations. Fetch a file with `exports_raw_url_get` and download it;
  the listings and the errors files are too large to read inline.
- **Keep the exports small.** The listings table has long text and two large JSON
  columns. The gap flags come from a grouped export with counts, which leaves the
  keywords, the bullet points and the description out. Never export `attributes`: it is
  several kilobytes per listing.
- **Best sellers:** 30 by default, at most 50 (the limit of one Action).
- **Work it out in code** when the catalog has more than a few dozen listings.

### The exports

| For | Source | Request |
| --- | --- | --- |
| the listings, with gap flags | Vendor Listings (`amazon_vendor_listings`) | `groupBy ["sku", "vendor_code", "child_asin", "brand", "amazon_product_type", "listing_name", "item_name", "title_differentiation", "listing_is_suppressed"]`; `count` of `generic_keyword`, of `main_image_url` and of each of `bullet_point_1` to `bullet_point_5`; `max` of `issues_error_count`. A count is 1 when the field is filled and 0 when it is empty. |
| the days with sales | Sales, Traffic & Inventory by ASIN & Date (`amazon_vendor_sales_traffic_and_inventory_by_child_and_date`) | the last 45 days; `groupBy ["date"]`; `countDistinct` of `child_asin`, `sum` of `manufacturing_retail_ordered_revenue_amount` |
| the sales | the same table | the 30 days; `groupBy ["child_asin", "manufacturing_retail_ordered_revenue_currency"]`; `sum` of `manufacturing_retail_ordered_revenue_amount` and of `manufacturing_retail_ordered_units` |
| the errors | Vendor Listings | filter `issues_error_count` above 0 or `listing_is_suppressed` true (combinator `or`); `sku`, `vendor_code`, `child_asin`, `issues_error_count`, `listing_is_suppressed`, `issues`. The `issues` column is large: save the file and read it in code. |

## Step-by-step workflow (MCP-native)

1. `sellers_and_vendors_list` -> the vendor account, by its exact name, and its
   marketplace. A seller account: stop.
2. The listings with gap flags. Count listings, ASINs, vendor codes, brands.
3. The days with sales; pick the latest 30; the sales per ASIN.
4. The gap table, the "at least one gap" row, and the listings that carry each gap's
   revenue.
5. The errors: listings with an error, the five codes, the enforcements.
6. The 30 best sellers; the publish records in one read Action; A+ and Brand Story per
   ASIN and per brand.
7. The three things to fix first.
8. Report (output format below), with the per-listing table as a file.

## Output format

Lead with two or three sentences: how many ASINs have at least one gap, how much of
the revenue sits on them, and the one thing that stands out.

```
VENDOR CATALOG AUDIT - <account> (<marketplace>) - <date>
<n> listings, <n> ASINs, <n> vendor codes, <n> brand values (<n> listings with no brand).
(with several vendor codes: <code> <n> listings, <code> <n> listings; <n> ASINs have more than one listing)
Sales: <first day> to <last day>, <amount> ordered revenue, <n> ASINs with sales.

GAPS
Gap | Listings | ASINs where no listing fills it | Of them selling | Revenue on them | Share
Title over 75 characters | <n> | <n> | <n> | <amount> | <share>
No backend keywords | <n> | <n> | <n> | <amount> | <share>
Fewer than five bullet points | <n> | <n> | <n> | <amount> | <share>
No main image | <n> | <n> | <n> | <amount> | <share>
At least one of the four | <n> | <n> | <n> | <amount> | <share>
No gap | <n> | <n> | <n> | <amount> | <share>
Sales on ASINs with no listing | - | <n> | <n> | <amount> | <share>
Revenue on a gap is the sales of the ASINs that have it, not money lost.
(with media listings: <n> media listings (<product types>) are left out of the title test: the cap does not apply to them)
(with several listings per ASIN: <n> ASINs have keywords under one vendor code and none under another)
Item highlight: <n> listings have one; <n> more have a title inside the cap and none.

AMAZON'S ERRORS
<n> listings with at least one error, <amount> revenue on them (<share>).
<code> | <message, one pattern> | <n> listings | <amount> | <attributes named most>
<n> other codes on <n> listings.
Hidden attributes on at least <n> listings; <n> hidden from search; <n> suppressed, <n> removed from the catalog; <n> of these listings are on ASINs that sell.
Filled and hidden by Amazon: backend keywords on <n> listings (<amount>), item highlight on <n> (<amount>).
With them, <n> ASINs have no keywords Amazon uses: <amount> (<share>).

A+ AND BRAND STORY - the <n> best sellers, <amount>, <share> of the 30-day revenue
A+ content in <language>: <n> of <n> checked. Brand Story: <n> of <n> checked.
(with failed lookups: Not checked, the lookup failed: <ASIN> <name> | #<rank> | <amount> | <Amazon's error>)
No A+ content: <ASIN> <name> | #<rank> | <amount> | <share of the best sellers' revenue>
Brand | Best sellers | With a Brand Story | Without
<brand> | <n> | <n> | <n>

FIX FIRST
1. <what> - <n> ASINs (<n> listings), <amount> (<share>). Start with <the listings that carry it>.
2. ...
3. ...
```

- Below the block, under "About the data": the days the sales cover and whether the
  newest day looks partly loaded, ASINs with sales and no listing, listings with no
  ASIN, brand spelling variants, what the publish records do not show.
- The 15 best-selling ASINs with their gaps can follow as a second table when the user
  asks for the detail. Cut product names at about 60 characters.
- The per-listing table goes into a file: vendor code, SKU, ASIN, brand, product type,
  title and its length, the four gap flags, the error count, the 30-day revenue of the
  ASIN and the
  number of listings on that ASIN. The revenue of an ASIN with two listings is on both
  rows: say that the column must not be added up.

## Worked example (illustrative)

A vendor with 400 listings on 360 ASINs and 120,000 of ordered revenue in the 30 days.
40 ASINs are listed under two vendor codes.

- 150 listings have no backend keywords. On 120 ASINs no listing has any: 35 of them
  sell, with 30,000 of revenue, 25%. On 25 more ASINs one vendor code has keywords and
  the other has none: they are not in the gap, and the answer says there are 25.
- 60 listings have fewer than five bullet points, with 18,000 of revenue. 16,000 of it
  is on three products with one bullet point each, so the answer names those three.
- 90 listings carry an Amazon error. The most common code is on 70 listings with 2,000
  of revenue; the second is on 8 listings with 14,000. The second leads.
- Of the 30 best sellers, 27 have A+ content in the marketplace language and 11 have a
  Brand Story. One brand has a Brand Story on 4 of its 9 best sellers: the other 5 can
  be linked to it.

Fix first: the keywords on the 35 products that sell, the bullet points on three
products, and the error on the 8 listings.

## Quality self-check

- Is every figure about one vendor account and one marketplace?
- Do the sales cover the latest 30 days the table holds, and are the days stated?
- Is the revenue of an ASIN with several listings counted once, and is a gap judged
  per ASIN?
- Do "at least one gap", "no gap" and "no listing" add up to the total?
- Does the answer say that revenue on a gap is not money lost?
- Is the description left out of the gaps, and `listing_is_buyable` ignored?
- Are the error codes ranked by revenue, with one message pattern each?
- Was the publish-records Action checked as a read Action before it was started, and
  started once?
- Is every best seller whose lookup failed shown as not checked, and out of the counts?
- Are media listings left out of the title test, and counted?
- Does the answer say which language was tested and what the records do not show?
- Do the three fixes name the listings to start with?

## Common mistakes

- Exporting the whole listings table with `attributes`. It is megabytes for a few
  hundred listings.
- Reporting "no description" for nearly every listing, from an empty column.
- Reporting every listing as not buyable.
- Adding the four gap rows up, or letting "at least one gap" and "no gap" overlap.
- Counting a gap per listing on an account with two vendor codes: the revenue of an
  ASIN that has keywords under one code lands on the keyword gap.
- Leaving out the keywords that are filled and hidden by Amazon. They are not in the
  gap, and they do not work either.
- Calling the revenue on a gap lost revenue.
- Ranking error codes by the number of listings.
- Reading "30 days" from today when the table ends three days ago.
- Taking A+ content in any language for A+ content in the marketplace language.
- Starting one Action per ASIN.
- Reporting a best seller as having no A+ content when its lookup failed.
- Counting a long book, music or video title as a gap. The cap does not apply to media.
- Merging brand spellings without saying so.

## Notes

- Tables: `amazon_vendor_listings`,
  `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`.
- Action: `AMAZON_APLUS_CONTENT_PUBLISH_RECORDS_FIND` (read).
- The listings table keeps the first five bullet points only, and its title and bullet
  points fall back to the catalog when the listing has none.
