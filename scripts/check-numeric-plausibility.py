#!/usr/bin/env python3
"""Detect unsourced numeric claims in BA artifacts.

Catches E3 (made-up numbers stated confidently). Heuristic-based —
flags suspicious patterns for human review. WARN by default.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# ── Detection patterns ──────────────────────────────────────────────
ROUND_PCT = re.compile(r"(\d+)\s*%")
ROUND_LARGE = re.compile(r"\b(\d{2,}(?:[,.]\d{3})*(?:[,.]\d+)?)\s*(lượt|người|users?|requests?|transactions?|records?|records)\b", re.IGNORECASE)
CURRENCY = re.compile(r"(\d+(?:[,.]\d{3})*(?:[,.]\d+)?)\s*(đ|VND|VNĐ|USD|vnd|usd)\b")
POLICY_TIME = re.compile(r"(tối đa|tối thiểu|chính xác|trong vòng|ít nhất|nhiều nhất)\s+(\d+)\s*(ngày|giờ|phút|giây|tháng|năm)", re.IGNORECASE)
CONFIDENT_CONSTRAINT = re.compile(r"(tối đa|tối thiểu|chính xác)\s+(\d+[^,\s)]*)", re.IGNORECASE)
# Only chunk-NN counts as concrete source proof — bare "nguồn" in table headers
# should not be treated as evidence the value is sourced.
SOURCE_HINT = re.compile(r"chunk-\d+", re.IGNORECASE)


def is_round_pct(num: int) -> bool:
    return num >= 10 and (num % 10 == 0 or num % 10 == 5)


def has_source_nearby(text: str, pos: int, window: int = 200) -> bool:
    snippet = text[max(0, pos - window): pos + window]
    return bool(SOURCE_HINT.search(snippet))


def scan_file(path: Path) -> list[dict]:
    findings: list[dict] = []
    text = path.read_text(encoding="utf-8")

    for m in ROUND_PCT.finditer(text):
        num = int(m.group(1))
        # Flag any percentage without source — E3 pattern, even non-round numbers
        if num >= 10 and not has_source_nearby(text, m.start()):
            findings.append({
                "file": str(path), "line": text[:m.start()].count("\n") + 1,
                "pattern": m.group(0), "heuristic": "round_percentage_without_source",
                "severity": "WARN",
            })

    for m in ROUND_LARGE.finditer(text):
        if not has_source_nearby(text, m.start()):
            findings.append({
                "file": str(path), "line": text[:m.start()].count("\n") + 1,
                "pattern": m.group(0), "heuristic": "round_large_number_without_source",
                "severity": "WARN",
            })

    for m in CURRENCY.finditer(text):
        if not has_source_nearby(text, m.start()):
            findings.append({
                "file": str(path), "line": text[:m.start()].count("\n") + 1,
                "pattern": m.group(0), "heuristic": "currency_without_source",
                "severity": "WARN",
            })

    for m in POLICY_TIME.finditer(text):
        if not has_source_nearby(text, m.start()):
            findings.append({
                "file": str(path), "line": text[:m.start()].count("\n") + 1,
                "pattern": m.group(0), "heuristic": "policy_time_period_without_source",
                "severity": "WARN",
            })

    for m in CONFIDENT_CONSTRAINT.finditer(text):
        if not has_source_nearby(text, m.start()):
            findings.append({
                "file": str(path), "line": text[:m.start()].count("\n") + 1,
                "pattern": m.group(0), "heuristic": "confident_constraint_without_source",
                "severity": "WARN",
            })

    return findings


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect unsourced numeric claims in BA artifacts")
    parser.add_argument("--artifact", type=Path, help="Single artifact file to scan")
    parser.add_argument("--module-root", type=Path, help="Module root — scans all .md files within")
    parser.add_argument("--mode", choices=("lite", "hybrid", "formal"), default="hybrid")
    parser.add_argument("--json", action="store_true", default=True, help="Output JSON (default)")
    args = parser.parse_args()

    md_files: list[Path] = []
    if args.artifact:
        md_files = [args.artifact]
    elif args.module_root:
        md_files = sorted(args.module_root.rglob("*.md"))
    else:
        print("Error: --artifact or --module-root required", file=sys.stderr)
        sys.exit(2)

    all_findings: list[dict] = []
    for f in md_files:
        all_findings.extend(scan_file(f))

    # Mode-gated severity: formal escalates WARN→BLOCK, lite keeps WARN
    for finding in all_findings:
        if finding["severity"] == "WARN" and args.mode == "formal":
            finding["severity"] = "BLOCK"

    has_block = any(f["severity"] == "BLOCK" for f in all_findings)
    pass_verdict = not has_block

    result = {"pass": pass_verdict, "findings": all_findings}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if pass_verdict else 1)


if __name__ == "__main__":
    main()
