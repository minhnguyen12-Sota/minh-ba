#!/usr/bin/env bash
# Self-test for check-numeric-plausibility.py
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$SCRIPT_DIR/check-numeric-plausibility.py"
TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

# Fixture: artifact with suspicious numeric patterns (no source references)
cat > "$TMPDIR/test.md" << 'EOF'
## Requirements
- 87% người dùng xem báo cáo hằng ngày
- Hệ thống phải xử lý được 5000 requests mỗi giây
- Phí giao dịch là 15.000đ mỗi lần
- Mật khẩu phải đổi tối đa 30 ngày một lần
EOF

echo ">>> Test: detect unsourced numeric claims"
python3 "$SCRIPT" --artifact "$TMPDIR/test.md" > "$TMPDIR/out.json"
cat "$TMPDIR/out.json"

# Should find at least 4 findings (87%, 5000, 15.000đ, 30 ngày)
FINDING_COUNT=$(python3 -c "import json; d=json.load(open('$TMPDIR/out.json')); print(len(d['findings']))")
if [ "$FINDING_COUNT" -ge 4 ]; then
    echo "PASS: found $FINDING_COUNT unsourced numeric claims (expected >= 4)"
else
    echo "FAIL: only found $FINDING_COUNT findings, expected >= 4"
    exit 1
fi

echo ">>> Test: sourced numeric claim produces no finding"
cat > "$TMPDIR/sourced.md" << 'EOF'
## Requirements
- Số điện thoại chính xác 10 ký tự (nguồn: chunk-03)
- Thời gian timeout là 30 giây (nguồn: chunk-02)
EOF

python3 "$SCRIPT" --artifact "$TMPDIR/sourced.md" > "$TMPDIR/sourced.json"
SOURCED_COUNT=$(python3 -c "import json; d=json.load(open('$TMPDIR/sourced.json')); print(len(d['findings']))")
if [ "$SOURCED_COUNT" -eq 0 ]; then
    echo "PASS: no findings on sourced claims"
else
    echo "FAIL: $SOURCED_COUNT false positives on sourced claims"
    exit 1
fi

echo ">>> Test: clean artifact produces no findings"
cat > "$TMPDIR/clean.md" << 'EOF'
## Requirements
- Người dùng có thể đăng nhập bằng email
- Hệ thống gửi email xác nhận sau khi đăng ký
EOF

python3 "$SCRIPT" --artifact "$TMPDIR/clean.md" > "$TMPDIR/clean.json"
CLEAN_COUNT=$(python3 -c "import json; d=json.load(open('$TMPDIR/clean.json')); print(len(d['findings']))")
if [ "$CLEAN_COUNT" -eq 0 ]; then
    echo "PASS: no false positives on clean artifact"
else
    echo "FAIL: $CLEAN_COUNT false positives on clean artifact"
    exit 1
fi

echo ">>> All numeric plausibility tests passed"
