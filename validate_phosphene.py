#!/usr/bin/env python3
"""Validate the three gaps on Phosphene: T2V, character-anchored I2V, lip-sync."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phosphene as P

OUT = "/Users/krishshah/Projects/Vision/outputs/phosphene_tests"
VOICE = "/Users/krishshah/Projects/Vision/outputs/lipsync_voice.wav"

CHARACTER_PROMPT = (
    "Cinematic 1990s indie film still of a 23-year-old woman with dark wavy shoulder-length hair, "
    "pale skin, black leather jacket over a cream floral dress, small silver cross necklace, "
    "standing in a dim apartment hallway, warm tungsten light, shallow depth of field, "
    "35mm film grain, soft focus background, muted teal and amber palette, natural expression, "
    "looking slightly off camera, photorealistic, 16:9 composition"
)

T2V_PROMPT = (
    "Cinematic 1990s indie music video shot, slow push-in down a dim apartment hallway at golden hour, "
    "dust floating in the air, warm tungsten sconces, teal wainscoting, shallow depth of field, "
    "35mm film grain, dreamy nostalgic mood, no people"
)

I2V_PROMPT = (
    "She slowly turns her head toward the camera, hair moving softly, warm hallway light flickers, "
    "subtle handheld camera drift, cinematic 35mm film look, natural skin texture"
)

A2V_PROMPT = (
    "She speaks directly to camera, lips moving with the words, warm hallway light, "
    "shallow depth of field, 35mm film grain, subtle handheld drift"
)


def need_models():
    d = P.get("/models")
    m = {r["key"]: r for r in d.get("repos", [])}
    return all(m.get(k, {}).get("complete") for k in ("q4_25", "gemma4_25", "tae"))


def main():
    os.makedirs(OUT, exist_ok=True)
    if not need_models():
        print("video pack not complete yet")
        sys.exit(2)

    results = {}

    # 1. Character still (anchor)
    print("\n=== 1. character still ===", flush=True)
    img = P.post_json("/image/generate", {
        "prompt": CHARACTER_PROMPT, "n": 1, "aspect": "16:9", "engine_override": "auto"
    }, timeout=3600)
    print(json.dumps(img, indent=2)[:2000])
    cands = img.get("candidates") or []
    paths = [c.get("png_path") for c in cands if c.get("png_path")]
    if not paths and img.get("path"):
        paths = [img["path"]]
    if not paths:
        print("NO IMAGE PATH, stopping")
        sys.exit(3)
    still = paths[0]
    results["still"] = still
    up = P.upload(still)["path"]
    print("still:", still, "\napp path:", up)

    # 2. Text to video
    print("\n=== 2. text->video ===", flush=True)
    j = P.submit(mode="t2v", prompt=T2V_PROMPT, width=1280, height=704, frames=121,
                 quality="balanced", temporal_mode="native", seed=-1,
                 enhance="false", upscale="off", label="validate-t2v")
    print("queued", j["id"])
    r = P.wait(j["id"])
    print("status", r.get("status"), "output", r.get("output_path"))
    results["t2v"] = r.get("output_path")

    # 3. Image to video
    print("\n=== 3. image->video ===", flush=True)
    j = P.submit(mode="i2v", prompt=I2V_PROMPT, image=up, width=1280, height=704,
                 frames=121, quality="balanced", temporal_mode="native", seed=-1,
                 enhance="false", upscale="off", label="validate-i2v")
    print("queued", j["id"])
    r = P.wait(j["id"])
    print("status", r.get("status"), "output", r.get("output_path"))
    results["i2v"] = r.get("output_path")

    # 4. Lip sync (audio to video)
    print("\n=== 4. lip-sync ===", flush=True)
    aup = P.upload(VOICE)["path"]
    j = P.submit(mode="a2v", prompt=A2V_PROMPT, image=up, audio=aup,
                 width=1280, height=704, frames=89, quality="balanced",
                 temporal_mode="native", seed=-1, enhance="false",
                 upscale="off", label="validate-lipsync")
    print("queued", j["id"])
    r = P.wait(j["id"])
    print("status", r.get("status"), "output", r.get("output_path"))
    results["lipsync"] = r.get("output_path")

    print("\n=== RESULTS ===")
    print(json.dumps(results, indent=2))
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
