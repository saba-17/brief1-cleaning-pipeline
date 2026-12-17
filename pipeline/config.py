"""All settings and cleaning rules in one place, so every decision is easy to find."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RAW_FILE = RAW_DIR / "Pakistan Largest Ecommerce Dataset.csv"
CLEAN_FILE = PROCESSED_DIR / "pakistan_ecommerce_clean.csv"
DROPPED_FILE = PROCESSED_DIR / "dropped_rows.csv"

# Official download (Pakistan Open Data Portal, published by CHISEL Lab, LUMS).
RAW_URL = (
    "https://opendata.com.pk/dataset/a6a52e2b-c209-4f9f-8b99-eb67ef33d04e/"
    "resource/7395e1d0-c02b-4e1d-abb8-84ae52681ffb/download/archive.zip"
)
# SHA-256 of the CSV I worked with (106,513,675 bytes). Used only as a check.
RAW_SHA256 = "aa1344e8dde4f2ea9038eaafeaf908acbb54e6eee7783837d567be093bdd528e"

EXPECTED_COLUMNS = [
    "item_id", "status", "created_at", "sku", "price", "qty_ordered", "grand_total",
    "increment_id", "category_name_1", "sales_commission_code", "discount_amount",
    "payment_method", "Working Date", "BI Status", " MV ", "Year", "Month",
    "Customer Since", "M-Y", "FY", "Customer ID",
]

# Text that means "no value" in this file (database nulls and Excel errors).
MISSING_MARKERS = {"", r"\N", "#N/A", "#REF!", "-"}

# Clear names for the columns I keep.
RENAME = {
    "item_id": "item_id",
    "status": "status",
    "created_at": "order_date",
    "sku": "sku",
    "price": "price",
    "qty_ordered": "qty_ordered",
    "grand_total": "order_grand_total",
    "increment_id": "order_id",
    "category_name_1": "category",
    "sales_commission_code": "commission_code",
    "discount_amount": "discount_amount",
    "payment_method": "payment_method",
    "BI Status": "bi_status",
    " MV ": "line_value",
    "Customer Since": "customer_since",
    "Customer ID": "customer_id",
}

# Columns that only repeat information already in created_at.
REDUNDANT_DATE_COLUMNS = ["Working Date", "Year", "Month", "M-Y", "FY"]

# Order status -> simple outcome group. Status names follow Magento shop
# software, where "closed" means the order was refunded.
STATUS_GROUPS = {
    "complete": "completed",
    "received": "completed",
    "exchange": "completed",
    "canceled": "cancelled",
    "fraud": "cancelled",
    "order_refunded": "refunded",
    "refund": "refunded",
    "closed": "refunded",
    "pending": "open",
    "processing": "open",
    "holded": "open",
    "payment_review": "open",
    "pending_paypal": "open",
    "cod": "open",
    "paid": "open",
}

PAYMENT_GROUPS = {
    "cod": "cash_on_delivery",
    "cashatdoorstep": "cash_on_delivery",
    "jazzwallet": "mobile_wallet",
    "easypay_ma": "mobile_wallet",
    "mcblite": "mobile_wallet",
    "easypay_voucher": "voucher",
    "jazzvoucher": "voucher",
    "payaxis": "card_or_bank",
    "easypay": "card_or_bank",
    "bankalfalah": "card_or_bank",
    "ublcreditcard": "card_or_bank",
    "internetbanking": "card_or_bank",
    "apg": "card_or_bank",
    "mygateway": "card_or_bank",
    "customercredit": "store_credit",
    "productcredit": "internal",
    "marketingexpense": "internal",
    "financesettlement": "internal",
}

# SKUs made by the shop's staff to test the website, not real products.
# Written narrowly on purpose: real products such as "SKMT_Blood Test" or a
# "Test Star Cricket Ball" must NOT match.
TEST_SKU_PATTERN = (
    r"\btest[-_ ]?product|\btest_tcsconnect|\btest bundle|\btest hazir product"
    r"|ahadtest|product_margin_test"
)

ALLOWED_CATEGORIES = {
    "Mobiles & Tablets", "Men's Fashion", "Women's Fashion", "Appliances",
    "Superstore", "Beauty & Grooming", "Soghaat", "Others", "Home & Living",
    "Entertainment", "Health & Sports", "Kids & Baby", "Computing",
    "School & Education", "Books", "Unknown",
}
