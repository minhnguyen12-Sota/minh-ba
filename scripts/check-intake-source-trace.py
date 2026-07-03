#!/usr/bin/env python3
"""Verify intake claims trace to source chunks.

Checks that Nguồn (Source Chunk) references in intake resolve to
existing chunk files in 00_source/. Hardest level because sources
are unstructured — focuses on mechanical validation: do cited
chunk IDs actually exist?
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CHUNK_REF_RE = re.compile(r"chunk-(\d+)", re.IGNORECASE)


def extract_chunk_refs(text: str) -> list[tuple[str, int]]:
    """Find all chunk-NN references with line numbers."""
    refs: list[tuple[str, int]] = []
    for m in CHUNK_REF_RE.finditer(text):
        refs.append((m.group(0), text[:m.start()].count("\n") + 1))
    return refs


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify intake claims trace to source chunks")
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--mode", choices=("lite", "hybrid", "formal"), default="hybrid")
    args = parser.parse_args()

    if not args.intake.exists():
        print(json.dumps({"pass": False, "error": f"intake not found: {args.intake}"}, ensure_ascii=False))
        sys.exit(2)

    project_root = args.intake.parent.parent  # 01_intake → project root
    chunk_index = project_root / "00_source" / "chunk-index.md"
    chunks_dir = project_root / "00_source" / "chunks"

    violations: list[dict] = []
    intake_text = args.intake.read_text(encoding="utf-8")

    # Parse known chunk IDs from chunk-index.md
    known_chunk_ids: set[int] = set()
    if chunk_index.exists():
        ci_text = chunk_index.read_text(encoding="utf-8")
        for m in re.finditer(r"\|\s*chunk-(\d+)\s*\|", ci_text):
            known_chunk_ids.add(int(m.group(1)))

    # Check each chunk reference in intake
    seen_ids: set[str] = set()
    for ref, line_no in extract_chunk_refs(intake_text):
        chunk_num = int(re.search(r"(\d+)", ref).group(1))
        seen_ids.add(ref)

        if chunk_index.exists() and chunk_num not in known_chunk_ids:
            violations.append({
                "line": line_no, "chunk_ref": ref,
                "reason": f"chunk ID '{ref}' not found in chunk-index.md",
                "severity": "BLOCK",
                "fabricated": True,  # never downgrade even in lite mode
            })
            continue

        chunk_file = chunks_dir / f"{ref}.md"
        if not chunk_file.exists():
            violations.append({
                "line": line_no, "chunk_ref": ref,
                "reason": f"chunk file '{chunk_file}' not found on disk",
                "severity": "BLOCK",
                "fabricated": True,
            })

    # Check for claims without any source reference
    # Look for table rows in intake that have empty source columns
    for line_no, line in enumerate(intake_text.splitlines(), 1):
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")]
        if len(cols) < 5:
            continue
        # Check if this is a data row in a table with Nguồn column
        has_nguon_header = any("nguồn" in c.lower() or "source" in c.lower() for c in cols)
        if has_nguon_header:
            continue  # header row
        # Check if last columns have chunk refs
        row_text = " ".join(cols)
        if not CHUNK_REF_RE.search(row_text):
            # Row has no chunk reference
            first_col = cols[1] if len(cols) > 1 else ""
            if first_col and first_col not in ("---", "", "ID"):
                violations.append({
                    "line": line_no, "chunk_ref": "(empty)",
                    "reason": "table row has no source chunk reference",
                    "severity": "WARN",
                })

    # Mode-gated severity: lite downgrades BLOCK→WARN, formal upgrades WARN→BLOCK
    # EXCEPTION: fabricated source references (fabricated=True) ALWAYS block — plan.md principle
    for v in violations:
        if v["severity"] == "BLOCK" and args.mode == "lite" and not v.get("fabricated"):
            v["severity"] = "WARN"
        if v["severity"] == "WARN" and args.mode == "formal":
            v["severity"] = "BLOCK"

    # Check if intake template is legacy (no chunk columns at all)
    has_chunk_refs = bool(seen_ids)
    if not has_chunk_refs:
        severity = "BLOCK" if args.mode == "formal" else "WARN"
        violations.append({
            "line": 0, "chunk_ref": "(no chunk refs)",
            "reason": "intake artifact predates anti-hallucination checks — no chunk references found anywhere",
            "severity": severity,
        })

    # Gate: every Low-confidence claim needs BA review — flag unconditionally.
    # OQ presence does not prove the claim was addressed.
    low_confidence_re = re.compile(r"(Độ\s+tin\s+cậy|confidence).*Low\b|\|\s*Low\s*\|", re.IGNORECASE)

    for line_no, line in enumerate(intake_text.splitlines(), 1):
        if low_confidence_re.search(line):
            violations.append({
                "line": line_no, "chunk_ref": "(low confidence)",
                "reason": "claim marked Độ tin cậy = Low — requires BA verification",
                "severity": "WARN",
            })

    has_block = any(v["severity"] == "BLOCK" for v in violations)
    result = {"pass": not has_block, "violations": violations}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not has_block else 1)


if __name__ == "__main__":
    main()
