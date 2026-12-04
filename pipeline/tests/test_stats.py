from hearingstats.stats import drop_loops, interruptions, merge_turns, rounds, talk_seconds


def T(p, s, e):
    return {"p": p, "s": s, "e": e}


def test_takeover_counts():
    got = interruptions([T("sen", 0, 10), T("wit", 9, 15)])
    assert [(x["by"], x["of"], x["t"]) for x in got] == [("wit", "sen", 9)]


def test_backchannel_ignored():
    assert interruptions([T("wit", 0, 20), T("sen", 5, 7)]) == []


def test_clean_handover_ignored():
    assert interruptions([T("sen", 0, 10), T("wit", 10.2, 20)]) == []


def test_boundary_jitter_ignored():
    assert interruptions([T("sen", 0, 10), T("wit", 9.9, 20)]) == []


def test_talking_over_without_yield_ignored():
    assert interruptions([T("wit", 0, 30), T("sen", 5, 12)]) == []


def test_short_interjection_ignored():
    assert interruptions([T("wit", 0, 10), T("sen", 9, 10.4)]) == []


def test_merge_turns_joins_small_gaps():
    got = merge_turns([T("a", 0, 1), T("a", 1.3, 2), T("a", 3, 4)], 0.5)
    assert [(t["s"], t["e"]) for t in got] == [(0, 2), (3, 4)]


def test_rounds_split_by_questioner():
    people = {"w": {"role": "witness"}, "c": {"role": "chair"}, "a": {"role": "member"}, "b": {"role": "member"}}
    excl = [T("c", 0, 3), T("a", 3, 30), T("w", 30, 80), T("c", 80, 83), T("b", 83, 100), T("w", 100, 160)]
    r = rounds(excl, excl, [], people, 0, 160)
    assert [(x["questioner"], x["s"], x["e"]) for x in r] == [("a", 3, 83), ("b", 83, 160)]
    assert r[0]["witness_seconds"] == 50 and r[0]["questioner_seconds"] == 27


def test_talk_seconds_clips():
    assert talk_seconds([T("a", 0, 10)], 5, 20) == {"a": 5}


def W(text):
    return [{"s": i, "e": i + 1, "w": " " + x} for i, x in enumerate(text.split())]


def test_loop_collapsed():
    got = "".join(w["w"] for w in drop_loops(W("Senator Blackburn. Senator Blackburn. Senator Blackburn. Senator Blackburn. Thank you")))
    assert got == " Senator Blackburn. Thank you"


def test_short_repeat_kept():
    text = "no, no, no, no. Thank you. Thank you. Thank you."
    assert "".join(w["w"] for w in drop_loops(W(text))).strip() == text
