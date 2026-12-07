import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "01-raw-sample-list.csv"
CLEANED = ROOT / "data" / "02-cleaned-sample-list.csv"


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))
