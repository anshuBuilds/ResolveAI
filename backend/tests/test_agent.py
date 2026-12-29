import pytest
from test_core import setup_project

from app import agent
from app.db import cfg
from app.github import github
from app.jobs import process
from app.reports import Claim, offline, validate
from app.tools import Change, LogQuery


def test_citations_and_args():
    r = offline({"title": "x", "service": "y"}, {})
    assert r.probable_root_cause is None
    r.observations = [Claim(description="x", evidence_ids=["LOG-900"])]
    with pytest.raises(ValueError):
        validate(r, {})
    with pytest.raises(ValueError):
        LogQuery.model_validate({"user_id": 42})
    with pytest.raises(ValueError):
        Change(sha="../etc")
    with pytest.raises(ValueError):
        github({}, "http://example.com", "live")


def test_loop(monkeypatch):
    c, _, i = setup_project()
    monkeypatch.setattr(
        agent, "demo_select", lambda *args: ("get_incident_context", {})
    )
    run = c.post(f"incidents/{i}/investigations", json={}).json()
    process()
    result = c.get("investigations/" + str(run["id"])).json()
    assert result["metrics"]["repeats"] == 2 and result["status"] == "partial"
    monkeypatch.setattr(cfg, "iterations", 1)
    run = c.post(f"incidents/{i}/investigations", json={}).json()
    process()
    assert c.get("investigations/" + str(run["id"])).json()["metrics"]["budget"]
