#!/usr/bin/env python3
"""Weekly sync: re-download the 1184 full-rule artifacts from MagicRule
and refresh rules/*.list in this repo.

Reads manifest.json (rule id -> {name, artifacts: [{label, url}]}),
downloads the artifact labelled "完整规则" for each rule, and writes it to
rules/<name>.list only when the content changed. Files that fail to
download are skipped and reported, never deleted. Also checks the public
Surge index for rule ids that are not in the manifest yet; those need a
fresh crawl to obtain links, so they are only reported, not downloaded.

Env: SYNC_LIMIT=N to sync only the first N rules (for testing).
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest.json"
RULES_DIR = ROOT / "rules"
INDEX_URL = "https://magicrule.pages.dev/data/index/Surge.json"
LABEL = "完整规则"
MAX_WORKERS = 8
LIMIT = int(os.environ.get("SYNC_LIMIT", "0") or 0)  # 0 = all rules


def fetch(url, timeout=120):
    """Download a URL with curl (urllib hits IncompleteRead on this host)."""
    result = subprocess.run(
        [
            "curl", "-sS", "--fail",
            "--retry", "3", "--retry-delay", "2",
            "--connect-timeout", "15", "--max-time", str(timeout),
            "-A", "magicrule-surge-sync/1.0",
            url,
        ],
        capture_output=True,
        timeout=timeout + 30,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "curl failed")
    return result.stdout


def sync_one(item):
    rid, rule = item
    name = rule.get("name")
    url = next(
        (a["url"] for a in rule.get("artifacts", []) if a.get("label") == LABEL),
        None,
    )
    if not name or not url:
        return (name or rid, "failed", "no 完整规则 artifact")
    dest = RULES_DIR / f"{name}.list"
    try:
        data = fetch(url)
    except Exception as e:  # noqa: BLE001 - reported, not fatal
        return (name, "failed", f"download failed: {e}")
    if not data.strip().startswith(b"#"):
        return (name, "failed", "downloaded content is not a rule list")
    if dest.exists() and dest.read_bytes() == data:
        return (name, "unchanged", "")
    dest.write_bytes(data)
    return (name, "updated", "")


def check_new_rules(manifest):
    """Best-effort: list rule ids on MagicRule that are not in the manifest."""
    try:
        index = json.loads(fetch(INDEX_URL).decode("utf-8"))
        rules = index.get("rules", []) if isinstance(index, dict) else index
        ids = {r["id"] for r in rules if isinstance(r, dict) and "id" in r}
        return sorted(ids - set(manifest))
    except Exception as e:  # noqa: BLE001 - advisory only
        print(f"index check skipped: {e}", file=sys.stderr)
        return None


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = sorted(manifest.items(), key=lambda kv: kv[1].get("name", ""))
    if LIMIT:
        items = items[:LIMIT]
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(sync_one, items))
    updated = [n for n, s, _ in results if s == "updated"]
    unchanged = [n for n, s, _ in results if s == "unchanged"]
    failed = [(n, w) for n, s, w in results if s == "failed"]
    print(
        f"SYNC total={len(items)} updated={len(updated)} "
        f"unchanged={len(unchanged)} failed={len(failed)}"
    )
    if updated:
        print("updated:", ", ".join(updated))
    if failed:
        print("failed:")
        for name, why in failed:
            print(f"  - {name}: {why}")
    new_ids = check_new_rules(manifest)
    if new_ids:
        print(
            f"NEW RULES on MagicRule not in manifest ({len(new_ids)}): "
            "a fresh crawl is needed to obtain their links: "
            + ", ".join(new_ids)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
