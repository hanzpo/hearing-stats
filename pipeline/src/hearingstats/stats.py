from bisect import bisect_right

from .common import r3

RULES = {
    "turn_merge_gap": 0.5,
    "interruption_min_overlap": 0.3,
    "interruption_min_lead": 0.5,
    "interruption_min_hold_after": 1.0,
    "interruption_min_turn": 1.5,
    "round_min_turn": 10.0,
    "round_merge_gap": 2.0,
    "round_min_witness": 10.0,
    "word_snap": 1.0,
    "loop_max_phrase": 8,
    "loop_min_repeats": 4,
    "loop_min_repeats_single": 6,
}


def relabel(segs, spk_map):
    out = []
    for s in segs:
        pid = spk_map.get(s["spk"], "unknown")
        if pid != "ignore":
            out.append({"s": s["s"], "e": s["e"], "p": pid})
    return out


def merge_turns(segs, gap):
    by = {}
    for s in sorted(segs, key=lambda x: (x["p"], x["s"])):
        cur = by.setdefault(s["p"], [])
        if cur and s["s"] - cur[-1]["e"] <= gap:
            cur[-1]["e"] = max(cur[-1]["e"], s["e"])
        else:
            cur.append(dict(s))
    turns = [t for ts in by.values() for t in ts]
    return sorted(turns, key=lambda t: (t["s"], t["e"], t["p"]))


def overlap_len(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def talk_seconds(turns, lo=0.0, hi=float("inf")):
    acc = {}
    for t in turns:
        d = overlap_len(t["s"], t["e"], lo, hi)
        if d > 0:
            acc[t["p"]] = acc.get(t["p"], 0.0) + d
    return acc


def drop_loops(words):
    import re

    keys = [re.sub(r"[^a-z0-9']", "", w["w"].lower()) for w in words]
    drop = set()
    i = 0
    while i < len(words):
        jumped = False
        for n in range(1, RULES["loop_max_phrase"] + 1):
            need = RULES["loop_min_repeats_single"] if n == 1 else RULES["loop_min_repeats"]
            phrase = keys[i:i + n]
            if len(phrase) < n or not all(phrase):
                break
            k = 1
            while keys[i + k * n:i + (k + 1) * n] == phrase:
                k += 1
            if k >= need:
                drop.update(range(i + n, i + k * n))
                i += k * n
                jumped = True
                break
        if not jumped:
            i += 1
    return [w for j, w in enumerate(words) if j not in drop]


def assign_words(words, exclusive):
    starts = [s["s"] for s in exclusive]
    out = []
    for w in words:
        mid = (w["s"] + w["e"]) / 2
        i = bisect_right(starts, mid) - 1
        pid = None
        if i >= 0 and exclusive[i]["s"] <= mid < exclusive[i]["e"]:
            pid = exclusive[i]["p"]
        else:
            best = RULES["word_snap"]
            for j in (i, i + 1):
                if 0 <= j < len(exclusive):
                    d = min(abs(mid - exclusive[j]["s"]), abs(mid - exclusive[j]["e"]))
                    if d <= best:
                        best, pid = d, exclusive[j]["p"]
        out.append({**w, "p": pid or "unknown"})
    return out


def transcript_turns(words):
    turns = []
    for w in words:
        if turns and turns[-1]["p"] == w["p"]:
            turns[-1]["e"] = w["e"]
            turns[-1]["words"].append(w["w"])
        else:
            turns.append({"s": w["s"], "e": w["e"], "p": w["p"], "words": [w["w"]]})
    return [{"s": t["s"], "e": t["e"], "p": t["p"], "text": "".join(t["words"]).strip()} for t in turns]


def correct(turns, corrections):
    import re
    pats = [(re.compile(r"(?<!\w)" + re.escape(a) + r"(?!\w)"), b) for a, b in corrections]
    for t in turns:
        for pat, b in pats:
            t["text"] = pat.sub(b, t["text"])
    return turns


def interruptions(turns):
    found = []
    for b in turns:
        if b["p"] == "unknown" or b["e"] - b["s"] < RULES["interruption_min_turn"]:
            continue
        for a in turns:
            if a["s"] > b["s"]:
                break
            if a["p"] in (b["p"], "unknown"):
                continue
            if not (a["s"] + RULES["interruption_min_lead"] <= b["s"] < a["e"]):
                continue
            ov = overlap_len(a["s"], a["e"], b["s"], b["e"])
            if ov < RULES["interruption_min_overlap"]:
                continue
            if a["e"] >= b["e"] or b["e"] - a["e"] < RULES["interruption_min_hold_after"]:
                continue
            found.append({"t": r3(b["s"]), "by": b["p"], "of": a["p"], "overlap": r3(ov), "cut_at": r3(a["e"])})
    return sorted(found, key=lambda x: (x["t"], x["by"], x["of"]))


def rounds(exclusive, turns, ints, people, start, end):
    witnesses = {k for k, v in people.items() if v["role"] == "witness"}
    floor = merge_turns([s for s in exclusive if s["s"] >= start], RULES["round_merge_gap"])
    marks, cur = [], None
    for t in floor:
        if t["p"] in witnesses or t["p"] not in people:
            continue
        if t["e"] - t["s"] >= RULES["round_min_turn"] and t["p"] != cur:
            marks.append((t["s"], t["p"]))
            cur = t["p"]
    out = []
    for i, (s, p) in enumerate(marks):
        e = marks[i + 1][0] if i + 1 < len(marks) else end
        secs = talk_seconds(turns, s, e)
        wsec = sum(v for k, v in secs.items() if k in witnesses)
        if wsec < RULES["round_min_witness"]:
            continue
        inside = [x for x in ints if s <= x["t"] < e]
        out.append({
            "questioner": p,
            "s": r3(s),
            "e": r3(e),
            "seconds": {k: r3(v) for k, v in sorted(secs.items())},
            "questioner_seconds": r3(secs.get(p, 0.0)),
            "witness_seconds": r3(wsec),
            "interruptions_by_questioner": sum(1 for x in inside if x["by"] == p and x["of"] in witnesses),
            "interruptions_of_questioner": sum(1 for x in inside if x["of"] == p and x["by"] in witnesses),
        })
    return out


def outside(items, ranges):
    return [x for x in items if not any(a <= (x["s"] + x["e"]) / 2 < b for a, b in ranges)]


def compute(h, words, diar):
    people = h["people"]
    spk_map = h.get("speakers", {})
    skip = [tuple(r) for r in h.get("exclude", [])]
    segs = outside(relabel(diar["segments"], spk_map), skip)
    excl = sorted(outside(relabel(diar["exclusive"], spk_map), skip), key=lambda x: (x["s"], x["e"]))
    turns = merge_turns(segs, RULES["turn_merge_gap"])
    end = max((t["e"] for t in turns), default=0.0)
    start = float(h.get("questioning_start", 0.0))

    labeled = assign_words(drop_loops(outside(words["words"], skip)), excl)
    tturns = correct(transcript_turns(labeled), h.get("corrections", []))
    ints = [x for x in interruptions(turns) if x["t"] >= start]
    rds = rounds(excl, turns, ints, people, start, end)

    secs = talk_seconds(turns)
    wcount = {}
    for w in labeled:
        wcount[w["p"]] = wcount.get(w["p"], 0) + 1
    per = {}
    for pid in sorted(set(secs) | set(wcount)):
        mine = [r for r in rds if r["questioner"] == pid]
        per[pid] = {
            "seconds": r3(secs.get(pid, 0.0)),
            "words": wcount.get(pid, 0),
            "interruptions_made": sum(1 for x in ints if x["by"] == pid),
            "interrupted": sum(1 for x in ints if x["of"] == pid),
            "rounds": len(mine),
            "round_seconds_own": r3(sum(r["questioner_seconds"] for r in mine)),
            "round_seconds_witness": r3(sum(r["witness_seconds"] for r in mine)),
            "round_interruptions_of_witness": sum(r["interruptions_by_questioner"] for r in mine),
            "round_interrupted_by_witness": sum(r["interruptions_of_questioner"] for r in mine),
        }
    return {
        "rules": RULES,
        "duration": r3(end),
        "questioning_start": r3(start),
        "exclude": [list(r) for r in skip],
        "people": per,
        "rounds": rds,
        "interruptions": ints,
        "turns": [{**t, "s": r3(t["s"]), "e": r3(t["e"])} for t in tturns],
    }
