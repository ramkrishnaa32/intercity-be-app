def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "app" in body and "env" in body


def test_openapi_includes_routers(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    # Routers are mounted even though their endpoints are not implemented yet.
    assert "/" in paths
    assert "/health" in paths
