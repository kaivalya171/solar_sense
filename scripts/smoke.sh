#!/usr/bin/env bash
# Deployed smoke test (Requirements 1.1, 2.8, 10.10, 14.2, 14.6).
set -euo pipefail
STACK="${STACK:-solarsense}"
REGION="${REGION:?set REGION}"

out() {
  aws cloudformation describe-stacks --stack-name "$STACK" --region "$REGION" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
API_URL="$(out ApiUrl)"; API_URL="${API_URL%/}"
WEB_URL="$(out WebUrl)"
FUNCTION="$(out FunctionName)"
SCHEDULE="$(out ScheduleName)"
fail() { echo "FAIL: $*" >&2; exit 1; }

echo "API  $API_URL"; echo "WEB  $WEB_URL"
[[ "$API_URL" == https://* ]] || fail "API is not HTTPS"
curl -fsS "$API_URL/health" | grep -q '"ok"' || fail "/health"
curl -fsS -o /dev/null "$WEB_URL" || fail "web app not reachable"

sites="$(curl -fsS "$API_URL/sites")"
grep -q jaipur_home <<<"$sites" || fail "Jaipur demo site missing"
grep -q ajmer_school <<<"$sites" || fail "Ajmer demo site missing"

state="$(aws scheduler get-schedule --name "$SCHEDULE" --region "$REGION" --query State --output text)"
[[ "$state" == "ENABLED" ]] || fail "hourly schedule is $state"

rc="$(aws lambda get-function-concurrency --function-name "$FUNCTION" --region "$REGION" \
  --query ReservedConcurrentExecutions --output text)"
[[ "$rc" == "10" ]] || fail "reserved concurrency is $rc"

here="$(cd "$(dirname "$0")/.." && pwd)"
n="$(ls "$here"/data/bills/*.pdf 2>/dev/null | wc -l | tr -d ' ')"
[[ "$n" == "4" ]] || fail "expected 4 sample bills, found $n"

echo "SMOKE OK"
