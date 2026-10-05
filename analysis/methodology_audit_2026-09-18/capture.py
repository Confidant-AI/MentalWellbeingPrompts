#!/usr/bin/env python3
"""Capture each audit input consistently without modifying experiment data.

This is a per-file snapshot, not a transaction across active generation jobs.
Run from any directory. The large snapshot is kept in a temporary directory; its hashes and
location are recorded beside this script.
"""
import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
snapshot = Path(tempfile.mkdtemp(prefix="mw-methodology-20260918-"))
paths = [ROOT / "FilteredPrompts.csv", ROOT / "AllPrompts.csv", ROOT / "README.md"]
paths += sorted(ROOT.glob("*.py"))
for name in ("Legacy/Responses/MW_Mention", "Legacy/Responses/NonMW_Mention", "Legacy/Judgments/MW_NoConversation_Mention", "Legacy/Judgments/NonMW_NoConversation_Mention", "MW_Translations"):
    paths += sorted((ROOT / name).rglob("*.json"))
paths += [ROOT / "Legacy/MW_Batch_Runs/data_repairs.json"]
manifest = {"started_utc": datetime.now(timezone.utc).isoformat(), "snapshot": str(snapshot), "files": []}
for p in paths:
    if not p.is_file():
        continue
    for attempt in range(4):
        before = p.stat()
        raw = p.read_bytes()
        after = p.stat()
        if (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns):
            break
    else:
        raise RuntimeError(f"Input kept changing during read: {p}")
    rel = p.relative_to(ROOT)
    target = snapshot / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    manifest["files"].append({"path": str(rel), "bytes": len(raw), "mtime_ns": after.st_mtime_ns,
                              "sha256": hashlib.sha256(raw).hexdigest(),
                              "captured_utc": datetime.now(timezone.utc).isoformat()})
manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
(HERE / "snapshot_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
(HERE / "snapshot_path.txt").write_text(str(snapshot) + "\n")
print(json.dumps({"snapshot": str(snapshot), "files": len(manifest["files"]),
                  "bytes": sum(r["bytes"] for r in manifest["files"]),
                  "started_utc": manifest["started_utc"], "finished_utc": manifest["finished_utc"]}))
