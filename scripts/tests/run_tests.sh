#!/usr/bin/env bash
# 빌드 검증 테스트: 정상 PGN은 통과, 모순·불법 수 PGN은 실패해야 한다.
set -u
cd "$(dirname "$0")/../.."
PY="${PYTHON:-python3}"
OUT="$(mktemp -d)"
fail=0
expect() { # expect <0|1> <src>
  "$PY" scripts/build_data.py --src "$2" --out "$OUT/x.json" >/dev/null 2>&1
  local code=$?
  if [ $(( code != 0 )) -eq "$1" ]; then echo "ok   $2"; else echo "FAIL $2 (exit $code)"; fail=1; fi
}
expect 0 repertoire
expect 1 scripts/tests/fixtures/bad
expect 1 scripts/tests/fixtures/illegal
expect 1 scripts/tests/fixtures/badalt
"$PY" scripts/tests/test_flex.py || fail=1
rm -rf "$OUT"
exit $fail
