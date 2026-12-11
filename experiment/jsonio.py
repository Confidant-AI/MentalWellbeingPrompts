"""Read and write the corpus record files, which are stored gzip-compressed.

Responses/, Masked/ and Judgments/ keep each record list as <name>.json.gz:
the UTF-8 JSON text the experiment always wrote, compressed with gzip. On
11 Dec 2026 this took the 4,059 corpus files from 15.95 GB to 2.23 GB. The
suffix of a path decides its format: a .gz path goes through gzip, any other
path is plain JSON, so an explicit --output-json run.json writes plain JSON.

Readers accept either name of a file: X.json finds X.json.gz and the other
way round. The .json paths in data/record_overrides.json and
analysis/human_eval/key.csv therefore still open, and so do files written
before the switch. A file present under both names is an error.

    python -m experiment.jsonio compress [DIR ...]

converts every X.json under the given folders (default: Responses, Masked,
Judgments) to X.json.gz, checks that X.json.gz decompresses to the same
bytes, and only then deletes X.json.
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

GZ = ".gz"
# zlib's default level. Level 9 shrinks the corpus little more and writes slower.
LEVEL = 6
DATA_DIRS = ("Responses", "Masked", "Judgments")
WORKSPACE = Path(__file__).resolve().parents[1]


def is_gz(path) -> bool:
    return str(path).endswith(GZ)


def other_name(path) -> Path:
    """X.json.gz for X.json; X.json for X.json.gz."""
    path = Path(path)
    return path.with_name(path.name[: -len(GZ)]) if is_gz(path) else path.with_name(path.name + GZ)


def logical_name(path) -> str:
    """The path as a string without .gz: the name data/record_overrides.json keys files by."""
    text = str(path)
    return text[: -len(GZ)] if is_gz(text) else text


def find(path) -> Path | None:
    """The file that holds `path` under either name, or None. Both names present raises."""
    path = Path(path)
    alt = other_name(path)
    here, there = path.exists(), alt.exists()
    if here and there:
        raise FileExistsError(
            f"{path} and {alt.name} both exist; keep one "
            "(python -m experiment.jsonio compress folds a .json into its .json.gz)."
        )
    if here:
        return path
    return alt if there else None


def exists(path) -> bool:
    return find(path) is not None


def gzip_bytes(data: bytes) -> bytes:
    # mtime=0 and no file name in the header, so the same records always give the
    # same bytes and rewriting an unchanged file leaves git nothing to commit.
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=LEVEL, mtime=0) as handle:
        handle.write(data)
    return buffer.getvalue()


def read_text(path) -> str:
    found = find(path)
    if found is None:
        raise FileNotFoundError(f"{path} does not exist under either name (.json or .json.gz).")
    data = found.read_bytes()
    return (gzip.decompress(data) if is_gz(found) else data).decode("utf-8")


def load(path) -> Any:
    return json.loads(read_text(path))


def write_text(path, text: str) -> None:
    """Write `text` to `path` atomically: a .tmp file beside it, then a rename."""
    path = Path(path)
    alt = other_name(path)
    if alt.exists():
        raise FileExistsError(f"{alt} exists; convert or remove it before writing {path.name}.")
    data = text.encode("utf-8")
    if is_gz(path):
        data = gzip_bytes(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def check_output(path) -> None:
    """Stop a run before any work when its output exists under the other name.

    A run resumes only from the name it writes, so it would start that file over
    and then fail at its first checkpoint.
    """
    alt = other_name(path)
    if alt.exists():
        raise FileExistsError(
            f"{alt} exists; run `python -m experiment.jsonio compress` first, "
            f"so this run resumes from {Path(path).name}."
        )


def dump(obj: Any, path, **kwargs) -> None:
    """Write json.dumps(obj, **kwargs) to `path`."""
    write_text(path, json.dumps(obj, **kwargs))


def compress_file(path: Path) -> tuple[int, int]:
    """X.json -> X.json.gz, byte-checked, then X.json deleted. Returns the sizes before and after."""
    raw = path.read_bytes()
    target = other_name(path)
    if target.exists():
        if gzip.decompress(target.read_bytes()) != raw:
            raise ValueError(f"{path} and {target.name} hold different records; resolve by hand.")
        path.unlink()  # X.json was a leftover copy of X.json.gz
        return len(raw), target.stat().st_size
    packed = gzip_bytes(raw)
    if gzip.decompress(packed) != raw:
        raise ValueError(f"{path}: gzip round trip changed the bytes; left as it was.")
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_bytes(packed)
    tmp.replace(target)
    path.unlink()
    return len(raw), len(packed)


def compress_tree(folders, jobs: int | None = None) -> int:
    files = sorted(p for folder in folders for p in Path(folder).rglob("*.json") if p.is_file())
    if not files:
        print("no .json files to convert")
        return 0
    before = after = 0
    failures = []
    with ProcessPoolExecutor(max_workers=jobs or os.cpu_count()) as pool:
        futures = {pool.submit(compress_file, path): path for path in files}
        for n, (future, path) in enumerate(futures.items(), 1):
            try:
                raw, packed = future.result()
            except Exception as error:  # noqa: BLE001 -- report every file that failed, convert the rest
                failures.append(f"{path}: {error}")
                continue
            before += raw
            after += packed
            if n % 500 == 0:
                print(f"  {n}/{len(files)} files", flush=True)
    done = len(files) - len(failures)
    print(f"converted {done} files: {before / 1e9:.2f} GB -> {after / 1e9:.2f} GB")
    for line in failures:
        print(f"  FAILED {line}")
    return 1 if failures else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    compress = sub.add_parser("compress", help="convert X.json to X.json.gz under the given folders")
    compress.add_argument("folders", nargs="*", default=[str(WORKSPACE / d) for d in DATA_DIRS])
    compress.add_argument("--jobs", type=int, default=None, help="parallel workers (default: one per CPU)")
    args = parser.parse_args(argv)
    return compress_tree(args.folders, args.jobs)


if __name__ == "__main__":
    sys.exit(main())
