#!/usr/bin/env python3
"""Verify backbone elements trace to intake.

Reverse of check-backbone-module-alignment.py. Checks upstream: every backbone
element must have a resolvable source in the intake form.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ACTOR_REF_RE = re.compile(r"\|\s*ACT-(\d+)\s*\|")
FEATURE_REF_RE = re.compile(r"\|\s*F-(\d+)\s*\|")
FR_REF_RE = re.compile(r"\|\s*FR-(\d+)\s*\|.*?\|\s*([^|]*?)\s*\|")
NFR_REF_RE = re.compile(r"\|\s*NFR-(\d+)\s*\|")
SCREEN_REF_RE = re.compile(r"\|\s*SCR-(\d+)\s*\|")
INTAKE_ID_RE = re.compile(r"\|\s*(STK|REQ|SCRSRC|PROC|CON|CMP)-(\d+)\s*\|")


def extract_intake_ids(text: str) -> set[str]:
    ids: set[str] = set()
    for m in INTAKE_ID_RE.finditer(text):
        ids.add(f"{m.group(1)}-{m.group(2)}")
    return ids


def parse_backbone_source(text: str, section_pattern: str, row_pattern: str) -> list[dict]:
    """Parse backbone table rows, extracting element ID and source ref."""
    rows: list[dict] = []
    section_match = re.search(section_pattern, text)
    if not section_match:
        return rows

    section_start = section_match.start()
    next_section = re.search(r"\n##\s+", text[section_start + 1:])
    if next_section:
        section_end = section_start + 1 + next_section.start()
    else:
        section_end = len(text)
    section_text = text[section_start:section_end]

    for m in re.finditer(row_pattern, section_text):
        # Extract ID from first column, source ref from source column
        pass  # ponytail: table parsing varies by section, inline below

    return rows


def find_source_col_index(lines: list[str]) -> int:
    """Find the column index of Nguồn header in table rows. Returns -1 if not found."""
    nguon_re = re.compile(r"nguồn|intake\s*ref|source", re.IGNORECASE)
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")]
        for i, col in enumerate(cols):
            if nguon_re.search(col):
                return i
    return -1


def check_alignment(backbone_text: str, intake_text: str) -> list[dict]:
    intake_ids = extract_intake_ids(intake_text)
    violations: list[dict] = []

    # Check each backbone table section for source references
    sections = [
        ("Actors", r"##\s+Nh.*m\s+ng.*i\s+d.*ng.*\n", r"\|\s*ACT-\d+\s*\|.*?\|\s*([^|]*?)\s*\|"),
        ("Features", r"##\s+B.*n\s+.*\s+t.*nh\s+n.*ng", r"\|\s*F-\d+\s*\|.*?\|\s*([^|]*?)\s*\|"),
        ("NFRs", r"##\s+Backbone\s+y.*u\s+c.*u\s+phi\s+ch.*c\s+n.*ng", r"\|\s*NFR-\d+\s*\|.*?\|\s*([^|]*?)\s*\|"),
        ("Screens", r"##\s+UI\s+v.*\s+m.*n\s+h.*nh", r"\|\s*SCR-\d+\s*\|.*?\|\s*([^|]*?)\s*\|"),
    ]

    for section_name, section_re, _row_re in sections:
        sec_match = re.search(section_re, backbone_text)
        if not sec_match:
            continue
        sec_start = sec_match.start()
        next_sec = re.search(r"\n##\s+", backbone_text[sec_start + 1:])
        sec_end = sec_start + 1 + next_sec.start() if next_sec else len(backbone_text)
        section_text = backbone_text[sec_start:sec_end]
        section_lines = section_text.splitlines()

        # Find Nguồn column index from header row
        nguon_idx = find_source_col_index(section_lines)

        for line in section_lines:
            line = line.strip()
            if not line.startswith("|"):
                continue
            # Extract source reference from Nguồn column (by header-detected index)
            cols = [c.strip() for c in line.split("|")]
            if len(cols) < 3:
                continue

            source_ref = ""
            if nguon_idx >= 0 and nguon_idx < len(cols):
                source_ref = cols[nguon_idx].strip()

            # Extract element ID from first meaningful column (skip leading |)
            first_col = cols[1].strip() if len(cols) > 1 else ""
            element_id = re.match(r"^(ACT-[a-zA-Z0-9_-]+|F-[a-zA-Z0-9_-]+|NFR-[a-zA-Z0-9_-]+|SCR-\d+)", first_col)
            if not element_id:
                continue
            eid = element_id.group(1)

            # Skip header rows
            if eid in ("---", ""):
                continue

            # Check if source reference resolves to an intake ID
            if not source_ref or source_ref == "-":
                # ponytail: check if source column exists but is empty
                has_source_col = any(re.match(r"^(STK|REQ|SCRSRC|PROC|CON|CMP)-\d+$", c.strip()) for c in cols[1:-1])
                if has_source_col:
                    # Column exists but this row is empty
                    violations.append({
                        "element": eid, "section": section_name,
                        "source_ref": "(empty)",
                        "reason": "source column present but row empty",
                        "severity": "BLOCK",
                    })
                else:
                    # No source column at all → legacy template, WARN only
                    violations.append({
                        "element": eid, "section": section_name,
                        "source_ref": "(no column)",
                        "reason": "artifact predates anti-hallucination checks, consider regeneration",
                        "severity": "WARN",
                    })
                continue

            if source_ref not in intake_ids:
                violations.append({
                    "element": eid, "section": section_name,
                    "source_ref": source_ref,
                    "reason": f"intake ID '{source_ref}' not found in intake form",
                    "severity": "BLOCK",
                })

    return violations


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify backbone elements trace to intake")
    parser.add_argument("--backbone", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--mode", choices=("lite", "hybrid", "formal"), default="hybrid")
    args = parser.parse_args()

    if not args.backbone.exists():
        print(json.dumps({"pass": False, "error": f"backbone not found: {args.backbone}"}, ensure_ascii=False))
        sys.exit(2)
    if not args.intake.exists():
        print(json.dumps({"pass": False, "error": f"intake not found: {args.intake}"}, ensure_ascii=False))
        sys.exit(2)

    backbone_text = args.backbone.read_text(encoding="utf-8")
    intake_text = args.intake.read_text(encoding="utf-8")
    violations = check_alignment(backbone_text, intake_text)

    # Mode-gated severity: in lite, only BLOCK stays BLOCK
    for v in violations:
        if v["severity"] == "BLOCK" and args.mode == "lite":
            v["severity"] = "WARN"

    has_block = any(v["severity"] == "BLOCK" for v in violations)
    result = {"pass": not has_block, "violations": violations}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not has_block else 1)


if __name__ == "__main__":
    main()
