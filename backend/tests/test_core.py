from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def account():
    c = TestClient(app, base_url="http://testserver/api/v1/")
    data = dict(email=f"{uuid4()}@example.org", password=uuid4().hex)
    assert c.post("auth/register", json=data).status_code == 201
    c.headers["x-csrf-token"] = c.cookies["csrf"]
    return c, data


def setup_project():
    c, _ = account()
    p = c.post(
        "projects", json=dict(name="orders", language="Java", environment="test")
    ).json()
    i = c.post(
        "incidents",
        json=dict(
            project_id=p["id"],
            title="Slow orders",
            description="Latency rising",
            environment="test",
            severity="High",
            service="orders",
        ),
    ).json()
    return c, p["id"], i["id"]


def test_isolation():
    c, p, i = setup_project()
    other, data = account()
    assert c.get("incidents").json()[0]["id"] == i
    for path in (f"projects/{p}", f"incidents/{i}"):
        assert other.get(path).status_code == 404
    assert other.patch(f"projects/{p}", json={"name": "x"}).status_code == 404
    assert other.post("auth/logout", json={}).status_code == 204
    assert other.get("auth/me").status_code == 401
    assert other.post("auth/login", json=data).status_code == 200
    assert other.post("auth/logout", json={}).status_code == 403
