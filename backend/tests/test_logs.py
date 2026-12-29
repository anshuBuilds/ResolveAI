from test_core import setup_project

from app.logs import parse, redact


def test_parse():
    item = parse(
        "2025-01-01 12:00:00,350 ERROR [web] org.DB : traceId=abc java.sql.SQLException\n  at x",
        "billing",
    )
    assert (
        item["exception"] == "SQLException"
        and item["thread"] == "web"
        and item["trace_id"] == "abc"
    )
    assert item["timestamp"].microsecond == 350000
    assert "hidden" not in redact(
        "Authorization: Bearer hidden password=hidden hidden@example.com"
    )


def test_log_upload():
    c, _, i = setup_project()
    path = f"incidents/{i}/logs"
    data = b"ERROR TimeoutError: password=abc\n  at foo\nERROR TimeoutError: password=def\n"
    assert c.post(path, files={"file": ("a.log", data)}).status_code == 201
    result = c.get(path).json()
    assert result["groups"][0]["count"] == 2 and "abc" not in str(result)
    assert (
        c.post(path, files={"file": ("a.jsonl", b'{"msg":"hi"}\ninvalid')}).status_code
        == 422
    )
    assert len(c.get(path).json()["entries"]) == 2


def test_formats_and_window():
    c, _, i = setup_project()
    path = f"incidents/{i}/logs"
    for filename, data in [
        (
            "events.json",
            b'[{"time":"2025-06-01T03:00:00Z","level":"WARN","msg":"test"}]',
        ),
        ("app.txt", b"arbitrary text"),
        ("app.jsonl", b'{"level":"INFO","message":"ok"}'),
    ]:
        assert c.post(path, files={"file": (filename, data)}).status_code == 201
    assert (
        len(
            c.get(
                path, params={"level": "WARN", "start": "2025-06-01T00:00:00Z"}
            ).json()["entries"]
        )
        == 1
    )
    assert not c.get(path, params={"start": "2026-01-01T00:00:00Z"}).json()["entries"]
