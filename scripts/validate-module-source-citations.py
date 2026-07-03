#!/usr/bin/env python3
"""Validate source_backbone_ids in module artifacts resolve to backbone.

Checks userstories, usecases, ascii-screen, srs/spec.md, and frd.md.
Each trace field (source_backbone_ids or Nguồn column) must reference
an ID that exists in backbone.md.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BACKBONE_ID_RE = re.compile(r"\b(ACT-[a-zA-Z0-9_-]+|F-[a-zA-Z0-9_-]+|FR-[a-zA-Z0-9_-]+|NFR-[a-zA-Z0-9_-]+|SCR-\d+)\b")
YAML_LIST_RE = re.compile(r"source_backbone_ids\s*:\s*\[(.*?)\]", re.IGNORECASE)


def read_frontmatter_ids(text: str) -> list[str]:
    """Extract source_backbone_ids from YAML frontmatter."""
    ids: list[str] = []
    m = YAML_LIST_RE.search(text)
    if m:
        inner = m.group(1)
        for item in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', inner):
            val = item[0] or item[1] or item[2]
            if val and val != "null":
                ids.append(val.strip().strip("\"'"))
    return ids


def extract_backbone_ids(text: str) -> set[str]:
    ids: set[str] = set()
    for m in BACKBONE_ID_RE.finditer(text):
        ids.add(m.group(1))
    return ids


def validate_module(root: Path, backbone_ids: set[str]) -> list[dict]:
    violations: list[dict] = []

    # ── userstories/us-*.md ──
    us_dir = root / "userstories"
    if us_dir.is_dir():
        for us_file in sorted(us_dir.glob("us-*.md")):
            text = us_file.read_text(encoding="utf-8")
            refs = read_frontmatter_ids(text)
            if not refs:
                violations.append({
                    "file": str(us_file), "field": "source_backbone_ids",
                    "reason": "empty source_backbone_ids — no traceability",
                    "severity": "WARN",
                })
                continue
            for ref in refs:
                if ref not in backbone_ids:
                    violations.append({
                        "file": str(us_file), "field": "source_backbone_ids",
                        "reference": ref, "reason": f"'{ref}' not found in backbone",
                        "severity": "BLOCK",
                    })

    # ── usecases/uc-*.md ──
    uc_dir = root / "usecases"
    if uc_dir.is_dir():
        for uc_file in sorted(uc_dir.glob("uc-*.md")):
            text = uc_file.read_text(encoding="utf-8")
            refs = read_frontmatter_ids(text)
            if not refs:
                violations.append({
                    "file": str(uc_file), "field": "source_backbone_ids",
                    "reason": "empty source_backbone_ids — no traceability",
                    "severity": "WARN",
                })
                continue
            for ref in refs:
                if ref not in backbone_ids:
                    violations.append({
                        "file": str(uc_file), "field": "source_backbone_ids",
                        "reference": ref, "reason": f"'{ref}' not found in backbone",
                        "severity": "BLOCK",
                    })

    # ── ascii-screen/*.md ──
    screen_dir = root / "ascii-screen"
    if not screen_dir.is_dir():
        screen_dir = root / "screens"
    if screen_dir.is_dir():
        for sc_file in sorted(screen_dir.glob("*.md")):
            text = sc_file.read_text(encoding="utf-8")
            refs = read_frontmatter_ids(text)
            if not refs:
                violations.append({
                    "file": str(sc_file), "field": "source_backbone_ids",
                    "reason": "empty source_backbone_ids — no traceability",
                    "severity": "WARN",
                })
                continue
            for ref in refs:
                if ref not in backbone_ids:
                    violations.append({
                        "file": str(sc_file), "field": "source_backbone_ids",
                        "reference": ref, "reason": f"'{ref}' not found in backbone",
                        "severity": "BLOCK",
                    })

    # ── srs/spec.md FR table Nguồn column ──
    spec_file = root / "srs" / "spec.md"
    if not spec_file.exists():
        spec_file = root / "srs.md"
    if spec_file.exists():
        text = spec_file.read_text(encoding="utf-8")
        # Look for FR table rows with Nguồn column
        fr_section = re.search(r"##\s+.*Yêu cầu chức năng.*|##\s+.*Functional\s+Requirements.*", text)
        if fr_section:
            start = fr_section.start()
            next_sec = re.search(r"\n##\s+", text[start + 1:])
            end = start + 1 + next_sec.start() if next_sec else len(text)
            section = text[start:end]
            for line in section.splitlines():
                if not line.startswith("|") or "---" in line:
                    continue
                cols = [c.strip() for c in line.split("|")]
                if len(cols) < 3:
                    continue
                fr_id = re.match(r"FR-[a-zA-Z0-9_-]+", cols[1]) if len(cols) > 1 else None
                if not fr_id:
                    continue
                # Find Nguồn column (look for backbone ID pattern, skip element ID column)
                source_found = False
                for col in cols[2:]:  # skip cols[0] (empty from leading |) and cols[1] (element ID)
                    if re.match(r"^(FR-[a-zA-Z0-9_-]+|F-[a-zA-Z0-9_-]+|ACT-[a-zA-Z0-9_-]+)$", col.strip()):
                        ref = col.strip()
                        if ref not in backbone_ids:
                            violations.append({
                                "file": str(spec_file), "field": "Nguồn",
                                "reference": ref, "reason": f"'{ref}' not found in backbone",
                                "severity": "BLOCK",
                            })
                        source_found = True
                        break
                if not source_found:
                    violations.append({
                        "file": str(spec_file), "field": "Nguồn",
                        "fr_id": fr_id.group(0),
                        "reason": "no resolvable source backbone ID in Nguồn column",
                        "severity": "WARN",
                    })

    # ── frd.md feature table Nguồn column ──
    frd_file = root / "frd.md"
    if frd_file.exists():
        text = frd_file.read_text(encoding="utf-8")
        feat_section = re.search(r"##\s+.*Danh sách tính năng|##\s+.*Feature\s+List", text)
        if feat_section:
            start = feat_section.start()
            next_sec = re.search(r"\n##\s+", text[start + 1:])
            end = start + 1 + next_sec.start() if next_sec else len(text)
            section = text[start:end]
            for line in section.splitlines():
                if not line.startswith("|") or "---" in line:
                    continue
                cols = [c.strip() for c in line.split("|")]
                if len(cols) < 3:
                    continue
                # Look for F-* reference in source column
                for col in cols:
                    if re.match(r"^F-[a-zA-Z0-9_-]+$", col.strip()):
                        ref = col.strip()
                        if ref not in backbone_ids:
                            violations.append({
                                "file": str(frd_file), "field": "Nguồn",
                                "reference": ref, "reason": f"'{ref}' not found in backbone",
                                "severity": "BLOCK",
                            })
                        break

    return violations


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate module source citations trace to backbone")
    parser.add_argument("--module-root", type=Path, required=True)
    parser.add_argument("--mode", choices=("lite", "hybrid", "formal"), default="hybrid")
    args = parser.parse_args()

    project_root = args.module_root.parent.parent
    backbone_path = project_root / "02_backbone" / "backbone.md"

    if not backbone_path.exists():
        print(json.dumps({"pass": False, "error": f"backbone not found: {backbone_path}"}, ensure_ascii=False))
        sys.exit(2)

    backbone_text = backbone_path.read_text(encoding="utf-8")
    backbone_ids = extract_backbone_ids(backbone_text)

    violations = validate_module(args.module_root, backbone_ids)

    for v in violations:
        if v["severity"] == "BLOCK" and args.mode == "lite":
            v["severity"] = "WARN"

    has_block = any(v["severity"] == "BLOCK" for v in violations)
    result = {"pass": not has_block, "violations": violations}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not has_block else 1)


if __name__ == "__main__":
    main()
