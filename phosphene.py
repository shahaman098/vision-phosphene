#!/usr/bin/env python3
"""Small stdlib driver for the local Phosphene studio API."""
import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid

BASE = os.environ.get("PHOSPHENE_URL", "http://127.0.0.1:8930")


def get(path):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=60) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def post_form(path, fields, timeout=120):
    data = urllib.parse.urlencode({k: v for k, v in fields.items() if v is not None}).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def post_json(path, obj, timeout=120):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(
        f"{BASE}{path}", data=data, method="POST", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".aif", ".aiff", ".ogg", ".opus"}


def upload(path, timeout=600):
    boundary = uuid.uuid4().hex
    name = os.path.basename(path)
    field = "audio" if os.path.splitext(name)[1].lower() in AUDIO_EXT else "image"
    ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        blob = f.read()
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="{field}"; filename="{name}"\r\n'.encode()
    body += f"Content-Type: {ctype}\r\n\r\n".encode()
    body += blob + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{BASE}/upload",
        data=body,
        method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def submit(**fields):
    return post_form("/queue/add", {k: v for k, v in fields.items() if v is not None})


def find_job(job_id):
    d = get("/status")
    pools = []
    if d.get("current"):
        pools.append(d["current"])
    pools += d.get("queue") or []
    pools += d.get("history") or []
    for j in pools:
        if j and j.get("id") == job_id:
            return j
    return None


TERMINAL = {"done", "failed", "cancelled", "stopped", "error"}


def wait(job_id, timeout=7200, every=20):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        j = find_job(job_id)
        if j:
            st = j.get("status")
            prog = j.get("progress") or {}
            line = f"{st} {prog.get('phase', '')} {prog.get('phase_label', '')}"
            if line != last:
                print(line, flush=True)
                last = line
            if st in TERMINAL:
                return j
        time.sleep(every)
    raise TimeoutError(job_id)


def cmd_status(_):
    d = get("/status")
    print(json.dumps({
        "running": d.get("running"),
        "current": d.get("current"),
        "queue": len(d.get("queue") or []),
        "memory": d.get("memory"),
        "engines": get("/agents/info").get("engines"),
    }, indent=2)[:6000])


def cmd_models(_):
    d = get("/models")
    for r in d.get("repos", []):
        print(f"{r['key']:<20} {str(r.get('size_gb')):>7} GB  complete={r.get('complete')}  {r.get('name')}")


def cmd_image(a):
    refs = []
    for p in a.ref or []:
        up = upload(p)
        refs.append(up["path"])
        print("uploaded", up["path"])
    payload = {
        "prompt": a.prompt,
        "n": a.n,
        "aspect": a.aspect,
        "engine_override": a.engine or "auto",
    }
    if refs:
        payload["refs"] = refs
    print("generating image ...", flush=True)
    r = post_json("/image/generate", payload, timeout=a.timeout)
    print(json.dumps(r, indent=2)[:4000])


def cmd_generate(a):
    fields = dict(mode=a.mode, prompt=a.prompt, width=a.width, height=a.height,
                  frames=a.frames, frame_rate=a.fps, seed=a.seed, quality=a.quality,
                  temporal_mode=a.temporal, enhance=a.enhance, upscale=a.upscale,
                  label=a.label)
    if a.image:
        fields["image"] = upload(a.image)["path"]
        print("image ->", fields["image"])
    if a.audio:
        fields["audio"] = upload(a.audio)["path"]
        print("audio ->", fields["audio"])
    if a.negative:
        fields["negative_prompt"] = a.negative
    r = submit(**fields)
    print("queued", r)
    if a.wait:
        j = wait(r["id"], timeout=a.timeout)
        print(json.dumps(j, indent=2)[:4000])
        out = j.get("output_path") or j.get("output")
        if out:
            print("OUTPUT:", out)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("models").set_defaults(fn=cmd_models)

    pi = sub.add_parser("image")
    pi.add_argument("--prompt", required=True)
    pi.add_argument("--n", type=int, default=1)
    pi.add_argument("--aspect", default="16:9")
    pi.add_argument("--engine", default=None)
    pi.add_argument("--ref", action="append")
    pi.add_argument("--timeout", type=int, default=3600)
    pi.set_defaults(fn=cmd_image)

    pg = sub.add_parser("generate")
    pg.add_argument("--mode", default="t2v")
    pg.add_argument("--prompt", required=True)
    pg.add_argument("--negative", default=None)
    pg.add_argument("--width", type=int, default=1280)
    pg.add_argument("--height", type=int, default=704)
    pg.add_argument("--frames", type=int, default=121)
    pg.add_argument("--fps", type=float, default=24)
    pg.add_argument("--seed", type=int, default=-1)
    pg.add_argument("--quality", default="balanced")
    pg.add_argument("--temporal", default="native")
    pg.add_argument("--enhance", default="false")
    pg.add_argument("--upscale", default="off")
    pg.add_argument("--label", default=None)
    pg.add_argument("--image", default=None)
    pg.add_argument("--audio", default=None)
    pg.add_argument("--wait", action="store_true")
    pg.add_argument("--timeout", type=int, default=7200)
    pg.set_defaults(fn=cmd_generate)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
