import html
import re

from .common import RAW, load_hearing, out_dir, read_json

LABEL = re.compile(
    r"^    (The Chairman|The Chair|The Chairwoman|(?:Vice Chairman|Vice Chair|Chair|Chairman|Chairwoman|Ranking Member|Senator|Mr\.|Ms\.|Mrs\.|Dr\.|Professor) "
    r"[A-Z][A-Za-z'-]+(?: [A-Z][A-Za-z'-]+){0,2})\. (.*)$"
)


def official_turns(path):
    text = html.unescape(re.sub(r"<[^>]+>", "", path.read_text()))
    lines = text.splitlines()
    turns, started = [], False
    for line in lines:
        if "[Whereupon" in line and "adjourned" in line:
            break
        m = LABEL.match(line)
        if m:
            started = True
            turns.append([m.group(1), m.group(2)])
        elif started and turns and not line.strip().startswith("["):
            turns[-1][1] += " " + line.strip()
    return [(who, " ".join(t.split())) for who, t in turns]


def compare(slug):
    h = load_hearing(slug)
    labels = h["official_labels"]
    name = h["official_transcript"].rsplit("/", 1)[-1]
    turns = official_turns(RAW / "official" / name)
    off = {}
    for who, t in turns:
        pid = labels.get(who, who)
        off[pid] = off.get(pid, 0) + len(t.split())
    ours = {k: v["words"] for k, v in read_json(out_dir(slug) / "stats.json")["people"].items() if k != "unknown"}
    to, tu = sum(off.values()), sum(ours.values())
    rows = []
    for pid in sorted(set(off) | set(ours), key=lambda k: -off.get(k, 0)):
        a, b = off.get(pid, 0) / to, ours.get(pid, 0) / tu
        rows.append((pid, off.get(pid, 0), ours.get(pid, 0), a, b))
    print(f"{'person':<12}{'official':>10}{'ours':>8}{'off %':>8}{'ours %':>8}{'diff':>7}")
    for pid, x, y, a, b in rows:
        print(f"{pid:<12}{x:>10}{y:>8}{a * 100:>7.1f}%{b * 100:>7.1f}%{(b - a) * 100:>+6.1f}")
    unk = read_json(out_dir(slug) / "stats.json")["people"].get("unknown", {}).get("words", 0)
    print(f"official turns {len(turns)}, official words {to}, our words {tu}, unidentified words {unk}")
    print(f"largest share error: {max(abs(b - a) for *_, a, b in rows) * 100:.1f} points")
