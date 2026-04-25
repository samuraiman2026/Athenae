import json, os, re, sys

session_id = sys.argv[1] if len(sys.argv) > 1 else "d2edc8c0"
log_file   = f"logs/{session_id}/codex.jsonl"
out_dir    = f"output/{session_id}"

with open(log_file) as f:
    entries = [json.loads(l) for l in f if l.strip()]

builds = [e for e in entries if e["content"]["stage"] == "Build"]
if not builds:
    print(f"No Build stage found in session {session_id}")
    sys.exit(1)

code = builds[-1]["content"]["data"]["output"]

pattern = re.compile(
    r"###\s+`([^`]+)`\s*\n```[^\n]*\n(.*?)```",
    re.DOTALL
)

written = []
for path, content in pattern.findall(code):
    full = os.path.join(out_dir, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(content)
    written.append((path, len(content.splitlines())))

print(f"Wrote {len(written)} files to {out_dir}/\n")
for p, lines in written:
    print(f"  {p}  ({lines} lines)")
