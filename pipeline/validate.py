"""Checks the clean data must pass. If any fails, the pipeline stops."""
from . import config


def validate(df):
    checks = {
        "item_id is unique": df["item_id"].is_unique,
        "no exact duplicate rows": not df.drop(columns="item_id").duplicated().any(),
        "every order_date is between 2016-07-01 and 2018-08-31":
            df["order_date"].between("2016-07-01", "2018-08-31").all(),
        "status_group only has known groups":
            df["status_group"].isin(["completed", "cancelled", "refunded", "open", "unknown"]).all(),
        "every payment method has a group": df["payment_group"].notna().all(),
        "every category is a known category": df["category"].isin(config.ALLOWED_CATEGORIES).all(),
        "qty_ordered is at least 1": (df["qty_ordered"] >= 1).all(),
        "price is never negative": (df["price"] >= 0).all(),
        "no test orders left": not df["sku"].str.contains(
            config.TEST_SKU_PATTERN, case=False, regex=True).fillna(False).any(),
        "one customer and one date per order": (
            df.groupby("order_id")[["customer_id", "order_date"]].nunique(dropna=False).max().max() == 1),
    }
    for name, ok in checks.items():
        print(f"[validate] {'PASS' if ok else 'FAIL'}  {name}")
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise SystemExit(f"Validation failed: {failed}")
    return checks
