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
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest.json"
RULES_DIR = ROOT / "rules"
INDEX_URL = "https://magicrule.pages.dev/data/index/Surge.json"
LABEL = "完整规则"

# 站点是 Cloudflare Pages，对同源突发请求会直接回 503。VPS 自建 runner 上
# 8 并发跑满 1184 个文件会被整段限流（实测持续数十分钟不恢复），因此把并发
# 压到 2 并强制每个请求之间留间隔，外加 503/429 的指数退避。
MAX_WORKERS = int(os.environ.get("SYNC_WORKERS", "2"))
THROTTLE_SECONDS = float(os.environ.get("SYNC_THROTTLE", "0.5"))
RETRY_BACKOFF = float(os.environ.get("SYNC_BACKOFF", "5"))
RETRY_ATTEMPTS = int(os.environ.get("SYNC_RETRY", "4"))
LIMIT = int(os.environ.get("SYNC_LIMIT", "0") or 0)  # 0 = all rules
# Cloudflare Pages 已按出口 IP 封了这台 VPS 的 IPv4（artifact 全回 503，索引走
# CF 缓存仍是 200）；同一台机器走 IPv6 完全正常。默认强制 IPv6 出站，可用
# SYNC_IPV="-4" 覆盖回 IPv4，或设 SYNC_IPV="" 走 curl 默认。
IP_VERSION = os.environ.get("SYNC_IPV", "-6")

_THROTTLE_LOCK = threading.Lock()
_LAST_REQUEST = [0.0]


def _throttle():
    """Keep a minimum gap between request starts across all worker threads."""
    if THROTTLE_SECONDS <= 0:
        return
    with _THROTTLE_LOCK:
        wait = _LAST_REQUEST[0] + THROTTLE_SECONDS - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _LAST_REQUEST[0] = time.monotonic()


def fetch(url, timeout=120):
    """Download a URL with curl, backing off on Cloudflare 503/429."""
    last_error = "curl failed"
    ip_flag = [IP_VERSION] if IP_VERSION else []
    for attempt in range(RETRY_ATTEMPTS):
        _throttle()
        result = subprocess.run(
            [
                "curl", "-sS", "--fail",
                *ip_flag,
                "--retry", "0",
                "--connect-timeout", "15", "--max-time", str(timeout),
                "-A", "magicrule-surge-sync/1.0",
                url,
            ],
            capture_output=True,
            timeout=timeout + 30,
        )
        if result.returncode == 0:
            return result.stdout
        last_error = result.stderr.decode("utf-8", "replace").strip() or "curl failed"
        # 503 = origin throttled us; 429 = rate limited. Everything else (404,
        # TLS, DNS) won't get better by waiting, so fail fast.
        if "error: 503" not in last_error and "error: 429" not in last_error:
            raise RuntimeError(last_error)
        if attempt + 1 < RETRY_ATTEMPTS:
            time.sleep(RETRY_BACKOFF * (2 ** attempt))
    raise RuntimeError(last_error)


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
        f"unchanged{len(unchanged)} failed{len(failed)} "
        f"(workers{MAX_WORKERS} throttle{THROTTLE_SECONDS}s)"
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
