from test_core import account, setup_project

from app.knowledge import chunks, rrf


def test_ranking():
    a, b, c = [{"id": i} for i in range(3)]
    assert rrf([a, b], [c, b])[0] == b
    parts = list(chunks([(3, "# Timeouts\n\n" + "long " * 800)]))
    assert len(parts) > 1 and parts[-1][:2] == (3, "Timeouts")


def test_documents():
    client, p, _ = setup_project()
    path = f"projects/{p}/documents"
    data = {
        "file": (
            "config.md",
            b"# Redis\n\nCheck redis.host when RedisConnectionException occurs.",
        )
    }
    doc = client.post(path, files=data).json()
    assert client.post(path, files=data).status_code == 409
    url = f"documents/{doc['id']}"
    assert account()[0].get(url).status_code == 404

    def search(strategy):
        return client.post(
            f"projects/{p}/knowledge/search",
            json={"query": "RedisConnectionException", "strategy": strategy},
        ).json()

    for s in ("hybrid", "vector", "keyword"):
        assert search(s)[0]["heading"] == "Redis"
    assert (
        client.put(url, files={"file": ("new.txt", b"Unrelated text")}).json()[
            "version"
        ]
        == 2
    )
    assert not search("keyword")
    assert client.delete(url).status_code == 204
    assert not search("vector")
