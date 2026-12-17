# Pakistan E-commerce Orders: Reproducible Data Cleaning Pipeline

This project turns a very messy real dataset, about half a million order lines
from one of Pakistan's largest online stores (July 2016 to August 2018), into a
clean table that is ready for analysis. All cleaning is done by code, so anyone
can rebuild the clean data from the raw file with one command.

## Run it

```bash
pip install -r requirements.txt
python run_pipeline.py
```

That one command:

1. downloads the raw data from the Pakistan Open Data Portal (if it is not
   already in `data/raw/`) and checks it is the expected file,
2. measures data quality on the raw file,
3. runs the 14 cleaning steps,
4. runs 10 validation checks (the pipeline stops if any check fails),
5. measures data quality again and writes the before/after report.

It takes about half a minute on a normal laptop. Running it again gives the same
result every time.

If the download link ever stops working, download `archive.zip` by hand from the
[dataset page](https://opendata.com.pk/dataset/pakistan-largest-ecommerce-dataset),
put the CSV inside it in `data/raw/`, and run the command again.

## The dataset

| | |
|---|---|
| Name | Pakistan Largest Ecommerce Dataset |
| Published by | CHISEL Lab, LUMS (author Zeeshan-ul-hassan Usmani); also on Kaggle as "Pakistan's Largest E-Commerce Dataset" |
| Source used | Pakistan Open Data Portal: https://opendata.com.pk/dataset/pakistan-largest-ecommerce-dataset |
| Licence | Not stated on the portal page. Because of that, this repo does not include the raw file; the pipeline downloads it. |
| Raw size | 1,048,575 rows x 26 columns (106.5 MB CSV) |
| One row is | one product inside one customer order |

### Why I chose it

It has every kind of problem this brief asks about, and they are real, not added
on purpose:

- **Blank rows and columns:** 464,051 completely empty rows and 5 unnamed empty
  columns, left over from a spreadsheet export.
- **Many ways of writing "missing":** `\N` (database null), `#N/A` and `#REF!`
  (Excel errors), `-` and empty cells.
- **Inconsistent categories:** 17 status values for what is really 5 outcomes,
  payment methods written with mixed capitals, the same sales commission code
  written several ways (`C-MUX-33202` and `CMUX33202`).
- **Duplicates:** 194 rows that are exact copies of another row except for the ID.
- **Mixed date formats:** `7/1/2016`, `2016-7`, `7-2016` and `FY17` in the same file.
- **Numbers stored as text:** values like `" 1,950 "` with commas and spaces.
- **Test data:** 1,777 orders for products like `test-product-00` placed by
  staff while testing the website.

It is also a good base for later analysis (sales around 11.11 and Ramadan,
cancellations by payment method, and so on).

## Cleaning decisions and why

| # | What the code does | Why |
|---|---|---|
| 1 | Drops the 5 unnamed empty columns | No header and no values anywhere |
| 2 | Drops the 464,051 completely blank rows | No order information to keep or repair |
| 3 | Drops `Working Date`, `Year`, `Month`, `M-Y`, `FY` | They repeat `created_at` in other formats (the code checks `Working Date` is identical and stops if not). Year, month and fiscal year are rebuilt from one clean date so they can never disagree |
| 4 | Renames columns to clear snake_case names | Removes spaces like `" MV "`; `increment_id` becomes `order_id`, `MV` becomes `line_value` |
| 5 | Turns `\N`, `#N/A`, `#REF!`, `-` and blanks into real missing values; trims spaces | Otherwise pandas counts them as real values |
| 6 | Parses dates with an exact format into ISO (`YYYY-MM-DD`, `YYYY-MM`) | One date style; a bad date stops the pipeline instead of being guessed |
| 7 | Converts price, quantity, discount and totals to numbers | They were text with commas and spaces. `-` in MV means 0 (price is 0), not missing. `order_id` stays text because 9 IDs end in `-1` |
| 8 | Adds `status_group`: completed / cancelled / refunded / open / unknown | 15 statuses mean 5 outcomes (`refund` and `order_refunded` are the same thing; in this kind of shop system `closed` means refunded). Original status is kept |
| 9 | Lower-cases payment methods and adds `payment_group` (6 groups) | Mixed capitals, and 18 methods are too many to compare. Original method is kept |
| 10 | Fills missing category with `Unknown` | Real orders, so kept, but easy to filter |
| 11 | Standardises commission codes (upper case, no dashes or spaces) | The same code was written in several ways: 7,228 spellings become 5,794 codes |
| 12 | Drops 1,777 test orders | Staff test products, not real sales. The pattern is narrow on purpose so real products like "Blood Test" kits or a "Test" cricket ball are not removed |
| 13 | Drops 194 exact duplicates (keeps the first copy) | Same order, product, price, quantity, status, customer and date; quantity already counts multiple units, so a second line is a double entry |
| 14 | Adds `year`, `month`, `fiscal_year` (July to June, like Pakistan's) and 3 warning flags | Flags mark odd rows I did not delete: internal payments, negative totals, zero prices |

The full reasons are in `reports/cleaning_log.csv` and in the report.

## Rows dropped

| Reason | Rows |
|---|---|
| Completely blank rows | 464,051 |
| Test orders | 1,777 |
| Exact duplicates | 194 |
| **Total** | **466,022 of 1,048,575** |

Result: **582,553 clean rows** (99.7% of the rows that had any data). Every dropped
row except the blank ones is listed with its `item_id` and reason in
`data/processed/dropped_rows.csv`.

## What is in the repo

```
run_pipeline.py          the one command
pipeline/
  config.py              file paths, download link and every mapping/rule
  download.py            downloads and checks the raw file
  quality.py             data quality measurements (used before and after)
  clean.py               the 14 cleaning steps, each logged with its reason
  validate.py            10 checks the clean data must pass
  report.py              writes the report and charts
reports/
  data_quality_report.md / .pdf   before/after data quality report
  cleaning_log.csv                one row per step: what, why, rows dropped
  quality_summary.json            before/after numbers
  figures/                        charts used in the report
data/raw/                downloaded raw file (not stored in git)
data/processed/          clean CSV and dropped_rows.csv (not stored in git)
```

## Clean data at a glance

| Check | Before | After |
|---|---|---|
| Rows | 1,048,575 | 582,553 |
| Missing cells (non-blank rows) | 22.43% | 3.39% |
| Duplicate rows | 194 | 0 |
| Test orders | 1,777 | 0 |
| Date formats | 4 | 1 |

Most of the remaining missing cells are in `commission_code`, which is only
filled when a sales agent was involved, so a missing value is correct there.

## Things to know before analysing

- `order_grand_total` is the total of the whole order, repeated on each line.
  Do not add it up line by line; use `line_value` (price x quantity) instead.
- Very high prices and quantities are kept, not deleted, because I could not
  prove they are wrong.
- The meaning of `bi_status` (Gross / Net / Valid) is not documented, so it is
  left as it is.
