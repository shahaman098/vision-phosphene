#!/bin/bash
while true; do
  ready=$(curl -s --max-time 10 http://127.0.0.1:8930/models | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin)
except Exception:
    print("no"); raise SystemExit
m={r["key"]: r for r in d.get("repos",[])}
ok = all(m.get(k,{}).get("complete") for k in ("q4_25","gemma4_25","tae"))
print("yes" if ok else "no")
' 2>/dev/null)
  if [ "$ready" = "yes" ]; then echo "MODELS_READY"; exit 0; fi
  sleep 60
done
