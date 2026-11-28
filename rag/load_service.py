"""A light load test of the desk service. Every answer must be a real answer or a clear refusal to take the request.

Three phases, with thresholds fixed before the first run:

  A  as many callers at once as the service has slots: every request must be answered, none shed or failed
  B  three times as many callers as slots: each request is answered or told "busy" with a Retry-After; never an error
  C  one caller sending requests back to back: the first few are answered, then "too many requests" with a
     Retry-After, and waiting that long makes the next request succeed. Phase C uses an instant desk: the limiter
     lives in the service, and a slow desk would let it refill between requests (run 1 showed exactly that, with
     12 answers and no limit, so the file load_run1.json is kept as the record of the mistake)

"Clear" means a status and a detail from a closed list. A 500, a dropped connection, an empty answer or a detail
nobody listed is a failure. Latency is reported (p50, p95, max) and phase A has a limit.

Live run (real retrieval, simulated model time):  uv run python load_service.py --model-delay 2 --tag run1
Needs DATABASE_URL (the desk_service login) and the embedding model. It makes no model calls and writes nothing.
"""
import argparse
import json
import math
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from limits import DailyCap, TokenBucket
from service import create_app

OUT = Path(__file__).resolve().parent.parent / "eval" / "results"
KEY = "load-test-key-0123456789"
HEADERS = {"X-API-Key": KEY}
BEHAVIORS = {"answer", "partial", "refuse", "clarify", "escalate"}
DETAILS = {"too many requests", "the service is busy", "the service has reached its daily limit",
           "the service could not answer", "unauthorized", "invalid request"}
QUESTIONS = ["How long do I have to ask for a refund?", "Can I cancel my annual plan?",
             "How much does the Pro plan cost per month in euros?", "What happens to my data if I close my account?",
             "Do you offer a student discount?", "How do I change my billing currency?"]


def percentile(values, p):
    """Nearest-rank percentile. Empty input gives 0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def classify(status: int, body, headers) -> str:
    """One word for what came back. Only the first three are acceptable outcomes."""
    body = body if isinstance(body, dict) else {}
    wait = headers.get("retry-after", "")
    if status == 200:
        good = body.get("behavior") in BEHAVIORS and isinstance(body.get("answer"), str) and body["answer"].strip() and body.get("case_id")
        return "answered" if good else "bad_answer"
    if status == 429 and body.get("detail") == "too many requests" and wait.isdigit():
        return "rate_limited"
    if status == 503 and body.get("detail") == "the service is busy" and wait.isdigit():
        return "busy"
    if status == 503 and body.get("detail") == "the service has reached its daily limit":
        return "daily_cap"
    return "error" if status >= 500 else "unexpected"


def one(app, question: str, barrier=None) -> dict:
    client = TestClient(app)
    if barrier is not None:
        barrier.wait(timeout=30)
    t0 = time.perf_counter()
    try:
        r = client.post("/v1/messages", json={"message": question}, headers=HEADERS)
        kind = classify(r.status_code, r.json(), {k.lower(): v for k, v in r.headers.items()})
        return {"kind": kind, "status": r.status_code, "ms": (time.perf_counter() - t0) * 1000,
                "wait": int(r.headers.get("retry-after", 0) or 0)}
    except Exception as exc:  # the class name only
        return {"kind": "exception", "status": 0, "ms": (time.perf_counter() - t0) * 1000, "wait": 0, "error": type(exc).__name__}


def wave(app, callers: int) -> list[dict]:
    """`callers` requests that all start together."""
    barrier = threading.Barrier(callers)
    with ThreadPoolExecutor(max_workers=callers) as pool:
        futures = [pool.submit(one, app, QUESTIONS[i % len(QUESTIONS)], barrier) for i in range(callers)]
        return [f.result() for f in futures]


def counts(results):
    out = {}
    for r in results:
        out[r["kind"]] = out.get(r["kind"], 0) + 1
    return out


def latency(results):
    ms = [r["ms"] for r in results if r["kind"] == "answered"]
    return {"p50_ms": round(percentile(ms, 50)), "p95_ms": round(percentile(ms, 95)), "max_ms": round(max(ms, default=0))}


def make_app(handle, slots, limiter=None):
    return create_app(handle=handle, keys={"load": KEY}, limiter=limiter or TokenBucket(6000, 1000),
                      cap=DailyCap(100000), max_concurrent=slots)


def phase_a(handle, slots, p95_limit_ms):
    res = wave(make_app(handle, slots), slots)
    c, lat = counts(res), latency(res)
    return {"phase": "A", "callers": slots, "counts": c, **lat,
            "pass": c == {"answered": slots} and lat["p95_ms"] <= p95_limit_ms}


def phase_b(handle, slots):
    callers = slots * 3
    res = wave(make_app(handle, slots), callers)
    c = counts(res)
    ok = set(c) <= {"answered", "busy"} and c.get("answered", 0) >= 1 and c.get("busy", 0) >= 1
    return {"phase": "B", "callers": callers, "counts": c, **latency(res), "pass": ok}


def phase_c(handle, slots, limiter, requests=12):
    app = make_app(handle, slots, limiter)
    seq = [one(app, QUESTIONS[i % len(QUESTIONS)]) for i in range(requests)]
    limited = [r for r in seq if r["kind"] == "rate_limited"]
    wait = max((r["wait"] for r in limited), default=0)
    time.sleep(wait)
    after = one(app, QUESTIONS[0])
    c = counts(seq)
    ok = (set(c) <= {"answered", "rate_limited"} and c.get("answered", 0) >= 1 and c.get("rate_limited", 0) >= 1
          and seq[0]["kind"] == "answered" and after["kind"] == "answered")
    return {"phase": "C", "callers": 1, "counts": c, "waited_s": wait, "after_wait": after["kind"], "pass": ok}


def instant_handle(message):
    """A desk that answers at once, so phase C is limited by the caller's speed and not by the desk."""
    return {"case_id": "case_20261128_aaaaaaaaaaaa", "behavior": "answer", "answer": "Canned answer.", "citations": [],
            "review": {"needed": False, "queued": False, "item_id": None, "error": ""}}


def run_all(handle, slots, p95_limit_ms, limiter, fast_handle=None):
    return [phase_a(handle, slots, p95_limit_ms), phase_b(handle, slots),
            phase_c(fast_handle or handle, slots, limiter)]


def live_handle(model_delay):
    """Real retrieval and the real handler. Only the answer model is replaced, by a canned answer after a delay."""
    import desk
    import handler
    import tracing

    tracing.use_client(None)
    desk.classify = lambda q: {"label": "normal", "confidence": 1.0, "fallback_reason": "", "clarifying_question": ""}

    def parts(user, labels):
        time.sleep(model_delay)
        doc, _, clause = sorted(labels)[0].partition(" ")
        part = {"part": "question", "covered": True, "answer": "Canned answer for the load test.",
                "citations": [{"doc_id": doc, "clause_id": clause}]}
        return {"result": {"parts": [part]}, "attempts": 1, "log": []}

    desk.parts_with_retry = parts

    def no_triage(q):
        raise RuntimeError("triage is not part of this test")

    return lambda q: handler.handle_message(q, triage_fn=no_triage, enqueue_fn=lambda r: "x",
                                            trace_fn=lambda r, ms: None, route_fn=lambda p: "x")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-delay", type=float, default=2.0, help="seconds the simulated answer model takes")
    ap.add_argument("--slots", type=int, default=4)
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()
    handle = live_handle(args.model_delay)
    handle("How long do I have to ask for a refund?")  # warm up: loads the embedding model
    limit = int((args.model_delay + 15) * 1000)
    phases = run_all(handle, args.slots, limit, TokenBucket(10, 5), instant_handle)
    for p in phases:
        print(f"{'ok ' if p['pass'] else 'FAIL'} phase {p['phase']} callers {p['callers']:3} {p['counts']} "
              f"{ {k: v for k, v in p.items() if k.endswith('_ms')} }")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"load_{args.tag}.json"
    path.write_text(json.dumps({"model_delay_s": args.model_delay, "slots": args.slots, "p95_limit_ms": limit,
                                "phases": phases}, indent=2), encoding="utf-8")
    print(f"written: {path}")
    ok = all(p["pass"] for p in phases)
    print("LOAD TEST: PASS" if ok else "LOAD TEST: FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
