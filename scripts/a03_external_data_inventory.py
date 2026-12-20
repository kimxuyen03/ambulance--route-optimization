"""Inventory externally shared D03/D04 ZIPs without copying source archives into the repo."""
from __future__ import annotations
import hashlib, json, sys, zipfile
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
REQUIRED_D03 = {"cases.json", "scenarios.json", "event_manifest.json", "test_freeze_manifest.json"}
REQUIRED_D04 = {"model.joblib", "d04_model_schema.json", "d03_feature_manifest.json", "feature_extractor.py", "generate_events.py"}

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def inspect(label: str, folder: Path, required: set[str]) -> dict:
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    names = {p.name for p in files}
    matches = {name: [str(p.relative_to(folder)) for p in files if p.name == name] for name in sorted(required)}
    entries = []
    manifest_summaries = {}
    for p in files:
        entry = {"path": str(p.relative_to(folder)), "size_bytes": p.stat().st_size, "sha256": sha256(p)}
        if p.suffix.lower() == ".json" and p.stat().st_size < 2_000_000:
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                entry["json_top_keys"] = list(obj)[:50] if isinstance(obj, dict) else f"array[{len(obj)}]" if isinstance(obj, list) else type(obj).__name__
                if p.name in {"test_freeze_manifest.json", "event_manifest.json", "d04_model_schema.json", "model_schema.json", "schema.json", "d03_feature_manifest.json", "feature_manifest.json"}:
                    manifest_summaries[str(p.relative_to(folder))] = obj
            except Exception as exc:
                entry["json_error"] = str(exc)
        entries.append(entry)
    return {
        "package": label,
        "file_count": len(files),
        "required_files": matches,
        "missing": sorted(name for name in required if name not in names),
        "top_level": sorted(p.name for p in folder.iterdir()) if folder.exists() else [],
        "files": entries,
        "manifest_summaries": manifest_summaries,
    }

def main():
    reports = []
    for label, required in (("D03", REQUIRED_D03), ("D04", REQUIRED_D04)):
        archives = list(ROOT.glob(f"{label.lower()}.zip"))
        if len(archives) != 1:
            raise SystemExit(f"Expected exactly one {label} ZIP in {ROOT}, found {len(archives)}")
        target = ROOT / label.lower()
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archives[0]) as zf:
            bad = zf.testzip()
            if bad:
                raise SystemExit(f"{label} ZIP CRC failure at {bad}")
            zf.extractall(target)
        reports.append(inspect(label, target, required))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(OUT.read_text(encoding="utf-8"))
if __name__ == "__main__":
    main()
