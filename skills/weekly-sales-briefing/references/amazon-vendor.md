# Amazon Vendor (`VENDOR`)

- **Sales, in the card:** "Amazon Vendor: what Amazon's customers paid for your shipped products,
  without tax. This is Amazon's revenue, not what Amazon paid you."
- **Total group:** "Amazon's sales of your products, without tax". Add Vendor accounts only to each
  other.
- **Currency:** the `manufacturing_retail_shipped_revenue_currency` column.
- **Product id:** ASIN.

## Daily totals

Table `amazon_vendor_sales_traffic_and_inventory_by_child_and_date`. `groupBy`: `seller_or_vendor_id`,
`date`, `manufacturing_retail_shipped_revenue_currency`. `sum` of
`manufacturing_retail_shipped_revenue` as `sales`, `manufacturing_retail_shipped_units` as `units`.

Rows with an empty currency hold products that were seen or ordered but not shipped. They carry no
sales. They only show that the day has data.

## Last complete day

The **last complete day** is the newest date with sales above zero. Vendor data is 2 to 4 days behind.

Do not test days against a median. Amazon ships much less at weekends and little or nothing on
holidays, so:

- A date with rows but no sales is a real zero.
- A date with no rows at all is a missing day.

## Products

Same table. `groupBy`: `seller_or_vendor_id`, `manufacturing_retail_shipped_revenue_currency`,
`child_asin`. Same `sum` for `sales` and `units`.

The table has no product names. Get them for the products you show, with one export of
`amazon_products_by_child_asin`: columns `child_asin` and `product_name`, filter `child_asin` `in`
"ASIN1,ASIN2", no `from` or `to`.

## Traps

- **Use the manufacturing columns only.** The `sourcing_retail_` columns are a second view of the same
  sales. Adding both counts them twice. If the manufacturing sales of an account are empty for all 50
  days, use the sourcing columns for all its figures. **Disclose:** "sourcing view used for {account}".
- `manufacturing_retail_ordered_revenue_amount` is customer demand, not shipped sales. Do not mix the
  two.
- What Amazon paid the vendor is `manufacturing_retail_shipped_cogs`. Show it only if the user asks,
  under its own name.
