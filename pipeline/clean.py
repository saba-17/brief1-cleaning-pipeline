"""Every cleaning step, in order. Each step writes one line to the cleaning log
with what it did, why, and how many rows/values it touched."""
import pandas as pd

from . import config


class Log:
    def __init__(self):
        self.rows = []
        self.dropped = []  # (item_id, reason) for every real row I remove

    def add(self, step, action, reason, before, after, changed=None):
        self.rows.append({
            "step": step,
            "action": action,
            "reason": reason,
            "rows_before": before,
            "rows_after": after,
            "rows_dropped": before - after,
            "values_changed": changed if changed is not None else 0,
        })
        print(f"[clean] {step:>2}. {action}  (rows {before:,} -> {after:,}"
              + (f", values changed {changed:,}" if changed else "") + ")")

    def frame(self):
        return pd.DataFrame(self.rows)


def to_missing(series):
    """Turn every missing-value marker into a real missing value."""
    s = series.astype("string").str.strip()
    return s.mask(s.isin(config.MISSING_MARKERS))


def clean(raw):
    log = Log()
    df = raw.copy()
    n = len(df)

    # 1. Empty columns: the CSV has 5 unnamed columns with nothing in them.
    empty_cols = [c for c in df.columns if c.startswith("Unnamed")
                  and df[c].astype("string").str.strip().fillna("").eq("").all()]
    df = df.drop(columns=empty_cols)
    log.add(1, f"Dropped {len(empty_cols)} unnamed empty columns",
            "They have no header and no values in any row; they come from the "
            "spreadsheet the data was exported from.", n, len(df), changed=len(empty_cols))

    # 2. Fully blank rows: also a spreadsheet export leftover.
    blank = df.apply(lambda s: s.astype("string").str.strip().fillna("").eq("")).all(axis=1)
    n = len(df)
    df = df[~blank].copy()
    log.add(2, "Dropped rows where every cell is empty",
            "These rows hold no order at all (no ID, date or product), so there is "
            "nothing to keep or repair.", n, len(df))

    # 3. Redundant date columns.
    if not (df["created_at"] == df["Working Date"]).all():
        raise SystemExit("Working Date no longer matches created_at; review step 3.")
    df = df.drop(columns=config.REDUNDANT_DATE_COLUMNS)
    log.add(3, "Dropped Working Date, Year, Month, M-Y and FY",
            "Working Date is identical to created_at in every row (the code "
            "checks this and stops if it ever changes), and the other four are just parts of created_at "
            "written in other formats. I rebuild year, month and fiscal year from "
            "the one clean date so they can never disagree.", len(df), len(df),
            changed=len(config.REDUNDANT_DATE_COLUMNS))

    # 4. Clear column names.
    df = df.rename(columns=config.RENAME)
    log.add(4, "Renamed columns to short snake_case names",
            "Removes the spaces in names like ' MV ' and makes each name say what "
            "the column holds (e.g. increment_id -> order_id).", len(df), len(df))

    # 5. Missing markers -> real missing values; trim spaces.
    before_missing = df.isna().sum().sum()
    text_cols = list(df.columns)
    changed = 0
    for col in text_cols:
        old = df[col].astype("string")
        new = to_missing(old)
        changed += int(((old != new) | (old.isna() != new.isna())).fillna(True).sum())
        df[col] = new
    log.add(5, r"Turned '\N', '#N/A', '#REF!', '-' and blanks into missing values; trimmed spaces",
            r"'\N' is a database null, '#N/A' and '#REF!' are Excel errors and '-' is "
            "how Excel shows zero in the MV column. Pandas only treats a cell as "
            "missing if it really is empty, so these would be counted as real "
            "values otherwise.", len(df), len(df), changed=changed)

    # 6. Dates: one format (ISO), parsed strictly.
    df["order_date"] = pd.to_datetime(df["order_date"], format="%m/%d/%Y", errors="raise")
    cs = pd.to_datetime(df["customer_since"], format="%Y-%m", errors="coerce")
    bad_cs = int(cs.isna().sum() - df["customer_since"].isna().sum())
    df["customer_since"] = cs.dt.strftime("%Y-%m")
    log.add(6, "Parsed order_date (M/D/YYYY) and customer_since (YYYY-M) into ISO dates",
            "The file mixes four date styles. Parsing with an exact format means a "
            "wrong date stops the pipeline instead of being guessed. "
            f"Unparseable customer_since values: {bad_cs}.", len(df), len(df),
            changed=int(df["order_date"].notna().sum()))

    # 7. Numbers.
    df["line_value"] = df["line_value"].str.replace(",", "", regex=False)
    df.loc[df["line_value"].isna() & (df["price"] == "0"), "line_value"] = "0"
    for col in ["price", "discount_amount", "order_grand_total", "line_value"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df["qty_ordered"] = pd.to_numeric(df["qty_ordered"], errors="raise").astype("Int64")
    df["item_id"] = pd.to_numeric(df["item_id"], errors="raise").astype("Int64")
    df["customer_id"] = pd.to_numeric(df["customer_id"], errors="raise").astype("Int64")
    log.add(7, "Converted money and quantity columns to numbers",
            "line_value was text like ' 1,950 ' with commas and spaces. Where MV "
            "showed '-' the price is 0, so the value is 0, not missing. order_id "
            "stays text because 9 IDs end in '-1'.", len(df), len(df))

    # 8. Status.
    df["status"] = df["status"].str.lower()
    df["status_group"] = df["status"].map(config.STATUS_GROUPS).fillna("unknown")
    log.add(8, "Grouped 15 order statuses into completed / cancelled / refunded / open / unknown",
            "Several statuses mean the same outcome (e.g. 'refund' and "
            "'order_refunded'). The original status is kept next to the group so "
            "nothing is lost.", len(df), len(df),
            changed=int(df["status_group"].eq("unknown").sum()))

    # 9. Payment method.
    df["payment_method"] = df["payment_method"].str.lower()
    df["payment_group"] = df["payment_method"].map(config.PAYMENT_GROUPS)
    unmapped = int(df["payment_group"].isna().sum())
    log.add(9, "Lower-cased payment methods and grouped them into 6 payment types",
            "Names mix capital and small letters ('Easypay', 'easypay_voucher', "
            "'Easypay_MA'), and 18 methods are too many to compare. Grouping makes "
            "questions like cash on delivery vs mobile wallet easy to answer. "
            f"Unmapped methods: {unmapped}.", len(df), len(df))

    # 10. Category.
    n_unknown = int(df["category"].isna().sum())
    df["category"] = df["category"].fillna("Unknown")
    log.add(10, "Filled missing category with 'Unknown'",
            "The rows are real orders, so I keep them, but they should be easy to "
            "filter out in category analysis.", len(df), len(df), changed=n_unknown)

    # 11. Commission code.
    old = df["commission_code"]
    df["commission_code"] = old.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    log.add(11, "Standardised sales commission codes (upper case, no dashes or spaces)",
            "The same code is written several ways, e.g. 'C-MUX-33202' and "
            "'CMUX33202', or 'R-Guj-51944' and 'R-GUJ-51944'.", len(df), len(df),
            changed=int((old != df["commission_code"]).fillna(False).sum()))

    # 12. Test orders.
    n = len(df)
    is_test = df["sku"].str.contains(config.TEST_SKU_PATTERN, case=False, regex=True).fillna(False)
    log.dropped += [(i, "test order (staff test product)") for i in df.loc[is_test, "item_id"]]
    df = df[~is_test].copy()
    log.add(12, "Dropped test orders (SKUs like 'test-product-00')",
            "These were placed by the shop's staff to test the website. They are "
            "not customer sales and would inflate order counts.", n, len(df))

    # 13. Exact duplicates.
    n = len(df)
    cols = [c for c in df.columns if c != "item_id"]
    dup = df.duplicated(subset=cols, keep="first")
    log.dropped += [(i, "exact duplicate of another row") for i in df.loc[dup, "item_id"]]
    df = df[~dup].copy()
    log.add(13, "Dropped exact duplicate rows (same in every column except item_id)",
            "Same order, product, price, quantity, status, customer and date. "
            "Quantity already counts multiple units, so a second identical line is "
            "a double entry. The first copy is kept.", n, len(df))

    # 14. Derived columns and flags.
    df["year"] = df["order_date"].dt.year
    df["month"] = df["order_date"].dt.month
    fy_end = df["order_date"].dt.year + (df["order_date"].dt.month >= 7).astype(int)
    df["fiscal_year"] = "FY" + fy_end.astype(str)
    df["flag_internal_payment"] = df["payment_group"].eq("internal")
    df["flag_negative_amount"] = (df["order_grand_total"] < 0) | (df["discount_amount"] < 0)
    df["flag_zero_price"] = df["price"].eq(0)
    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")
    flagged = int(df[["flag_internal_payment", "flag_negative_amount", "flag_zero_price"]].any(axis=1).sum())
    log.add(14, "Added year, month, fiscal_year (July-June) and three warning flags",
            "Flags mark rows that are odd but not clearly wrong (internal payments, "
            "negative totals, free items). I keep them and let the analysis decide.",
            len(df), len(df), changed=flagged)

    order = ["item_id", "order_id", "order_date", "year", "month", "fiscal_year",
             "customer_id", "customer_since", "status", "status_group", "sku",
             "category", "price", "qty_ordered", "line_value", "discount_amount",
             "order_grand_total", "payment_method", "payment_group",
             "commission_code", "bi_status", "flag_internal_payment",
             "flag_negative_amount", "flag_zero_price"]
    return df[order].reset_index(drop=True), log
