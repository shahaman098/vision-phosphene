#!/usr/bin/env python3
"""Generate the same line in several Qwen3-TTS voices for comparison."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phosphene as P

LINE = "I waited for you in this hallway for three hours. You're still late."
OUT = "/Users/krishshah/Projects/Vision/outputs/voice_test"
VOICES = [
    ("serena", "natural"),
    ("vivian", "natural"),
    ("ono_anna", "natural"),
    ("serena", "dramatic"),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    results = []
    for voice, style in VOICES:
        print(f"\n=== {voice} / {style} ===", flush=True)
        r = P.post_json("/speech/generate", {
            "text": LINE, "voice": voice, "style": style,
            "speed": 1.0, "wait": True,
            "title": f"voicetest_{voice}_{style}",
        }, timeout=900)
        print(json.dumps(r, indent=2)[:1200])
        if r.get("path"):
            results.append({"voice": voice, "style": style, "path": r["path"],
                            "seconds": r.get("audio_seconds")})
    with open(os.path.join(OUT, "voices.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("\n=== done ===")
    for r in results:
        print(r["voice"], r["style"], r["seconds"], r["path"])


if __name__ == "__main__":
    main()
