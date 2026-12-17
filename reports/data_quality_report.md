# Data Quality Report: Pakistan E-commerce Orders (2016-2018)

This report is written automatically by `python run_pipeline.py`. All numbers
below come from the latest run.

## 1. The dataset

- **What it is:** order lines from one of Pakistan's largest e-commerce stores,
  July 2016 to August 2018. One row is one product inside one order.
- **Published by:** CHISEL Lab, Lahore University of Management Sciences (LUMS),
  author Zeeshan-ul-hassan Usmani. Also on Kaggle as "Pakistan's Largest
  E-Commerce Dataset".
- **Where I got it:** Pakistan Open Data Portal,
  https://opendata.com.pk/dataset/pakistan-largest-ecommerce-dataset
- **Licence:** not stated on the portal page. Because of this I do not include the
  raw file in the repository; the pipeline downloads it.
- **Size:** 1,048,575 raw rows, 582,553 rows after cleaning.

## 2. Before and after at a glance

| Check | Before | After |
|---|---|---|
| Rows | 1,048,575 | 582,553 |
| Columns | 26 | 24 |
| Completely blank rows | 464,051 | 0 |
| Completely empty columns | 5 | 0 |
| Missing cells (% of non-blank rows) | 22.43 | 3.39 |
| Exact duplicate rows | 194 | 0 |
| Test orders | 1,777 | 0 |
| Different status values | 17 | 15 |
| Different payment method values | 18 | 18 |
| Status groups for analysis | - | 5 |
| Payment groups for analysis | - | 6 |
| Different category values | 17 | 16 |
| Different commission codes | 7,228 | 5,794 |
| Date formats in use | 4 | 1 |
| SKUs with extra spaces | 4,260 | 0 |

![Rows after each step](figures/rows_funnel.png)

## 3. Cleaning steps and the reason for each

| # | What I did | Why | Rows dropped | Values changed |
|---|---|---|---|---|
| 1 | Dropped 5 unnamed empty columns | They have no header and no values in any row; they come from the spreadsheet the data was exported from. | 0 | 5 |
| 2 | Dropped rows where every cell is empty | These rows hold no order at all (no ID, date or product), so there is nothing to keep or repair. | 464,051 | 0 |
| 3 | Dropped Working Date, Year, Month, M-Y and FY | Working Date is identical to created_at in every row (the code checks this and stops if it ever changes), and the other four are just parts of created_at written in other formats. I rebuild year, month and fiscal year from the one clean date so they can never disagree. | 0 | 5 |
| 4 | Renamed columns to short snake_case names | Removes the spaces in names like ' MV ' and makes each name say what the column holds (e.g. increment_id -> order_id). | 0 | 0 |
| 5 | Turned '\N', '#N/A', '#REF!', '-' and blanks into missing values; trimmed spaces | '\N' is a database null, '#N/A' and '#REF!' are Excel errors and '-' is how Excel shows zero in the MV column. Pandas only treats a cell as missing if it really is empty, so these would be counted as real values otherwise. | 0 | 1,073,239 |
| 6 | Parsed order_date (M/D/YYYY) and customer_since (YYYY-M) into ISO dates | The file mixes four date styles. Parsing with an exact format means a wrong date stops the pipeline instead of being guessed. Unparseable customer_since values: 0. | 0 | 584,524 |
| 7 | Converted money and quantity columns to numbers | line_value was text like ' 1,950 ' with commas and spaces. Where MV showed '-' the price is 0, so the value is 0, not missing. order_id stays text because 9 IDs end in '-1'. | 0 | 0 |
| 8 | Grouped 15 order statuses into completed / cancelled / refunded / open / unknown | Several statuses mean the same outcome (e.g. 'refund' and 'order_refunded'). The original status is kept next to the group so nothing is lost. | 0 | 19 |
| 9 | Lower-cased payment methods and grouped them into 6 payment types | Names mix capital and small letters ('Easypay', 'easypay_voucher', 'Easypay_MA'), and 18 methods are too many to compare. Grouping makes questions like cash on delivery vs mobile wallet easy to answer. Unmapped methods: 0. | 0 | 0 |
| 10 | Filled missing category with 'Unknown' | The rows are real orders, so I keep them, but they should be easy to filter out in category analysis. | 0 | 8,014 |
| 11 | Standardised sales commission codes (upper case, no dashes or spaces) | The same code is written several ways, e.g. 'C-MUX-33202' and 'CMUX33202', or 'R-Guj-51944' and 'R-GUJ-51944'. | 0 | 89,707 |
| 12 | Dropped test orders (SKUs like 'test-product-00') | These were placed by the shop's staff to test the website. They are not customer sales and would inflate order counts. | 1,777 | 0 |
| 13 | Dropped exact duplicate rows (same in every column except item_id) | Same order, product, price, quantity, status, customer and date. Quantity already counts multiple units, so a second identical line is a double entry. The first copy is kept. | 194 | 0 |
| 14 | Added year, month, fiscal_year (July-June) and three warning flags | Flags mark rows that are odd but not clearly wrong (internal payments, negative totals, free items). I keep them and let the analysis decide. | 0 | 2,474 |

## 4. Rows dropped

| Why the rows were removed | Rows | Share of raw rows |
|---|---|---|
| Dropped rows where every cell is empty | 464,051 | 44.26% |
| Dropped test orders (SKUs like 'test-product-00') | 1,777 | 0.17% |
| Dropped exact duplicate rows (same in every column except item_id) | 194 | 0.02% |
| Total | 466,022 | 44.44% |

Blank rows have no ID, so they are only counted. Every other removed row is listed
with its item_id and reason in `data/processed/dropped_rows.csv`.

## 5. Missing values per column

Counted on non-blank rows only, so the 464k empty rows do not hide the real gaps.

| Column | Missing before | Missing after |
|---|---|---|
| item_id | 0 (0.0%) | 0 (0.0%) |
| status | 19 (0.0%) | 15 (0.0%) |
| created_at -> order_date | 0 (0.0%) | 0 (0.0%) |
| sku | 20 (0.0%) | 20 (0.0%) |
| price | 0 (0.0%) | 0 (0.0%) |
| qty_ordered | 0 (0.0%) | 0 (0.0%) |
| grand_total -> order_grand_total | 0 (0.0%) | 0 (0.0%) |
| increment_id -> order_id | 0 (0.0%) | 0 (0.0%) |
| category_name_1 -> category | 8,014 (1.37%) | 0 (0.0%) |
| sales_commission_code -> commission_code | 476,174 (81.46%) | 474,266 (81.41%) |
| discount_amount | 0 (0.0%) | 0 (0.0%) |
| payment_method | 0 (0.0%) | 0 (0.0%) |
| Working Date | 0 | column dropped (redundant) |
| BI Status -> bi_status | 1 (0.0%) | 1 (0.0%) |
| MV -> line_value | 2,232 (0.38%) | 0 (0.0%) |
| Year | 0 | column dropped (redundant) |
| Month | 0 | column dropped (redundant) |
| Customer Since -> customer_since | 11 (0.0%) | 11 (0.0%) |
| M-Y | 0 | column dropped (redundant) |
| FY | 0 | column dropped (redundant) |
| Customer ID -> customer_id | 11 (0.0%) | 11 (0.0%) |

![Missing values before and after](figures/missing_before_after.png)

Why some columns still have gaps:

- **commission_code** is only used when a sales agent was involved, so most orders
  have none. Missing is the correct value here.
- **customer_since / customer_id**: 11 rows had `#N/A`. I could not recover them.
- **sku** and **status**: a handful of rows; kept so order totals stay complete.

## 6. How categories were standardised

### Order status

| Raw status | Rows | Group after cleaning |
|---|---|---|
| complete | 233,685 | completed |
| canceled | 201,249 | cancelled |
| received | 77,290 | completed |
| order_refunded | 59,529 | refunded |
| refund | 8,050 | refunded |
| cod | 2,859 | open |
| paid | 1,159 | open |
| closed | 494 | refunded |
| payment_review | 57 | open |
| pending | 48 | open |
| processing | 33 | open |
| holded | 31 | open |
| (blank) | 15 | unknown |
| fraud | 10 | cancelled |
| pending_paypal | 7 | open |
| exchange | 4 | completed |
| (\N) | 4 | unknown |

![Status groups](figures/status_groups.png)

### Payment method

| Raw payment method | Rows | Group after cleaning |
|---|---|---|
| cod | 271,960 | cash_on_delivery |
| Payaxis | 97,641 | card_or_bank |
| Easypay | 82,900 | card_or_bank |
| jazzwallet | 35,145 | mobile_wallet |
| easypay_voucher | 31,176 | voucher |
| bankalfalah | 23,065 | card_or_bank |
| jazzvoucher | 15,633 | voucher |
| Easypay_MA | 14,028 | mobile_wallet |
| customercredit | 7,555 | store_credit |
| apg | 1,758 | card_or_bank |
| ublcreditcard | 882 | card_or_bank |
| cashatdoorstep | 732 | cash_on_delivery |
| mcblite | 723 | mobile_wallet |
| mygateway | 669 | card_or_bank |
| internetbanking | 472 | card_or_bank |
| productcredit | 125 | internal |
| marketingexpense | 45 | internal |
| financesettlement | 15 | internal |

### Warning flags (rows kept, but marked)

| Flag | Rows | Meaning |
|---|---|---|
| flag_internal_payment | 172 | Paid with an internal account (product credit, marketing expense, finance settlement), so probably not a normal customer sale. |
| flag_negative_amount | 78 | Order total or discount below zero; usually a discount bigger than the order. |
| flag_zero_price | 2,224 | Price is 0, e.g. a free gift or bundle item. |

## 7. Checks the clean data passed

- [x] item_id is unique
- [x] no exact duplicate rows
- [x] every order_date is between 2016-07-01 and 2018-08-31
- [x] status_group only has known groups
- [x] every payment method has a group
- [x] every category is a known category
- [x] qty_ordered is at least 1
- [x] price is never negative
- [x] no test orders left
- [x] one customer and one date per order

## 8. What I did not change, and why

- order_grand_total is a total for the whole order, repeated on every line of that order. It must not be added up line by line; use line_value for item-level sales.
- Very large prices (up to Rs 1,012,626) and quantities (up to 1,000) are kept. They look unusual but I cannot prove they are wrong, so I leave the decision to each analysis instead of deleting them here.
- The meaning of bi_status (Gross / Net / Valid) is not documented by the publisher, so I left it as it is.
- 11 rows have no customer_id. The orders are real, so I kept them.
- Grouping payment methods (for example, putting Payaxis, APG and MyGateway with card and bank payments) is based on what the names mean in Pakistan; the original method is kept next to the group so anyone can regroup.
- The original publisher does not state a licence on the Pakistan Open Data Portal page, so this repository does not include the raw file; the pipeline downloads it.

## 9. How to reproduce

```
pip install -r requirements.txt
python run_pipeline.py
```
