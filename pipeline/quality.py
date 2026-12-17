"""Data quality measurements, run on the raw data and again on the clean data."""
import re

import pandas as pd

from . import config


def _missing_mask(df):
    """True where a cell has no real value (NaN or a missing-value marker)."""
    mask = df.isna()
    for col in df.columns:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            stripped = df[col].astype("string").str.strip()
            mask[col] = mask[col] | stripped.isin(config.MISSING_MARKERS).fillna(False)
    return mask


def profile(df, stage, names):
    """Measure the same quality checks for any stage.

    `names` maps a logical name (status, payment, ...) to the column name used
    at that stage, because the raw and clean files use different headers.
    """
    miss = _missing_mask(df)
    id_col = names["item_id"]
    other_cols = [c for c in df.columns if c != id_col]
    blank_rows = int(miss.all(axis=1).sum())
    nonblank = df[~miss.all(axis=1)]
    nb_miss = miss[~miss.all(axis=1)]

    def distinct(logical):
        col = names[logical]
        return int(nonblank[col].dropna().nunique())

    sku = nonblank[names["sku"]].astype("string")
    test_rows = int(sku.str.contains(config.TEST_SKU_PATTERN, case=False, regex=True).fillna(False).sum())

    summary = {
        "stage": stage,
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "fully_blank_rows": blank_rows,
        "fully_empty_columns": int(nb_miss.all(axis=0).sum()) if len(nonblank) else int(df.shape[1]),
        "missing_cells_in_non_blank_rows": int(nb_miss.values.sum()),
        "missing_cell_pct_in_non_blank_rows": round(100 * nb_miss.values.mean(), 2) if len(nonblank) else 0.0,
        "duplicate_rows_ignoring_item_id": int(nonblank.duplicated(subset=other_cols).sum()),
        "distinct_status_values": distinct("status"),
        "distinct_payment_values": distinct("payment"),
        "distinct_category_values": distinct("category"),
        "distinct_commission_codes": distinct("commission"),
        "test_order_rows": test_rows,
        "date_formats_in_use": len(names["date_formats"]),
        "sku_with_extra_spaces": int((sku != sku.str.strip()).fillna(False).sum()),
    }
    for logical in ("status_group", "payment_group"):
        if logical in df.columns:
            summary[logical.replace("_group", "_groups")] = int(df[logical].nunique())
    per_column = nb_miss.sum().rename("missing").to_frame()
    per_column["missing_pct"] = (100 * per_column["missing"] / max(len(nonblank), 1)).round(2)
    return summary, per_column


RAW_NAMES = {
    "item_id": "item_id",
    "status": "status",
    "payment": "payment_method",
    "category": "category_name_1",
    "commission": "sales_commission_code",
    "sku": "sku",
    # created_at/Working Date: M/D/YYYY, Customer Since: YYYY-M,
    # M-Y: M-YYYY, FY: FY17 style
    "date_formats": ["M/D/YYYY", "YYYY-M", "M-YYYY", "FYyy"],
}

CLEAN_NAMES = {
    "item_id": "item_id",
    "status": "status",
    "payment": "payment_method",
    "category": "category",
    "commission": "commission_code",
    "sku": "sku",
    "date_formats": ["YYYY-MM-DD / YYYY-MM (ISO)"],
}


def snake(name):
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
