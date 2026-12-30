import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from openai import APIStatusError, APITimeoutError, LengthFinishReasonError
from pydantic import ValidationError

from .db import cfg
from .logs import redact
from .reports import SYSTEM, Report, offline, provider, synthesize, usage
from .tools import definitions, invoke, registry

pool = ThreadPoolExecutor(max_workers=cfg.concurrency * 2, thread_name_prefix="bounded")


def bounded(fn, timeout, *args):
    future = pool.submit(fn, *args)
    try:
        return future.result(timeout=timeout)
    finally:
        future.cancel()


def demo_select(context, evidence, attempts):
    desc = context["title"] + " " + context["description"]
    samples = [s["text"] for key, s in evidence.items() if key.startswith("LOG-")]
    query = (desc + " " + " ".join(samples))[:450]
    if "get_error_summary" not in attempts:
        return "get_error_summary", {}
    if (not samples or "trace" in desc.lower()) and "search_logs" not in attempts:
        return "search_logs", {}
    if re.search(r"release|deploy|regression|upgrade", desc, re.I):
        if "get_recent_commits" not in attempts:
            return "get_recent_commits", {}
        sha = next((s["sha"] for s in evidence.values() if s.get("sha")), None)
        if sha and "get_commit_diff" not in attempts:
            return "get_commit_diff", {"sha": sha}
    if samples and "search_runbooks" not in attempts:
        return "search_runbooks", {"query": query}
    if (
        not samples or re.search(r"again|recurr|similar", desc, re.I)
    ) and "search_similar_incidents" not in attempts:
        return "search_similar_incidents", {"query": query}
    return None


def live_select(context, evidence, attempts, metrics, timeout):
    available = [
        tool
        for tool in definitions
        if tool["function"]["name"] not in attempts
        or tool["function"]["parameters"]["properties"]
    ]
    hint = ""
    if not attempts:
        hint = " Prefer get_error_summary first."
    elif (
        any(k.startswith("LOG-") for k in evidence)
        and "search_runbooks" not in attempts
    ):
        hint = " Check search_runbooks for the observed error."
    messages = [
        {
            "role": "system",
            "content": SYSTEM
            + " Select one useful tool. Do not repeat calls. Return no calls when evidence suffices or leads are exhausted."
            + hint,
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "incident": context,
                    "previous_tool_results": attempts,
                    "evidence": {k: v["text"][:280] for k, v in evidence.items()},
                }
            ),
        },
    ]
    selection_cost = estimate(messages + [available], cfg.selection_tokens)
    if (
        evidence
        and metrics.get("reserved", 0)
        + selection_cost
        + report_cost(context, evidence, attempts)
        > cfg.tokens
    ):
        return None
    reserve(metrics, selection_cost)
    response = provider(timeout).chat.completions.create(
        model=cfg.model,
        messages=messages,
        tools=available,
        parallel_tool_calls=False,
        max_completion_tokens=cfg.selection_tokens,
    )
    usage(response, metrics)
    if response.choices[0].finish_reason == "length":
        raise LengthFinishReasonError(completion=response)
    calls = response.choices[0].message.tool_calls
    if calls:
        call = calls[0].function
        return call.name, json.loads(call.arguments)


def failure_reason(exc, metrics):
    # Never persist provider bodies, prompts or validation inputs.
    if metrics["budget"]:
        return "Investigation token budget reached."
    if isinstance(exc, LengthFinishReasonError):
        return "Model output token limit reached."
    if isinstance(exc, (TimeoutError, APITimeoutError)):
        return "Model request timed out."
    if isinstance(exc, APIStatusError):
        return f"Provider returned HTTP {exc.status_code}."
    if isinstance(exc, ValidationError):
        return "Model response failed schema validation."
    if isinstance(exc, ValueError) and str(exc) in (
        "Unknown citation",
        "Abstention requires low confidence",
    ):
        return str(exc) + "."
    return "Model request or response validation failed."


def estimate(data, output):
    # Charge an upper estimate for prompt bytes, protocol and completion before calling.
    return len(json.dumps(data, default=str).encode()) + output + 512


def report_cost(context, evidence, attempts):
    return estimate(
        [SYSTEM, Report.model_json_schema(), context, evidence, attempts],
        cfg.report_tokens,
    )


def reserve(metrics, size):
    if metrics.get("reserved", 0) + size > cfg.tokens:
        metrics["budget"] = True
        raise ValueError("Token limit")
    metrics["reserved"] = metrics.get("reserved", 0) + size


def investigate(uid, i, mode, record, check, metrics, strategy="agent"):
    context = {
        k: redact(i[k])
        for k in (
            "title",
            "description",
            "service",
            "environment",
            "severity",
            "occurred_at",
            "window_minutes",
        )
    }
    evidence = {}
    attempts = {}
    seen = set()
    selection_warning = None
    metrics.update(steps=0, repeats=0, failed_tools=0, budget=False)

    def partial(reason):
        metrics["fallback"] = True
        return offline(context, evidence, reason)

    for step in range(cfg.iterations):
        remaining = check()
        timeout = min(remaining, cfg.chat_timeout)
        try:
            if strategy != "agent":
                if step == 0:
                    selection = ("get_error_summary", {})
                elif step == 1 and strategy != "baseline":
                    selection = (
                        "search_runbooks",
                        {
                            "query": (
                                context["description"]
                                + " "
                                + " ".join(s["text"] for s in evidence.values())
                            )[:480]
                        },
                    )
                else:
                    break
            elif mode == "demo":
                selection = demo_select(context, evidence, attempts)
            else:
                selection = bounded(
                    live_select, timeout, context, evidence, attempts, metrics, timeout
                )
        except Exception as exc:
            reason = failure_reason(exc, metrics)
            record("Tool selection failed", reason)
            if evidence and isinstance(exc, LengthFinishReasonError):
                selection_warning = "Tool selection stopped early. " + reason
                break
            if metrics["budget"] or step >= cfg.retries:
                return partial("Tool selection failed. " + reason)
            continue
        if not selection:
            break
        name, raw = selection
        if metrics["steps"] >= cfg.max_tools:
            metrics["budget"] = True
            return partial("Tool budget reached.")
        started = time.monotonic()
        args_json = "{}"
        result = {}
        metrics["steps"] += 1
        ok = False
        try:
            model, purpose = registry[name]
            args = model.model_validate(raw)
            args_json = json.dumps(
                {
                    k: redact(v) if isinstance(v, str) else v
                    for k, v in args.model_dump(mode="json").items()
                },
                sort_keys=True,
            )
            signature = (name, args_json)
            if signature in seen:
                metrics["repeats"] += 1
                raise ValueError("Repeated tool")
            seen.add(signature)
            record("Tool selected", name + " · " + purpose)
            result = bounded(
                invoke,
                min(check(), cfg.tool_timeout),
                uid,
                i,
                mode,
                name,
                args,
                evidence.copy(),
                metrics,
                strategy if strategy in ("vector", "keyword") else "hybrid",
            ).model_dump(mode="json")
            new = result["evidence"]
            if name == "search_runbooks":
                record("Retrieval completed", result["summary"])
            record("Evidence collected", ", ".join(new) or "No matches", new)
            evidence.update(new)
            ok = True
        except Exception as exc:
            metrics["failed_tools"] += 1
            result = {"summary": type(exc).__name__}
        name = name if name in registry else "unknown"
        attempts[name] = result["summary"][:240]
        record(
            "Tool executed" if ok else "Tool failed",
            name + " · " + attempts[name],
            tool=dict(
                name=name,
                args=args_json,
                ok=ok,
                ms=round((time.monotonic() - started) * 1000),
                result=json.dumps(result),
            ),
        )
        if metrics["repeats"] > cfg.retries:
            return partial("Repeated tool calls stopped.")
    else:
        metrics["budget"] = True
        return partial("Iteration budget reached.")
    if not evidence:
        return partial("No usable evidence collected.")
    for _ in range(cfg.retries + 1):
        timeout = min(check(), cfg.chat_timeout)
        try:
            if mode == "live":
                reserve(metrics, report_cost(context, evidence, attempts))
            report = bounded(
                synthesize,
                timeout,
                context | {"tool_summaries": attempts},
                evidence,
                mode,
                metrics,
                timeout,
            )
            if selection_warning:
                report.limitations.append(selection_warning)
            if metrics["failed_tools"]:
                report.limitations.append(
                    "Some tool calls failed. Review the timeline."
                )
            return report
        except Exception as exc:
            reason = failure_reason(exc, metrics)
            record("Report generation failed", reason)
            if metrics["budget"]:
                break
            metrics["invalid_responses"] = metrics.get("invalid_responses", 0) + 1
    return partial("Report generation failed. " + reason)
