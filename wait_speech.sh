#!/bin/bash
while true; do
  ready=$(curl -s --max-time 10 http://127.0.0.1:8930/status | python3 -c '
import json,sys
try: d=json.load(sys.stdin)
except Exception: print("no"); raise SystemExit
print("yes" if (d.get("speech") or {}).get("available") else "no")
' 2>/dev/null)
  if [ "$ready" = "yes" ]; then echo "SPEECH_READY"; exit 0; fi
  state=$(curl -s --max-time 10 http://127.0.0.1:8930/status | python3 -c '
import json,sys
try: d=json.load(sys.stdin)
except Exception: print(""); raise SystemExit
print((d.get("speech_install") or {}).get("state",""))
' 2>/dev/null)
  if [ "$state" = "error" ]; then echo "SPEECH_ERROR"; exit 1; fi
  sleep 20
done
