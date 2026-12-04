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
    turns, started, inserted = [], False, False
    for line in lines:
        if "[Whereupon" in line and "adjourned" in line:
            break
        m = LABEL.match(line)
        if m:
            started, inserted = True, False
            turns.append([m.group(1), m.group(2)])
        elif line.strip().startswith("["):
            inserted = inserted or "follows" in line
        elif started and turns and not inserted:
            turns[-1][1] += " " + line.strip()
    return [(who, " ".join(t.split())) for who, t in turns]


def accuracy(slug):
    h = load_hearing(slug)
    labels = h["official_labels"]
    name = h["official_transcript"].rsplit("/", 1)[-1]
    turns = official_turns(RAW / "official" / name)
    off = {}
    for who, t in turns:
        pid = labels.get(who, who)
        off[pid] = off.get(pid, 0) + len(t.split())
    stats = read_json(out_dir(slug) / "stats.json")["people"]
    ours = {k: v["words"] for k, v in stats.items() if k != "unknown"}
    to, tu = sum(off.values()), sum(ours.values())
    rows = []
    for pid in sorted(set(off) | set(ours), key=lambda k: -off.get(k, 0)):
        rows.append((pid, off.get(pid, 0), ours.get(pid, 0), off.get(pid, 0) / to, ours.get(pid, 0) / tu))
    return {
        "rows": rows,
        "official_turns": len(turns),
        "official_words": to,
        "our_words": tu,
        "unidentified_words": stats.get("unknown", {}).get("words", 0),
        "max_error": max(abs(b - a) for *_, a, b in rows),
    }


def compare(slug):
    acc = accuracy(slug)
    print(f"{'person':<12}{'official':>10}{'ours':>8}{'off %':>8}{'ours %':>8}{'diff':>7}")
    for pid, x, y, a, b in acc["rows"]:
        print(f"{pid:<12}{x:>10}{y:>8}{a * 100:>7.1f}%{b * 100:>7.1f}%{(b - a) * 100:>+6.1f}")
    print(f"official turns {acc['official_turns']}, official words {acc['official_words']}, our words {acc['our_words']}, unidentified words {acc['unidentified_words']}")
    print(f"largest share error: {acc['max_error'] * 100:.1f} points")


def _grams(text, n=3):
    toks = re.findall(r"[a-z0-9']+", text.lower())
    return [" ".join(toks[i:i + n]) for i in range(len(toks) - n + 1)]


def match(slug):
    from .stats import assign_words, transcript_turns

    h = load_hearing(slug)
    labels = h["official_labels"]
    name = h["official_transcript"].rsplit("/", 1)[-1]
    off = {}
    for who, t in official_turns(RAW / "official" / name):
        off.setdefault(labels.get(who, who), set()).update(_grams(t))
    df = {}
    for gs in off.values():
        for g in gs:
            df[g] = df.get(g, 0) + 1
    od = out_dir(slug)
    words = read_json(od / "words.json")["words"]
    excl = sorted(({"s": s["s"], "e": s["e"], "p": s["spk"]} for s in read_json(od / "diarization.json")["exclusive"]), key=lambda x: x["s"])
    mine = {}
    secs = {}
    first = {}
    for t in transcript_turns(assign_words(words, excl)):
        mine.setdefault(t["p"], []).extend(_grams(t["text"]))
        secs[t["p"]] = secs.get(t["p"], 0) + t["e"] - t["s"]
        first.setdefault(t["p"], t["s"])
    for spk in sorted(mine, key=lambda k: -secs[k]):
        gs = mine[spk]
        score = {}
        for g in gs:
            if g in df:
                w = 1 / df[g]
                for pid, s in off.items():
                    if g in s:
                        score[pid] = score.get(pid, 0) + w
        tot = sum(score.values()) or 1
        best = sorted(score.items(), key=lambda kv: -kv[1])[:3]
        print(f"{spk}  {secs[spk] / 60:6.1f} min  first {first[spk]:7.0f}s  " + "  ".join(f"{p} {v / tot:.2f}" for p, v in best))
