import math
import statistics


def ranking(actual, relevant, k):
    if not relevant:
        return {}
    ranked = list(dict.fromkeys(actual))[:k]
    hits = [idx + 1 for idx, value in enumerate(ranked) if value in relevant]
    return dict(
        recall=len(hits) / len(relevant),
        precision=len(hits) / k,
        mrr=1 / hits[0] if hits else 0,
        hit=int(bool(hits)),
    )


def grade(label, report, evidence, tools, log_ids, metrics, k):
    cause = report.probable_root_cause
    diagnosis = cause.description if cause else "none"
    claims = (
        report.observations + report.alternative_hypotheses + ([cause] if cause else [])
    )
    cited = [id for claim in claims for id in claim.evidence_ids]
    required = {log_ids[r] for r in label["required"]}
    retrieved = [
        s["name"].split(".")[0] for id, s in evidence.items() if id.startswith("DOC-")
    ]
    tool_names = [t["name"] for t in tools]
    useful = set(label["useful"])
    failed = any(not t["ok"] for t in tools)
    valid = (
        not metrics.get("invalid_responses")
        and not metrics["budget"]
        and not metrics.get("error")
        and bool(evidence)
    )
    success = valid and (bool(cause) or label["abstain"])
    scores = dict(
        accuracy=int(diagnosis.casefold() == label["category"].casefold() and valid),
        citation_validity=sum(id in evidence for id in cited) / len(cited)
        if cited
        else None,
        evidence_coverage=len(required.intersection(cited)) / len(required),
        structured_validity=int(valid),
        abstention=int((not cause) == label["abstain"] and valid),
        completion=int(success),
        useful_selection=len(useful.intersection(tool_names)) / len(useful),
        unnecessary_calls=sum(t not in useful for t in tool_names),
        failure_recovery=int(success) if failed else None,
        repeats=metrics["repeats"],
        steps=metrics["steps"],
        budget_exhaustion=int(metrics["budget"]),
        input_tokens=metrics.get("input"),
        output_tokens=metrics.get("output"),
        embeddings=metrics.get("embeddings"),
        latency_ms=metrics["latency_ms"],
        tool_ms=sum(t["ms"] for t in tools),
        cost=metrics.get("cost"),
    )
    if metrics["strategy"] != "baseline":
        scores.update(ranking(retrieved, label["relevant"], k))
    return dict(
        expected=label["category"],
        diagnosis=diagnosis,
        expected_documents=label["relevant"],
        retrieved=retrieved,
        tools=[{k: t[k] for k in ("name", "ms", "ok")} for t in tools],
        scores=scores,
        report=report.model_dump(),
        error=metrics.get("error"),
    )


def aggregate(cases):
    metrics = {}
    for key in sorted(set().union(*(r["scores"] for r in cases))):
        values = [r["scores"][key] for r in cases if r["scores"].get(key) is not None]
        metrics[key] = statistics.mean(values) if values else None
    latency = sorted(r["scores"]["latency_ms"] for r in cases)
    metrics.update(
        p50_ms=statistics.median(latency),
        p95_ms=latency[math.ceil(0.95 * len(latency)) - 1],
        cases=len(cases),
    )
    return metrics
