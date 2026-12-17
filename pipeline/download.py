"""Step 0: get the raw CSV, exactly as published, into data/raw/."""
import hashlib
import io
import shutil
import urllib.request
import zipfile

import pandas as pd

from . import config


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_raw(url=config.RAW_URL, force=False):
    """Download and unzip the raw file, unless it is already there."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = config.RAW_FILE
    if target.exists() and not force:
        print(f"[download] raw file already present: {target.name}")
    else:
        print(f"[download] downloading {url}")
        try:
            with urllib.request.urlopen(url, timeout=300) as resp:
                payload = resp.read()
        except Exception as err:  # network problems, moved file, etc.
            raise SystemExit(
                "Could not download the raw data.\n"
                f"Reason: {err}\n"
                "Download archive.zip by hand from "
                "https://opendata.com.pk/dataset/pakistan-largest-ecommerce-dataset "
                f"and put the CSV inside it at: {target}"
            )
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if len(csvs) != 1:
                raise SystemExit(f"Expected one CSV in the zip, found: {csvs}")
            with zf.open(csvs[0]) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
        print(f"[download] saved {target}")

    check_raw(target)
    return target


def check_raw(path):
    """Make sure the file is the dataset I expect before cleaning it."""
    digest = sha256(path)
    if digest == config.RAW_SHA256:
        print("[download] checksum matches the version this pipeline was built on")
    else:
        print("[download] WARNING: checksum differs from the version I used. "
              "Checking the columns instead.")
    header = list(pd.read_csv(path, nrows=0).columns)
    missing = [c for c in config.EXPECTED_COLUMNS if c not in header]
    if missing:
        raise SystemExit(f"Raw file is missing expected columns: {missing}")
