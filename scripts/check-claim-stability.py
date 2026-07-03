#!/usr/bin/env python3
"""Extract high-risk claims from BA artifacts for stability re-ask.

Detects claims that are likely fabrication candidates: round numbers, named
standards, specific constraints, confident-but-unsourced claims, actor details,
and exception counts. Outputs JSON with re-ask prompts for each claim.

The agent reads this output and re-prompts in fresh context to detect drift.
Drift signals possible fabrication (V3 method).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# ── Claim trigger patterns ──────────────────────────────────────────
TRIGGERS = [
    ("round_percentage", re.compile(r"(\d+)\s*%")),
    ("round_number", re.compile(r"\b(\d{2,}(?:[,.]\d{3})*(?:[,.]\d+)?)\s*(lượt|người|users?|requests?|records?|giao dịch)\b", re.IGNORECASE)),
    ("currency", re.compile(r"(\d+(?:[,.]\d{3})*(?:[,.]\d+)?)\s*(đ|VND|VNĐ|USD)\b")),
    ("policy_time", re.compile(r"(tối đa|tối thiểu|chính xác|trong vòng)\s+(\d+)\s*(ngày|giờ|phút|giây)")),
    ("named_standard", re.compile(r"(ISO\s*\d+[\d:]*|GDPR|WCAG\s*\d[\d.]*|PCI\s*DSS|HIPAA|SOX|NĐ\d+|TCVN\s*\d+)", re.IGNORECASE)),
    ("source_claim", re.compile(r"(Theo\s+(tiêu\s+chuẩn|quy\s+định|thông\s+lệ|nguồn)|Thông\s+thường|Đa\s+số|Hầu\s+hết)", re.IGNORECASE)),
    ("actor_detail", re.compile(r"(Người\s+dùng|Quản\s+trị\s+viên|Khách\s+hàng)\s+(có\s+thể|sẽ|phải|được\s+phép)", re.IGNORECASE)),
    ("exception_count", re.compile(r"(\d+)\s*(luồng\s+ngoại\s+lệ|exception\s+flows?|alternative\s+flows?)", re.IGNORECASE)),
]


def extract_claims(text: str, path: Path) -> list[dict]:
    claims: list[dict] = []
    seen_spans: set[tuple[int, int]] = set()

    for trigger_type, pattern in TRIGGERS:
        for m in pattern.finditer(text):
            span = (m.start(), m.end())
            if span in seen_spans:
                continue
            seen_spans.add(span)

            line_no = text[:m.start()].count("\n") + 1
            snippet = m.group(0)
            context = text[max(0, m.start() - 40): m.end() + 40].replace("\n", " ")

            reask_prompt = _build_reask_prompt(trigger_type, snippet, context)

            claims.append({
                "id": f"claim-{len(claims)+1:02d}",
                "file": str(path),
                "line": line_no,
                "trigger": trigger_type,
                "original_text": snippet.strip(),
                "context": context.strip(),
                "reask_prompt": reask_prompt,
            })

            if len(claims) >= 20:
                return claims

    return claims


def _build_reask_prompt(trigger_type: str, text: str, context: str) -> str:
    prompt_templates = {
        "round_percentage": f'Xác nhận riêng lẻ: tỉ lệ "{text}" có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "round_number": f'Xác nhận riêng lẻ: số liệu "{text}" có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "currency": f'Xác nhận riêng lẻ: số tiền "{text}" có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "policy_time": f'Xác nhận riêng lẻ: giới hạn thời gian "{text}" có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "named_standard": f'Xác nhận riêng lẻ: tiêu chuẩn "{text}" có được đề cập trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "source_claim": f'Xác nhận riêng lẻ: claim "{context}" — nguồn dẫn có thật trong tài liệu gốc không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "actor_detail": f'Xác nhận riêng lẻ: "{context}" — thông tin này có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
        "exception_count": f'Xác nhận riêng lẻ: "{text}" — số lượng này có chính xác không? Trả lời CHỈ: CÓ (kèm dẫn chứng) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC (kèm lý do).',
    }
    return prompt_templates.get(trigger_type, f'Xác nhận riêng lẻ: "{text}" có trong tài liệu nguồn không? Trả lời CHỈ: CÓ (kèm chunk) hoặc KHÔNG CÓ hoặc KHÔNG CHẮC.')


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract high-risk claims for stability re-ask")
    parser.add_argument("--artifact", type=Path, required=True, help="Artifact file to scan")
    parser.add_argument("--level", choices=("intake", "backbone", "module"), default="module")
    parser.add_argument("--json", action="store_true", default=True)
    args = parser.parse_args()

    if not args.artifact.exists():
        print(f"Error: file not found: {args.artifact}", file=sys.stderr)
        sys.exit(2)

    text = args.artifact.read_text(encoding="utf-8")
    claims = extract_claims(text, args.artifact)

    result = {
        "artifact": str(args.artifact),
        "level": args.level,
        "claim_count": len(claims),
        "claims": claims,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
