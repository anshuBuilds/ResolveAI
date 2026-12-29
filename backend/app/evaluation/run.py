import argparse
import csv
import json
import math
import time
import uuid
from pathlib import Path

from ..agent import investigate
from ..db import cfg, engine, one, query, rows
from ..knowledge import profile
from ..reports import PROMPT_VERSION, offline
from ..samples import DEMO_EMAIL, ROOT, books, cases, load_case, provision
from .metrics import aggregate, grade

STRATEGIES = ("baseline", "keyword", "vector", "hybrid", "agent")


def preflight(mode, count, cap):
    if mode == "demo":
        return
    prices = [cfg.input_price, cfg.output_price, cfg.embedding_price]
    # Upper bound all calls, including indexing, before the first provider request.
    estimate = (
        count * cfg.tokens * max(prices[:2])
        + (
            sum(len(b.encode()) for b in books.values()) * 4
            + count * cfg.max_tools * 2100
        )
        * prices[2]
    ) / 1e6
    if (
        not cfg.openai_api_key
        or any(not math.isfinite(n) or n <= 0 for n in prices)
        or not math.isfinite(cap)
        or estimate > cap
    ):
        raise ValueError(
            f"Set credentials, positive USD per million prices and cap covering at least {estimate:.4f} USD"
        )


def run_case(uid, case, pid, mode, strategy):
    i = load_case(uid, case, pid)
    with engine.connect() as c:
        log_ids = {
            f"L{n:02}": f"LOG-{row['id']}"
            for n, row in enumerate(
                rows(
                    c,
                    "SELECT id FROM log_entries WHERE incident_id=:i ORDER BY id",
                    i=i["id"],
                ),
                1,
            )
        }
    evidence = {}
    tools = []
    metrics = {"evaluation": True, "strategy": strategy}

    def record(kind, detail, sources=None, tool=None):
        evidence.update(sources or {})
        if tool:
            tools.append(tool)

    start = time.perf_counter()

    def check():
        remaining = cfg.deadline - time.perf_counter() + start
        if remaining <= 0:
            raise TimeoutError
        return remaining

    try:
        report = investigate(uid, i, mode, record, check, metrics, strategy)
    except Exception as error:
        metrics["error"] = type(error).__name__
        report = offline(i, {}, "Execution failed")
    metrics["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
    if (
        metrics.get("missing_usage")
        or metrics.get("fallback")
        or metrics.get("invalid_responses")
        or metrics.get("failed_tools")
    ):
        metrics.pop("input", None)
        metrics.pop("output", None)
    if metrics.get("input") is not None:
        metrics["cost"] = (
            metrics["input"] * cfg.input_price
            + metrics["output"] * cfg.output_price
            + metrics.get("embeddings", 0) * cfg.embedding_price
        ) / 1e6
    return report, evidence, tools, log_ids, metrics


def persist(owner, mode, strategy, config, results):
    summary = aggregate(results)
    with engine.begin() as c:
        id = one(
            c,
            "INSERT INTO evaluation_runs(user_id,mode,strategy,config,metrics) VALUES(:u,:m,:s,cast(:conf AS jsonb),cast(:scores AS jsonb)) RETURNING id",
            u=owner,
            m=mode,
            s=strategy,
            conf=json.dumps(config),
            scores=json.dumps(summary),
        )["id"]
        for r in results:
            query(
                c,
                "INSERT INTO evaluation_case_results VALUES(:id,:case,cast(:data AS jsonb))",
                id=id,
                case=r["id"],
                data=json.dumps(r),
            )
    dest = Path("evaluations/reports")
    dest.mkdir(parents=True, exist_ok=True)
    (dest / f"{id}.json").write_text(
        json.dumps(
            dict(
                strategy=strategy,
                mode=mode,
                config=config,
                summary=summary,
                results=results,
            ),
            indent=2,
        )
    )
    with (dest / f"{id}.csv").open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "expected",
                "diagnosis",
                *sorted(set().union(*(r["scores"] for r in results))),
            ],
        )
        writer.writeheader()
        for r in results:
            writer.writerow(
                dict(
                    id=r["id"],
                    expected=r["expected"],
                    diagnosis="'" + r["diagnosis"],
                    **r["scores"],
                )
            )
    print(id, strategy, summary)
    return id


def run(email, strategy, split="dev", limit=None, mode="demo", cap=0):
    labels = json.loads((ROOT / "labels.json").read_text())
    selected = [
        c for c in cases if split == "all" or labels[c["id"]]["split"] == split
    ][:limit]
    strategies = STRATEGIES if strategy == "all" else [strategy]
    preflight(mode, len(selected) * len(strategies), cap)
    with engine.begin() as c:
        owner = one(c, "SELECT id FROM users WHERE email=:e", e=email)["id"]
        sandbox = one(
            c,
            "INSERT INTO users(email,password_hash) VALUES(:e,'disabled') RETURNING id",
            e=f"{uuid.uuid4()}@evaluation.invalid",
        )["id"]
    try:
        setup = {}
        pids = {
            a: provision(sandbox, a, mode, setup, True)
            for a in {case["app"] for case in selected}
        }
        for method in strategies:
            results = []
            for case in selected:
                output = run_case(sandbox, case, pids[case["app"]], mode, method)
                score = grade(labels[case["id"]], *output, cfg.top_k)
                results.append(score | {"id": case["id"]})
            config = dict(
                dataset="v2",
                split=split,
                ids=[r["id"] for r in results],
                model=cfg.model if mode == "live" else "rules-v1",
                embedding=profile(mode)[0],
                prompt=PROMPT_VERSION,
                top_k=cfg.top_k,
                chunk_size=cfg.chunk_size,
                overlap=cfg.overlap,
                setup=setup,
                timestamp=time.time(),
                github="fixture",
            )
            persist(owner, mode, method, config, results)
    finally:
        with engine.begin() as c:
            query(c, "DELETE FROM users WHERE id=:id", id=sandbox)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", choices=(*STRATEGIES, "all"), required=True)
    parser.add_argument("--split", choices=("dev", "test", "all"), default="dev")
    parser.add_argument("--limit", type=int, choices=range(1, len(cases) + 1))
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--cap", type=float, default=0)
    parser.add_argument("--email", default=DEMO_EMAIL)
    args = parser.parse_args()
    if args.live and (not args.limit or args.limit > 2):
        parser.error("Live smoke runs require --limit 1 or 2")
    run(
        args.email,
        args.strategy,
        args.split,
        args.limit,
        "live" if args.live else "demo",
        args.cap,
    )
