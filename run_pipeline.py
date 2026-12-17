"""Rerun the whole project from the raw data with one command:

    python run_pipeline.py

Steps: download raw data -> measure quality -> clean -> validate ->
measure quality again -> write the report.
"""
import argparse
import time

import pandas as pd

from pipeline import config
from pipeline.clean import clean
from pipeline.download import fetch_raw
from pipeline.quality import CLEAN_NAMES, RAW_NAMES, profile
from pipeline.report import write_reports
from pipeline.validate import validate


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-url", default=config.RAW_URL,
                        help="where to download the raw zip from (default: official portal)")
    parser.add_argument("--force-download", action="store_true",
                        help="download again even if the raw file is already there")
    args = parser.parse_args()
    start = time.time()

    raw_path = fetch_raw(args.raw_url, force=args.force_download)
    # Read everything as text so nothing is changed silently while loading.
    raw = pd.read_csv(raw_path, dtype=str, keep_default_na=False)
    print(f"[load] {len(raw):,} rows x {raw.shape[1]} columns")

    before, before_cols = profile(raw, "before", RAW_NAMES)
    clean_df, log = clean(raw)
    checks = validate(clean_df)
    after, after_cols = profile(clean_df, "after", CLEAN_NAMES)

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(config.CLEAN_FILE, index=False)
    pd.DataFrame(log.dropped, columns=["item_id", "reason"]).to_csv(config.DROPPED_FILE, index=False)
    print(f"[save] {config.CLEAN_FILE.relative_to(config.ROOT)} ({len(clean_df):,} rows)")

    write_reports(raw, clean_df, before, after, before_cols, after_cols, log, checks)
    print(f"[done] finished in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
