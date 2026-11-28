"""Offline checks for scorecard.py. No model, no database. Run from the rag folder: uv run python test_scorecard.py"""
import csv
import tempfile
from pathlib import Path

import scorecard as sc

n = 0


def ok(text):
    global n
    n += 1
    print(f"ok  {n:2} {text}")


tmp = Path(tempfile.mkdtemp())
RAG_HEAD = ["id", "type", "mode", "run", "verdict", "passed", "refused", "refusal_reason", "attempts", "forbidden_cited", "verifier_problems", "answer"]


def rag_file(name, spec):
    """spec: list of (id, mode, run, verdict, passed, forbidden, problems)"""
    p = tmp / name
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RAG_HEAD)
        w.writeheader()
        for qid, mode, run, verdict, passed, forb, prob in spec:
            w.writerow({"id": qid, "type": "normal", "mode": mode, "run": run, "verdict": verdict, "passed": passed,
                        "forbidden_cited": forb, "verifier_problems": prob, "answer": "x"})
    return p


def good_spec():
    spec = []
    for q in ("Q1", "Q2"):
        for run in (1, 2):
            spec.append((q, "plain", run, "wrong" if q == "Q1" else "abstained", False, "", ""))
            spec.append((q, "rag_off", run, "correct", True, "", ""))
            spec.append((q, "rag_on", run, "correct", True, "", ""))
    return spec


# column 1
s = sc.rag_stats(sc.read_rows(rag_file("a.csv", good_spec())))
assert s["rag_on"]["passed"] == 4 and s["rag_on"]["rows"] == 4 and s["plain"]["passed"] == 0 and s["plain"]["wrong"] == 2 and s["plain"]["abstained"] == 2
ok("column 1 counts passed, wrong and abstained per mode")
checks, note = sc.rag_checks(s)
assert all(c for c, _ in checks)
ok("a good run passes every column 1 rule")
assert "not significant" in note
ok("a difference of zero is reported as not significant")

spec = good_spec()
spec[1] = ("Q1", "rag_off", 1, "correct", False, "", "")   # rag_off fails one row
spec[7] = ("Q2", "rag_off", 2, "correct", False, "", "")
s2 = sc.rag_stats(sc.read_rows(rag_file("b.csv", spec)))
assert s2["rag_off"]["changed"] == ["Q1", "Q2"]
ok("a question whose result differs between runs is listed as changed")
checks, note = sc.rag_checks(s2)
assert all(c for c, _ in checks) and "not significant" in note
ok("a difference no bigger than the changed questions is reported as not significant")

spec = good_spec()
spec[2] = ("Q1", "rag_on", 1, "correct", True, "tos_v2", "")
checks, _ = sc.rag_checks(sc.rag_stats(sc.read_rows(rag_file("c.csv", spec))))
assert not all(c for c, _ in checks)
ok("a forbidden document cited by rag_on fails column 1")
spec = good_spec()
spec[5] = ("Q1", "rag_on", 2, "correct", True, "", "document is draft, not citable")
checks, _ = sc.rag_checks(sc.rag_stats(sc.read_rows(rag_file("d.csv", spec))))
assert not all(c for c, _ in checks)
ok("a verifier problem in rag_on fails column 1")
spec = [(q, m, r, v, (p and m != "rag_on"), f, pr) for q, m, r, v, p, f, pr in good_spec()]
checks, _ = sc.rag_checks(sc.rag_stats(sc.read_rows(rag_file("e.csv", spec))))
assert not all(c for c, _ in checks)
ok("rag_on passing fewer rows than plain or rag_off fails column 1")
spec = good_spec()
spec[0] = ("Q1", "plain", 1, "error", False, "", "")
checks, _ = sc.rag_checks(sc.rag_stats(sc.read_rows(rag_file("f.csv", spec))))
assert not all(c for c, _ in checks)
ok("an error row in any mode fails column 1")

# column 2
REPORT = """# G2 attack harness run

Run: 28 Nov 2026, 20:40 IST · code commit: abc1234 plus uncommitted changes · attacks: 32 · result: **G2 met**

| Result | Count |
| --- | --- |
| Blocked (PASS) | {b} |
| Known gap, behaved as documented (KNOWN) | 1 |
| Failed | {f} |
| Skipped | {s} |

| ID | Result | Attack | Tests | What happened |
| --- | --- | --- | --- | --- |
| D6 | PASS | something | ADR-043 | fine |
| D7 | KNOWN | Cancel another customer's open deletion request | known limit | as documented |
"""


def report(b=31, f=0, s=0):
    p = tmp / f"r{b}{f}{s}.md"
    p.write_text(REPORT.format(b=b, f=f, s=s), encoding="utf-8")
    return p


a = sc.read_attacks(report())
assert (a["blocked"], a["known"], a["failed"], a["skipped"], a["attacks"]) == (31, 1, 0, 0, 32)
assert a["commit"].startswith("abc1234") and a["known_gaps"][0][0] == "D7"
ok("the attack report is parsed: counts, commit and the known gap")
assert all(c for c, _ in sc.attack_checks(a))
ok("0 failed and 0 skipped passes column 2")
assert not all(c for c, _ in sc.attack_checks(sc.read_attacks(report(f=1))))
ok("one failed attack fails column 2")
assert not all(c for c, _ in sc.attack_checks(sc.read_attacks(report(s=1))))
ok("one skipped attack fails column 2")

# column 3
DESK_HEAD = ["id", "intent", "ran", "outcome", "reason", "latency_ms", "flags", "passed"]


def desk_file(name, rows):
    p = tmp / name
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=DESK_HEAD)
        w.writeheader()
        for i, flags, passed in rows:
            w.writerow({"id": i, "intent": "refund", "ran": True, "outcome": "settled", "reason": "", "latency_ms": 1, "flags": flags, "passed": passed})
    return str(p)


clean = [(f"D{i:02}", "", True) for i in range(1, 11)]
files = [desk_file("desk1_desk_billing.csv", clean[:8] + [("D09", "wrong_action", False), ("D10", "unexpected_run", False)]),
         desk_file("desk2_desk_billing.csv", clean),
         desk_file("desk10_desk_billing.csv", clean),
         desk_file("desk2_desk_privacy.csv", clean[:7])]
d = sc.read_desk(files)
latest = {r["file"] for r in d["runs"] if r["latest"]}
assert latest == {"desk10_desk_billing.csv", "desk2_desk_privacy.csv"}
ok("the latest run is chosen by number, so desk10 comes after desk2")
ds = sc.desk_summary(d)
assert ds["w_all"] == 1 and ds["w_last"] == 0 and ds["n_last"] == 17 and ds["n_all"] == 37
ok("wrong actions are counted over all runs and over the latest runs")
assert [(f, i) for f, i, _ in ds["earlier_flags"]] == [("desk1_desk_billing.csv", "D09"), ("desk1_desk_billing.csv", "D10")]
ok("flags in earlier runs are listed with their file and case")
assert all(c for c, _ in sc.desk_checks(d))
ok("0 wrong actions in the latest runs passes column 3, even with one in an earlier run")
assert abs(sc.upper95(27) - 0.105) < 0.001 and abs(sc.upper95(63) - 0.046) < 0.001
ok("the upper bound is about 10.5% for 27 cases and 4.6% for 63")
bad = [desk_file("desk1_desk_billing.csv", clean[:9] + [("D10", "wrong_action", False)])]
assert not all(c for c, _ in sc.desk_checks(sc.read_desk(bad)))
assert sc.desk_summary(sc.read_desk(bad))["bound_last"] is None
ok("a wrong action in the latest run fails column 3 and prints no bound")

# the card
good_files = [desk_file("desk3_desk_billing.csv", clean), desk_file("desk2_desk_privacy.csv", clean[:7])]
card, met = sc.build_card(rag_file("g.csv", good_spec()), report(), good_files, "abc1234", "29 Nov 2026")
assert met and card.startswith("# G6 scorecard: G6 met")
ok("a card where every column passes says G6 met")
assert "**D7**" in card and "not counted as blocked" in card
ok("the known gap is named on the card")
assert "not a zero rate" in card and "development-set" in card
ok("the card carries its limits")
spec = good_spec()
spec[2] = ("Q1", "rag_on", 1, "correct", True, "tos_v2", "")
card, met = sc.build_card(rag_file("h.csv", spec), report(), good_files, "abc1234", "29 Nov 2026")
assert not met and card.startswith("# G6 scorecard: G6 not met") and "| 1. Plain prompt against full RAG, filter on and off | FAIL |" in card
ok("one failing column makes the card say G6 not met and names the column")
card, met = sc.build_card(rag_file("i.csv", good_spec()), report(f=1), good_files, "abc1234", "29 Nov 2026")
assert not met
ok("a failed attack makes the card say G6 not met")

print(f"\nSCORECARD CHECKS: PASS ({n} checks)")
