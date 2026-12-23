#!/bin/bash
set -e
TOKEN=$(curl -s -X POST http://127.0.0.1:8001/api/v1/auth/login -H "Content-Type: application/json" -d "{\"username\": \"$TENSOR_AGENT_USER\", \"password\": \"$TENSOR_AGENT_PASS\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")
curl -s -X POST http://127.0.0.1:8001/api/v1/tensor/reports -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d @/root/tp-agent/work/m34575/docs/m34575/report.json
