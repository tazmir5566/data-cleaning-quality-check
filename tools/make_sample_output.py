"""Regenerates docs/sample-output.svg from this repository's own code and synthetic data (no network, no randomness)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.brand_svg import sample_output  # noqa: E402

import json


def data():
    s = json.loads((ROOT / "examples/sample-run/summary.json").read_text(encoding="utf-8"))
    return dict(title="Cleaning run summary", source_note="from examples/sample-run/summary.json",
                stats=[("Records in", s["records_in"]), ("Records out", s["records_out"]), ("Exact duplicates merged", s["exact_duplicates_merged"]), ("Issue groups logged", s["issue_groups"])],
                bars=sorted(s["status_counts"].items(), key=lambda kv: (-kv[1], kv[0])), bars_title="Records by review status")


def build():
    return sample_output(**data())


if __name__ == "__main__":
    (ROOT / "docs" / "sample-output.svg").write_text(build(), encoding="utf-8")
    print("wrote docs/sample-output.svg")
