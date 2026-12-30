"""Check the active model configuration. Network requests require --live."""

import argparse
import logging
import math
from urllib.parse import urlsplit

from .agent import live_select
from .db import cfg
from .knowledge import embed
from .reports import synthesize
from .tools import registry

INCIDENT = {
    "title": "Synthetic checkout timeout",
    "service": "checkout",
    "description": "Start by calling get_error_summary to inspect the incident logs.",
}
SOURCES = {
    "LOG-1": {
        "level": "ERROR",
        "text": "HikariPool-1 Connection not available, request timed out after 30000ms",
    }
}


def check_embeddings():
    vectors = embed([SOURCES["LOG-1"]["text"]], "live")
    if not all(math.isfinite(v) for v in vectors[0]) or not any(vectors[0]):
        raise ValueError("Expected a finite, nonzero vector")
    return f"{len(vectors[0])} dimensions"


def check_tools():
    call = live_select(INCIDENT, {}, {}, {}, cfg.chat_timeout)
    if not call:
        raise ValueError("No tool selected")
    name, args = call
    registry[name][0].model_validate(args)
    return name


def check_report():
    report = synthesize(INCIDENT, SOURCES, "live", {}, cfg.chat_timeout)
    if not any("LOG-1" in claim.evidence_ids for claim in report.observations):
        raise ValueError("Expected an observation citing the supplied log")
    return "validated report with LOG-1 citation"


def check(live=False):
    """Report only safe configuration details and outcome codes."""
    print(
        f"Mode: {cfg.mode} | API key: {'present' if cfg.openai_api_key.strip() else 'missing'}"
    )
    print(
        f"Chat: {cfg.model} | Embeddings: {cfg.embedding_model} | Dimensions: {cfg.dimensions}"
    )
    parsed = urlsplit(cfg.openai_base_url)
    separate = bool(cfg.embedding_api_key or cfg.embedding_base_url)
    embedding_url = urlsplit(cfg.embedding_base_url)
    if separate and not (
        cfg.embedding_api_key.strip()
        and embedding_url.hostname
        and embedding_url.scheme in ("http", "https")
    ):
        print("No calls made. Check EMBEDDING_API_KEY and EMBEDDING_BASE_URL.")
        return 2
    valid = bool(
        cfg.mode == "live"
        and cfg.openai_api_key.strip()
        and cfg.model.strip()
        and cfg.embedding_model.strip()
        and parsed.hostname
        and parsed.scheme in ("http", "https")
    )
    if not valid:
        print(
            "No calls made. Check MODE=live, OPENAI_API_KEY, OPENAI_BASE_URL, MODEL and EMBEDDING_MODEL."
        )
        return 2
    if not live:
        print("Configuration only. No requests sent.")
        print("Separate embedding provider." if separate else "Shared provider.")
        return 0

    failed = False
    for stage, probe in (
        ("Embeddings", check_embeddings),
        ("Tool calling", check_tools),
        ("Structured report", check_report),
    ):
        try:
            print(f"PASS {stage}: {probe()}")
        except Exception as exc:
            # Provider exception bodies may include credentials or request content.
            status = getattr(exc, "status_code", None)
            code = f" HTTP {status}" if isinstance(status, int) else ""
            print(f"FAIL {stage}: {type(exc).__name__}{code}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send three synthetic requests. Provider charges may apply.",
    )
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    raise SystemExit(check(args.live))
