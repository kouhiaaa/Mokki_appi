def test_manifest_is_served_and_valid_json(client):
    resp = client.get("/static/manifest.json")
    assert resp.status_code == 200
    data = resp.json()
    assert data["display"] == "standalone"
    assert "icons" in data and len(data["icons"]) > 0


def test_service_worker_is_served(client):
    resp = client.get("/static/sw.js")
    assert resp.status_code == 200
    assert "text/javascript" in resp.headers["content-type"]


def test_login_page_links_manifest(client):
    resp = client.get("/login")
    assert 'rel="manifest"' in resp.text


def test_favicon_is_served(client):
    resp = client.get("/static/favicon.ico")
    assert resp.status_code == 200
