from test_core import account, setup_project

from app.jobs import process


def test_job():
    c, _, i = setup_project()
    path = f"incidents/{i}/investigations"
    c.post(
        f"incidents/{i}/logs",
        files={"file": ("a.log", b"ERROR HikariPool-1 Connection not available")},
    )
    start = c.post(path, json={}).json()
    assert start == c.post(path, json={}).json()
    assert process()
    url = f"investigations/{start['id']}"
    r = c.get(url).json()
    assert (
        r["status"] == "completed"
        and r["report"]["probable_root_cause"]["evidence_ids"]
    )
    assert account()[0].get(url).status_code == 404
    another = c.post(path, json={}).json()
    assert c.post(f"investigations/{another['id']}/cancel", json={}).status_code == 200
