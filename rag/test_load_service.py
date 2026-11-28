"""Offline tests for the load test itself, with a fake desk. Run from the rag folder: uv run python test_load_service.py
It checks that the harness reports shedding and rate limits honestly, and that a failure would show up as a failure."""
import time

import load_service as ls
from limits import TokenBucket

n = 0


def check(name, cond):
    global n
    n += 1
    assert cond, name
    print("ok ", name)


def fake(delay=0.15, behavior="answer", answer="reply"):
    def handle(message):
        time.sleep(delay)
        return {"case_id": "case_20261128_aaaaaaaaaaaa", "behavior": behavior, "answer": answer, "citations": [],
                "review": {"needed": False, "queued": False, "item_id": None, "error": ""}}
    return handle


# percentile and classification
check("percentile of nothing is zero", ls.percentile([], 95) == 0.0)
check("percentile uses the nearest rank", ls.percentile(list(range(1, 101)), 95) == 95 and ls.percentile([5], 50) == 5)
ok_body = {"behavior": "answer", "answer": "x", "case_id": "c"}
check("a good 200 is answered", ls.classify(200, ok_body, {}) == "answered")
check("a 200 with no answer is a bad answer", ls.classify(200, {**ok_body, "answer": " "}, {}) == "bad_answer")
check("a 200 with an unknown behavior is a bad answer", ls.classify(200, {**ok_body, "behavior": "x"}, {}) == "bad_answer")
check("429 with a Retry-After is rate limited",
      ls.classify(429, {"detail": "too many requests"}, {"retry-after": "6"}) == "rate_limited")
check("429 without a Retry-After is unexpected", ls.classify(429, {"detail": "too many requests"}, {}) == "unexpected")
check("503 busy with a Retry-After is busy",
      ls.classify(503, {"detail": "the service is busy"}, {"retry-after": "5"}) == "busy")
check("503 busy without a Retry-After is an error", ls.classify(503, {"detail": "the service is busy"}, {}) == "error")
check("the daily cap is its own outcome",
      ls.classify(503, {"detail": "the service has reached its daily limit"}, {}) == "daily_cap")
check("a 500 is an error", ls.classify(500, {"detail": "the service could not answer"}, {}) == "error")
check("an unlisted detail is not accepted", ls.classify(503, {"detail": "oops"}, {}) == "error")

# the phases, with a fake desk
SLOTS = 3
quick = TokenBucket(60, 5)  # refills one a second, so the Retry-After is one second and the test stays short
phases = ls.run_all(fake(), SLOTS, 3000, quick)
a, b, c = phases
check("A: as many callers as slots are all answered", a["counts"] == {"answered": SLOTS} and a["pass"])
check("A: latency is measured", a["p50_ms"] >= 100 and a["p95_ms"] >= a["p50_ms"])
check("B: more callers than slots are answered or told busy",
      set(b["counts"]) <= {"answered", "busy"} and b["counts"].get("busy", 0) >= 1 and b["pass"])
check("B: the slots are never exceeded", b["counts"].get("answered", 0) <= SLOTS * 3)
check("C: the first requests pass, then the limiter answers", c["counts"].get("answered", 0) >= 1 and c["counts"].get("rate_limited", 0) >= 1)
check("C: waiting the Retry-After lets the next request through", c["after_wait"] == "answered" and c["pass"])

# the harness must be able to fail
check("A fails when latency is over the limit", not ls.phase_a(fake(0.3), SLOTS, 100)["pass"])
check("A fails when the desk returns an empty answer", not ls.phase_a(fake(answer=""), SLOTS, 3000)["pass"])


def broken(message):
    raise RuntimeError("x")


check("A fails when the desk raises (a 500)", not ls.phase_a(broken, SLOTS, 3000)["pass"])
check("B fails when nothing is shed", not ls.phase_b(fake(0.0), 100)["pass"])
check("C fails when the limiter never answers", not ls.phase_c(fake(0.0), SLOTS, TokenBucket(600000, 1000))["pass"])

print(f"\n{n} checks passed")
