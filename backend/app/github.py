import re
import time
from datetime import timedelta

import httpx

from .db import cfg
from .logs import redact


def fixture(incident):
    recent = incident["occurred_at"] - timedelta(minutes=25)
    return [
        {
            "sha": "a1" * 20,
            "message": "Update request mapping in service adapter",
            "date": recent.isoformat(),
            "patch": "adapter.py\n- payload = response['data']\n+ payload = response['result']",
        },
        {
            "sha": "b2" * 20,
            "message": "Refresh contributor setup notes",
            "date": (recent - timedelta(hours=2)).isoformat(),
            "patch": "README.md\n+ Run the tests before merging.",
        },
    ]


def github(incident, repo, mode, sha=None, private=False):
    if mode == "demo":
        items = fixture(incident)
        return [
            i if sha else {k: v for k, v in i.items() if k != "patch"}
            for i in items
            if not sha or i["sha"] == sha
        ]
    if not repo:
        return []
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*", repo) or (
        sha and not re.fullmatch("[a-f0-9]{40}", sha)
    ):
        raise ValueError
    headers = {"Accept": "application/vnd.github+json"}
    if private and repo == cfg.github_repository and cfg.github_token:
        headers["Authorization"] = "Bearer " + cfg.github_token
    url = f"https://api.github.com/repos/{repo}/commits"
    params = {
        "per_page": 6,
        "until": incident["occurred_at"].isoformat(),
        "since": (incident["occurred_at"] - timedelta(days=7)).isoformat(),
    }
    if sha:
        url += "/" + sha
        params = {"per_page": 10}
    for attempt in range(cfg.retries + 1):
        try:
            with httpx.stream(
                "GET",
                url,
                params=params,
                headers=headers,
                timeout=cfg.tool_timeout,
                follow_redirects=False,
            ) as response:
                if response.status_code in (403, 429):
                    raise RuntimeError("GitHub rate limit or access denied")
                if response.status_code >= 500 and attempt < cfg.retries:
                    time.sleep(0.25)
                    continue
                response.raise_for_status()
                import json

                data = bytearray()
                for part in response.iter_bytes(65536):
                    data.extend(part)
                    if len(data) > 2_000_000:
                        raise ValueError("Response too large")
                content = json.loads(data)
                break
        except httpx.TransportError:
            if attempt >= cfg.retries:
                raise
    items = []
    for row in [content] if sha else content:
        commit = row["commit"]
        item = {
            "sha": row["sha"],
            "date": commit["committer"]["date"],
            "message": redact(commit["message"])[:400],
            "link": f"https://github.com/{repo}/commit/{row['sha']}",
        }
        if sha:
            item["patch"] = redact(
                "\n".join(
                    f["filename"] + "\n" + f.get("patch", "")[:1000]
                    for f in row.get("files", [])[:10]
                )
            )[:3500]
        items.append(item)
    return items
