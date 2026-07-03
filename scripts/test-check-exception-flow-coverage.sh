#!/usr/bin/env bash
# Self-test for check-exception-flow-coverage.py
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$SCRIPT_DIR/check-exception-flow-coverage.py"
TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

mkdir -p "$TMPDIR/usecases"

# Fixture 1: UC with main flow but NO exception flows → BLOCK
cat > "$TMPDIR/usecases/uc-login.md" << 'EOF'
---
title: "Login"
source_backbone_ids: []
---

## Main Flow
1. User enters credentials
2. System validates and logs in
EOF

# Fixture 2: UC with main flow AND exception flows → PASS
cat > "$TMPDIR/usecases/uc-payment.md" << 'EOF'
---
title: "Payment"
source_backbone_ids: []
---

## Main Flow
1. User confirms payment
2. System processes payment

## Exception Flows
- Payment timeout
- Insufficient balance
EOF

# Fixture 3: UC with main flow, exempted via frontmatter → PASS
cat > "$TMPDIR/usecases/uc-search.md" << 'EOF'
---
title: "Search"
source_backbone_ids: []
exception_flows: none
---

## Main Flow
1. User enters search query
2. System returns results
EOF

echo ">>> Test: detect missing exception flows"
python3 "$SCRIPT" --module-root "$TMPDIR" > "$TMPDIR/out.json" || true
cat "$TMPDIR/out.json"

VIOLATION_COUNT=$(python3 -c "import json; d=json.load(open('$TMPDIR/out.json')); print(len(d['violations']))")
UC_CHECKED=$(python3 -c "import json; d=json.load(open('$TMPDIR/out.json')); print(d['uc_files_checked'])")

if [ "$VIOLATION_COUNT" -eq 1 ] && [ "$UC_CHECKED" -eq 3 ]; then
    echo "PASS: 1 violation found (uc-login), 3 UCs checked, 2 exempted correctly"
else
    echo "FAIL: $VIOLATION_COUNT violations, $UC_CHECKED UCs checked (expected 1 violation, 3 UCs)"
    exit 1
fi

echo ">>> All exception flow coverage tests passed"
