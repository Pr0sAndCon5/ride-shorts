#!/usr/bin/env python3
"""Check short upload copy (titles, descriptions, Reel captions) for the patterns the avoid-ai-writing detector
leaves to judgment. Its detect.js scores 0 on copy this short and treats the rule of three as a judgment call, so a
three-item list passes it. This script flags those patterns, plus the user's own copy rules from the config
("copy" in config.json: require_everywhere, require_meta, meta_no_gear).

Usage: check_copy.py [--meta | --description] FILE|-        (reads stdin with -)
  --description   YouTube description: also require copy.require_everywhere (e.g. a website).
  --meta          Instagram/Facebook caption: require copy.require_everywhere and copy.require_meta (e.g. a
                  hashtag); with copy.meta_no_gear, flag camera and gear talk.
  (neither)       a title or tags: patterns only.
Exit 0 if clean, 1 if anything was flagged. Hits are prompts to review, not automatic fixes: a real three-item
list (three places actually visited) can stay."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rs_config  # noqa: E402

ITEM = r"[^,.;:!?\n]{2,60}"
NOT_ITEM = r"(?!(?:including|with|which|who|where|when|while|because|so|but)\b)"  # a clause, not a list item
TRIAD = re.compile(rf"({ITEM}),\s+{NOT_ITEM}({ITEM}),?\s+(?:and|or|plus)\s+({ITEM})", re.I)
GEAR = re.compile(r"\b(x4|insta360|360 cam\w*|camera|sensors?|gyro\w*|imu|filmed (?:on|with)|shot (?:on|with)|"
                  r"captured (?:on|with)|gopro|reframe\w*)\b", re.I)
STOCK = re.compile(r"\b(epic|unforgettable|breathtaking|stunning|journey|adventure awaits|vibes?|"
                   r"you won'?t believe|wait for it|must[- ]see|ultimate)\b", re.I)


def check(text, meta=False, site=False, rules=None):
    rules = rules if rules is not None else rs_config.load()["copy"]
    out = []
    body = re.sub(r"#\w+", "", text)
    body = re.sub(r"^\s*\S+\.(?:com|net|org)\S*\s*$", "", body, flags=re.M | re.I)  # link-only lines
    body = re.sub(r"\b(St|Mt|Ft|Dr|Jr|Sr|Mr|Mrs|Ms|Hwy|Rd|Ave)\.", r"\1", body)  # abbreviations don't end sentences
    for m in TRIAD.finditer(body):
        out.append(f"three-item list: \"{m.group(0).strip()}\" (keep only if all three are real and needed; "
                   "otherwise cut to two or write a sentence)")
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    i = 0
    while i < len(sents) - 2:
        trio = sents[i:i + 3]
        if all(len(s.split()) <= 4 for s in trio):
            out.append(f"three short fragments in a row: \"{' '.join(trio)}\" (staccato triad)")
            i += 3
        else:
            i += 1
    if "—" in text:
        out.append("em dash: use a period or comma")
    for m in STOCK.finditer(body):
        out.append(f"stock hype word: \"{m.group(0)}\"")
    tags = re.findall(r"#\w+", text)
    if len(tags) > 5:
        out.append(f"{len(tags)} hashtags (use 3-5)")
    if site:
        for need in rules.get("require_everywhere", []):
            if need.lower() not in text.lower():
                out.append(f"missing {need}")
    if meta:
        if rules.get("meta_no_gear"):
            for m in GEAR.finditer(body):
                out.append(f"gear/technical mention \"{m.group(0)}\" (your config says Meta captions skip gear talk)")
        for need in rules.get("require_meta", []):
            if need.lower() not in text.lower():
                out.append(f"missing {need}")
    return out


def main(argv):
    meta = "--meta" in argv
    site = meta or "--description" in argv
    args = [a for a in argv if a not in ("--meta", "--description")]
    if len(args) != 1:
        sys.stderr.write(__doc__)
        return 2
    text = sys.stdin.read() if args[0] == "-" else open(args[0], encoding="utf-8").read()
    hits = check(text, meta, site)
    for h in hits:
        print("FLAG", h)
    print("clean" if not hits else f"{len(hits)} flag(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
