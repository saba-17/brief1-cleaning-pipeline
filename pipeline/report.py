"""Writes the before/after data quality report (Markdown + PDF) and charts."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
import pandas as pd  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,  # noqa: E402
                                Spacer, Table, TableStyle)

from . import config  # noqa: E402

SUMMARY_LABELS = [
    ("rows", "Rows"),
    ("columns", "Columns"),
    ("fully_blank_rows", "Completely blank rows"),
    ("fully_empty_columns", "Completely empty columns"),
    ("missing_cell_pct_in_non_blank_rows", "Missing cells (% of non-blank rows)"),
    ("duplicate_rows_ignoring_item_id", "Exact duplicate rows"),
    ("test_order_rows", "Test orders"),
    ("distinct_status_values", "Different status values"),
    ("distinct_payment_values", "Different payment method values"),
    ("status_groups", "Status groups for analysis"),
    ("payment_groups", "Payment groups for analysis"),
    ("distinct_category_values", "Different category values"),
    ("distinct_commission_codes", "Different commission codes"),
    ("date_formats_in_use", "Date formats in use"),
    ("sku_with_extra_spaces", "SKUs with extra spaces"),
]

KNOWN_LIMITS = [
    "order_grand_total is a total for the whole order, repeated on every line of "
    "that order. It must not be added up line by line; use line_value for item-level "
    "sales.",
    "Very large prices (up to Rs 1,012,626) and quantities (up to 1,000) are kept. "
    "They look unusual but I cannot prove they are wrong, so I leave the decision "
    "to each analysis instead of deleting them here.",
    "The meaning of bi_status (Gross / Net / Valid) is not documented by the "
    "publisher, so I left it as it is.",
    "11 rows have no customer_id. The orders are real, so I kept them.",
    "Grouping payment methods (for example, putting Payaxis, APG and MyGateway with "
    "card and bank payments) is based on what the names mean in Pakistan; the "
    "original method is kept next to the group so anyone can regroup.",
    "The original publisher does not state a licence on the Pakistan Open Data "
    "Portal page, so this repository does not include the raw file; the pipeline "
    "downloads it.",
]


def _fmt(v):
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def _figures(raw, clean_df, before_cols, after_cols, log_df):
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    paths = {}

    # 1. Row funnel
    steps = log_df[log_df["rows_dropped"] > 0]
    labels = ["Raw file"] + [a.split("(")[0].replace("Dropped ", "").strip()[:38] for a in steps["action"]]
    counts = [int(log_df["rows_before"].iloc[0])] + list(steps["rows_after"])
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.barh(labels[::-1], counts[::-1], color="#3b6ea5")
    for i, c in enumerate(counts[::-1]):
        ax.text(c, i, f" {c:,}", va="center", fontsize=8)
    ax.set_xlabel("Rows remaining")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_title("Rows after each step that removes rows")
    ax.set_xlim(0, max(counts) * 1.2)
    fig.tight_layout()
    paths["funnel"] = config.FIGURES_DIR / "rows_funnel.png"
    fig.savefig(paths["funnel"], dpi=150)
    plt.close(fig)

    # 2. Missing % before vs after for columns kept
    rows = []
    for raw_col, new_col in config.RENAME.items():
        b = float(before_cols.loc[raw_col, "missing_pct"])
        a = float(after_cols.loc[new_col, "missing_pct"])
        if b or a:
            rows.append((new_col, b, a))
    m = pd.DataFrame(rows, columns=["column", "before", "after"]).set_index("column")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    m.plot.barh(ax=ax, color=["#c0504d", "#3b6ea5"])
    ax.set_xlabel("% of non-blank rows missing")
    ax.set_title("Missing values per column, before and after cleaning")
    fig.tight_layout()
    paths["missing"] = config.FIGURES_DIR / "missing_before_after.png"
    fig.savefig(paths["missing"], dpi=150)
    plt.close(fig)

    # 3. Status groups after cleaning
    g = clean_df["status_group"].value_counts()
    fig, ax = plt.subplots(figsize=(8, 2.8))
    ax.bar(g.index, g.values, color="#3b6ea5")
    for i, v in enumerate(g.values):
        ax.text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=8)
    ax.set_title("Order lines per status group after cleaning (15 raw statuses -> 5 groups)")
    fig.tight_layout()
    paths["status"] = config.FIGURES_DIR / "status_groups.png"
    fig.savefig(paths["status"], dpi=150)
    plt.close(fig)
    return paths


def _tables(raw, clean_df, before, after, before_cols, after_cols, log_df):
    summary = pd.DataFrame(
        [(label, _fmt(before.get(k, "-")), _fmt(after.get(k, "-"))) for k, label in SUMMARY_LABELS],
        columns=["Check", "Before", "After"])

    total = int(log_df["rows_before"].iloc[0])
    dropped = log_df[log_df["rows_dropped"] > 0][["action", "rows_dropped"]].copy()
    dropped["share_of_raw_rows"] = (100 * dropped["rows_dropped"] / total).round(2).astype(str) + "%"
    dropped.loc[len(dropped)] = ["Total", int(dropped["rows_dropped"].sum()),
                                 f"{100 * dropped['rows_dropped'].sum() / total:.2f}%"]
    dropped.columns = ["Why the rows were removed", "Rows", "Share of raw rows"]

    miss_rows = []
    for raw_col in before_cols.index:
        if raw_col.startswith("Unnamed"):
            continue
        new_col = config.RENAME.get(raw_col)
        b = before_cols.loc[raw_col]
        if new_col is None:
            miss_rows.append((raw_col.strip(), f"{int(b['missing']):,}", "column dropped (redundant)"))
        else:
            a = after_cols.loc[new_col]
            name = new_col if raw_col.strip() == new_col else f"{raw_col.strip()} -> {new_col}"
            miss_rows.append((name,
                              f"{int(b['missing']):,} ({b['missing_pct']}%)",
                              f"{int(a['missing']):,} ({a['missing_pct']}%)"))
    missing = pd.DataFrame(miss_rows, columns=["Column", "Missing before", "Missing after"])

    nonblank = raw[raw["item_id"].str.strip() != ""]
    s = nonblank["status"].str.strip().replace({"": "(blank)", r"\N": r"(\N)"})
    st = s.value_counts().rename_axis("Raw status").reset_index(name="Rows")
    st["Group after cleaning"] = st["Raw status"].map(config.STATUS_GROUPS).fillna("unknown")

    p = nonblank["payment_method"].str.strip()
    pm = p.value_counts().rename_axis("Raw payment method").reset_index(name="Rows")
    pm["Group after cleaning"] = pm["Raw payment method"].str.lower().map(config.PAYMENT_GROUPS)

    flags = pd.DataFrame([
        ("flag_internal_payment", int(clean_df["flag_internal_payment"].sum()),
         "Paid with an internal account (product credit, marketing expense, finance "
         "settlement), so probably not a normal customer sale."),
        ("flag_negative_amount", int(clean_df["flag_negative_amount"].sum()),
         "Order total or discount below zero; usually a discount bigger than the order."),
        ("flag_zero_price", int(clean_df["flag_zero_price"].sum()),
         "Price is 0, e.g. a free gift or bundle item."),
    ], columns=["Flag", "Rows", "Meaning"])
    steps = log_df[["step", "action", "reason", "rows_dropped", "values_changed"]].copy()
    steps.columns = ["#", "What I did", "Why", "Rows dropped", "Values changed"]
    return summary, dropped, missing, st, pm, steps, flags


def _md_table(df):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(_fmt(v).replace("|", "/") for v in row) + " |")
    return "\n".join(lines)


def _write_markdown(t, paths, raw_rows, clean_rows, checks):
    summary, dropped, missing, st, pm, steps, flags = t
    md = f"""# Data Quality Report: Pakistan E-commerce Orders (2016-2018)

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
- **Size:** {raw_rows:,} raw rows, {clean_rows:,} rows after cleaning.

## 2. Before and after at a glance

{_md_table(summary)}

![Rows after each step](figures/rows_funnel.png)

## 3. Cleaning steps and the reason for each

{_md_table(steps)}

## 4. Rows dropped

{_md_table(dropped)}

Blank rows have no ID, so they are only counted. Every other removed row is listed
with its item_id and reason in `data/processed/dropped_rows.csv`.

## 5. Missing values per column

Counted on non-blank rows only, so the 464k empty rows do not hide the real gaps.

{_md_table(missing)}

![Missing values before and after](figures/missing_before_after.png)

Why some columns still have gaps:

- **commission_code** is only used when a sales agent was involved, so most orders
  have none. Missing is the correct value here.
- **customer_since / customer_id**: 11 rows had `#N/A`. I could not recover them.
- **sku** and **status**: a handful of rows; kept so order totals stay complete.

## 6. How categories were standardised

### Order status

{_md_table(st)}

![Status groups](figures/status_groups.png)

### Payment method

{_md_table(pm)}

### Warning flags (rows kept, but marked)

{_md_table(flags)}

## 7. Checks the clean data passed

""" + "\n".join(f"- [x] {k}" for k in checks) + """

## 8. What I did not change, and why

""" + "\n".join(f"- {x}" for x in KNOWN_LIMITS) + """

## 9. How to reproduce

```
pip install -r requirements.txt
python run_pipeline.py
```
"""
    (config.REPORTS_DIR / "data_quality_report.md").write_text(md, encoding="utf-8")


def _pdf_table(df, widths, font=7):
    style = getSampleStyleSheet()["BodyText"].clone("cell", fontSize=font, leading=font + 2)
    data = [[Paragraph(f"<b>{c}</b>", style) for c in df.columns]]
    for row in df.itertuples(index=False):
        data.append([Paragraph(_fmt(v).replace("&", "&amp;").replace("<", "&lt;"), style) for v in row])
    tbl = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce6f1")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return tbl


def _write_pdf(t, paths, raw_rows, clean_rows, checks):
    summary, dropped, missing, st, pm, steps, flags = t
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    h1, h2 = ss["Title"], ss["Heading2"]
    story = [
        Paragraph("Data Quality Report: Pakistan E-commerce Orders (2016-2018)", h1),
        Paragraph(
            "Order lines from one of Pakistan's largest e-commerce stores, July 2016 to "
            "August 2018 (one row = one product in one order). Published by CHISEL Lab, "
            "LUMS (author Zeeshan-ul-hassan Usmani) on the Pakistan Open Data Portal "
            "(opendata.com.pk) and Kaggle. Licence: not stated on the portal page, so "
            "the raw file is downloaded by the pipeline rather than stored in the repo. "
            f"Raw rows: {raw_rows:,}. Clean rows: {clean_rows:,}. Rebuild everything "
            "with: <font face='Courier'>python run_pipeline.py</font>", body),
        Spacer(1, 8),
        Paragraph("1. Before and after at a glance", h2),
        _pdf_table(summary, [8, 4, 4], font=8),
        Spacer(1, 6),
        Image(str(paths["funnel"]), width=14 * cm, height=5.6 * cm),
        Paragraph("2. Rows dropped", h2),
        _pdf_table(dropped, [10, 3, 3], font=8),
        Paragraph("Every removed row except the blank ones is listed with its item_id "
                  "and reason in data/processed/dropped_rows.csv.", body),
        Paragraph("3. Cleaning steps and the reason for each", h2),
        _pdf_table(steps, [0.7, 4.5, 8.6, 1.6, 1.6]),
        PageBreak(),
        Paragraph("4. Missing values per column (non-blank rows)", h2),
        _pdf_table(missing, [6, 5, 5]),
        Spacer(1, 6),
        Image(str(paths["missing"]), width=16 * cm, height=6.4 * cm),
        Paragraph("commission_code is only filled when a sales agent was involved, so "
                  "missing is the correct value for most orders.", body),
        PageBreak(),
        Paragraph("5. Order status: raw values and their groups", h2),
        _pdf_table(st, [5, 3, 5]),
        Spacer(1, 6),
        Image(str(paths["status"]), width=16 * cm, height=5.6 * cm),
        Paragraph("6. Payment method: raw values and their groups", h2),
        _pdf_table(pm, [5, 3, 5]),
        Paragraph("Warning flags (rows kept, but marked)", h2),
        _pdf_table(flags, [4, 2, 10]),
        Paragraph("7. Checks the clean data passed", h2),
    ]
    story += [Paragraph(f"PASS: {k}", body) for k in checks]
    story.append(Paragraph("8. What I did not change, and why", h2))
    story += [Paragraph(f"- {x}", body) for x in KNOWN_LIMITS]
    SimpleDocTemplate(str(config.REPORTS_DIR / "data_quality_report.pdf"), pagesize=A4,
                      leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                      bottomMargin=1.8 * cm, title="Data Quality Report").build(story)


def write_reports(raw, clean_df, before, after, before_cols, after_cols, log, checks):
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    log_df = log.frame()
    log_df.to_csv(config.REPORTS_DIR / "cleaning_log.csv", index=False)
    with open(config.REPORTS_DIR / "quality_summary.json", "w") as f:
        json.dump({"before": before, "after": after}, f, indent=2)
    paths = _figures(raw, clean_df, before_cols, after_cols, log_df)
    t = _tables(raw, clean_df, before, after, before_cols, after_cols, log_df)
    _write_markdown(t, paths, len(raw), len(clean_df), checks)
    _write_pdf(t, paths, len(raw), len(clean_df), checks)
    print("[report] wrote reports/data_quality_report.md and .pdf")
