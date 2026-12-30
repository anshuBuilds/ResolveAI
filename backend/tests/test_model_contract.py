"""Exercise the real SDK and the live application path against a local HTTP stub."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from test_core import setup_project

from app.check_models import check
from app.db import cfg
from app.jobs import process


@pytest.fixture
def endpoint(monkeypatch):
    calls = []
    settings = {"dimensions": 3, "refuse": False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if settings["refuse"]:
                status = 401
                response = {"error": {"message": "sensitive-provider-response"}}
            else:
                status = 200
                if self.path == "/v1/embeddings":
                    calls.append(("embedding", body["model"], body["dimensions"]))
                    vector = [1.0] + [0.0] * (settings["dimensions"] - 1)
                    response = {
                        "object": "list",
                        "model": body["model"],
                        "data": [
                            {"object": "embedding", "embedding": vector, "index": 0}
                        ],
                        "usage": {"prompt_tokens": 9, "total_tokens": 9},
                    }
                elif self.path == "/v1/chat/completions":
                    message = {"role": "assistant", "content": "Done"}
                    user = body["messages"][-1]["content"]
                    if "tools" in body:
                        calls.append(("tools", body["model"]))
                        if "LOG-" not in user:
                            name, args = "get_error_summary", {}
                        elif "DOC-" not in user:
                            name, args = "search_runbooks", {"query": "HikariPool"}
                        else:
                            name = None
                        if name:
                            message.update(
                                content=None,
                                tool_calls=[
                                    {
                                        "id": "first",
                                        "type": "function",
                                        "function": {
                                            "name": name,
                                            "arguments": json.dumps(args),
                                        },
                                    }
                                ],
                            )
                    else:
                        calls.append(
                            ("report", body["model"], body["response_format"]["type"])
                        )
                        ids = re.findall(r"(?:LOG|DOC)-\d+", user)
                        report = dict(
                            summary="Timeout",
                            affected_services=["checkout"],
                            observations=[
                                dict(
                                    description="Acquisition timeout",
                                    evidence_ids=ids[:1],
                                )
                            ],
                            probable_root_cause=dict(
                                category="pool exhaustion",
                                description="Pool exhausted",
                                evidence_ids=ids,
                            ),
                            alternative_hypotheses=[],
                            confidence="medium",
                            recommendations=["Check idle connections"],
                            verification_steps=["Record wait times"],
                            missing_information=[],
                            limitations=[],
                        )
                        message["content"] = json.dumps(report)
                    response = {
                        "id": "completion",
                        "model": body["model"],
                        "object": "chat.completion",
                        "created": 1,
                        "choices": [
                            {
                                "index": 0,
                                "message": message,
                                "finish_reason": "tool_calls"
                                if message.get("tool_calls")
                                else "stop",
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 10,
                            "completion_tokens": 5,
                            "total_tokens": 15,
                        },
                    }
                else:
                    self.send_error(404)
                    return
            raw = json.dumps(response).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        for field, value in dict(
            mode="live",
            model="mock-meta",
            embedding_model="mock-embedding",
            dimensions=3,
            openai_base_url=f"http://127.0.0.1:{server.server_port}/v1",
            openai_api_key="only-for-local-tests",
        ).items():
            monkeypatch.setattr(cfg, field, value)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield calls, settings
        finally:
            server.shutdown()
            worker.join()


def test_opt_in_and_provider_errors(endpoint, capsys, monkeypatch):
    calls, settings = endpoint
    assert check() == 0
    assert not calls
    assert check(True) == 0
    assert calls == [
        ("embedding", "mock-embedding", 3),
        ("tools", "mock-meta"),
        ("report", "mock-meta", "json_schema"),
    ]
    settings["dimensions"] = 2
    assert check(True) == 1
    settings["refuse"] = True
    assert check(True) == 1
    monkeypatch.setattr(cfg, "openai_api_key", "")
    assert check(True) == 2
    output = capsys.readouterr().out
    assert "HTTP 401" in output and "FAIL Embeddings: ValueError" in output
    assert (
        "sensitive-provider-response" not in output
        and "only-for-local-tests" not in output
    )


def test_live_pipeline_against_local_endpoint(endpoint):
    calls, _ = endpoint
    client, project, incident = setup_project()
    doc = client.post(
        f"projects/{project}/documents",
        files={"file": ("guide.md", b"# HikariPool\nCheck idle connections")},
    )
    assert doc.status_code == 201, doc.text
    path = f"incidents/{incident}"
    assert (
        client.post(
            path + "/logs",
            files={"file": ("a.log", b"ERROR HikariPool-1 Connection not available")},
        ).status_code
        == 201
    )
    run = client.post(path + "/investigations", json={}).json()
    assert process()
    result = client.get("investigations/" + str(run["id"])).json()
    assert result["status"] == "completed", (
        result.get("report"),
        result.get("metrics"),
        calls,
    )
    assert result["mode"] == "live"
    assert [t["name"] for t in result["tools"]] == [
        "get_error_summary",
        "search_runbooks",
    ]
    actual = result["report"]["probable_root_cause"]["evidence_ids"]
    assert {code.split("-")[0] for code in actual} == {"LOG", "DOC"}
    assert {e["code"] for e in result["evidence"]} == set(actual)
    assert result["metrics"]["input"] == 40
    assert result["metrics"]["embeddings"] == 9
    assert [row[0] for row in calls] == [
        "embedding",
        "tools",
        "tools",
        "embedding",
        "tools",
        "report",
    ]
