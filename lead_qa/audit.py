"""Run directories, raw-input preservation and the append-only audit log."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_run_dir(out: Path) -> Path:
    """Create a fresh run directory. Refuses to reuse a non-empty one so raw
    inputs and audit logs from earlier runs can never be overwritten."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} already exists and is not empty; choose a new run directory.")
    (out / "raw").mkdir(parents=True, exist_ok=True)
    return out


def preserve_raw(src: Path, run_dir: Path, name: str | None = None) -> Path:
    """Copy the original input into <run>/raw/ and verify the copy byte-for-byte."""
    dest = Path(run_dir) / "raw" / (name or Path(src).name)
    if dest.exists():
        raise FileExistsError(f"{dest} already exists; raw inputs are never overwritten.")
    shutil.copy2(src, dest)
    if sha256_file(Path(src)) != sha256_file(dest):
        raise RuntimeError("Raw copy does not match the original input.")
    return dest


def append_audit(path: Path, entries: list[dict]) -> None:
    """Append JSON lines. The file is only ever opened in append mode."""
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")


def read_audit(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_csv(path: Path, headers: list[str], rows, exclusive: bool = True) -> None:
    with open(path, "x" if exclusive else "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=headers, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_json(path: Path, obj, exclusive: bool = True) -> None:
    with open(path, "x" if exclusive else "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
