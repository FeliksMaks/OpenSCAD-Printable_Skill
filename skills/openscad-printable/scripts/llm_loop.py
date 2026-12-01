#!/usr/bin/env python3
"""Any LLM behind an OpenAI-compatible chat API writes a printable OpenSCAD model from a spec; every answer is
checked with check_scad.py and its problems go back until it passes. Python 3.9+ standard library only.

    python llm_loop.py spec.txt workdir --base-url http://127.0.0.1:8080/v1 --model NAME [options]

  --api-key KEY         or OPENAI_API_KEY (not needed for most local servers)
  --rounds 6            attempts
  --max X,Y,Z           size limit in mm
  --temp 0.5            sampling temperature
  --max-tokens 16000    answer budget (reasoning models need room)
  --reasoning-effort E  sent only when given (servers that support it)
  --start FILE.scad     continue from an existing program instead of a fresh answer
  --feedback "TEXT"     extra problems to fix, e.g. what you saw in the preview (with --start)

Writes workdir/r<N>.scad, .stl, .png, raw_<N>.txt (the full answer) and runs.jsonl (tokens, seconds, tok/s, ok)."""
import argparse, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_scad  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("spec"); ap.add_argument("workdir")
ap.add_argument("--base-url", default="http://127.0.0.1:8080/v1"); ap.add_argument("--model", default="local")
ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", ""))
ap.add_argument("--rounds", type=int, default=6); ap.add_argument("--max", default="")
ap.add_argument("--temp", type=float, default=0.5); ap.add_argument("--max-tokens", type=int, default=16000)
ap.add_argument("--reasoning-effort"); ap.add_argument("--start"); ap.add_argument("--feedback", default="")
a = ap.parse_args()
os.makedirs(a.workdir, exist_ok=True)

skill = open(os.path.join(HERE, "..", "SKILL.md"), encoding="utf-8").read()
rules = skill[skill.index("## 2. The rules"):skill.index("## 3. Check from the files")]
system = "You write OpenSCAD programs for FDM 3D printing. Follow these rules exactly:\n\n" + rules
spec = open(a.spec, encoding="utf-8").read()
if "```" not in spec:
    spec += "\n\nReply with the whole program in one ```openscad code block, then one short sentence."
msgs = [{"role": "system", "content": system}, {"role": "user", "content": spec}]
if a.start:
    code0 = open(a.start, encoding="utf-8").read()
    msgs += [{"role": "assistant", "content": "```openscad\n" + code0 + "\n```"}]
    first = check_scad.run([a.start, "--max", a.max] if a.max else [a.start])
    probs = first["problems"] + ([a.feedback] if a.feedback else [])
    if not probs:
        print("the start file already passes; add --feedback to change it"); sys.exit(0)
    msgs += [{"role": "user", "content": "I rendered and checked it. Problems:\n- " + "\n- ".join(probs) +
              "\nFix them and return the whole program in one ```openscad block."}]


def chat(msgs):
    body = {"model": a.model, "messages": msgs, "max_tokens": a.max_tokens, "temperature": a.temp}
    if a.reasoning_effort: body["reasoning_effort"] = a.reasoning_effort
    hdr = {"Content-Type": "application/json"}
    if a.api_key: hdr["Authorization"] = "Bearer " + a.api_key
    req = urllib.request.Request(a.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(), headers=hdr)
    t = time.time()
    out = json.loads(urllib.request.urlopen(req, timeout=3600).read())
    m = out["choices"][0]["message"]
    return m.get("content") or "", m.get("reasoning_content") or "", out.get("usage", {}), time.time() - t


last = None
for n in range(1, a.rounds + 1):
    content, reasoning, u, dt = chat(msgs)
    open(os.path.join(a.workdir, f"raw_{n}.txt"), "w", encoding="utf-8").write(
        ("REASONING:\n" + reasoning + "\n\n" if reasoning else "") + "CONTENT:\n" + content)
    ct = u.get("completion_tokens", 0)
    rec = {"round": n, "tokens": ct, "seconds": round(dt, 1), "tok_s": round(ct / max(dt, 1e-9), 1)}
    blocks = re.findall(r"```(?:openscad|scad)?\s*\n(.*?)(?:```|\Z)", content, re.S)
    if not blocks:
        rec["ok"] = False; rec["note"] = "no code block (see raw_%d.txt)" % n
        print(json.dumps(rec), flush=True)
        open(os.path.join(a.workdir, "runs.jsonl"), "a").write(json.dumps(rec) + "\n")
        msgs += [{"role": "assistant", "content": content[-3000:]},
                 {"role": "user", "content": "Every choice is already made; do not reconsider. Reply with the whole "
                                             "program in one ```openscad block, nothing else."}]
        continue
    code = max(blocks, key=len)
    scad = os.path.join(a.workdir, f"r{n}.scad")
    open(scad, "w", encoding="utf-8").write(code)
    r = check_scad.run([scad, "--max", a.max] if a.max else [scad])
    rec.update({"ok": r["ok"], "bbox_mm": r.get("bbox_mm"), "pieces": len(r.get("pieces") or [])})
    print(json.dumps(rec), flush=True)
    open(os.path.join(a.workdir, "runs.jsonl"), "a").write(json.dumps(rec) + "\n")
    if r["ok"]:
        print("PASS", scad, "- now look at", r.get("preview")); break
    fb = "I rendered and checked it. Problems:\n- " + "\n- ".join(r["problems"])
    if last is not None and code.strip() == last.strip():
        fb += "\nYou sent the same program again; change the parts the problems name."
    last = code
    msgs += [{"role": "assistant", "content": "```openscad\n" + code + "\n```"},
             {"role": "user", "content": fb + "\nFix them and return the whole program in one ```openscad block."}]
