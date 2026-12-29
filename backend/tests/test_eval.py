import pytest
from test_core import account

from app.evaluation.metrics import ranking
from app.evaluation.run import preflight, run


def test_metrics():
    assert ranking(["a", "b", "b"], ["b", "c"], 5) == {
        "recall": 0.5,
        "precision": 0.2,
        "mrr": 0.5,
        "hit": 1,
    }
    with pytest.raises(ValueError):
        preflight("live", 1, 0)


def test_eval(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c, data = account()
    run(data["email"], "agent", limit=1)
    result = c.get("evaluations").json()[0]
    assert result["metrics"]["cases"] == 1
    assert result["metrics"]["cost"] is None
    path = f"evaluations/{result['id']}/cases"
    assert c.get(path).json()[0]["tools"]
    assert account()[0].get(path).status_code == 404
    assert c.get("projects").json() == []
