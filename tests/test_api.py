from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_non_pdf_extension_rejected():
    response = client.post("/upload", data={"doc_type": "policy"},
                           files={"file": ("policy.txt", b"%PDF-1.4", "application/pdf")})
    assert response.status_code == 400


def test_fake_pdf_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.api.DOC_DIR", tmp_path)
    response = client.post("/upload", data={"doc_type": "policy"},
                           files={"file": ("fake.pdf", b"not pdf", "application/pdf")})
    assert response.status_code == 400


def test_oversized_pdf_rejected(monkeypatch):
    monkeypatch.setattr("backend.api.MAX_UPLOAD", 10)
    response = client.post("/upload", data={"doc_type": "policy"},
                           files={"file": ("large.pdf", b"%PDF-" + b"a" * 20, "application/pdf")})
    assert response.status_code == 413


def test_path_traversal_source_rejected():
    response = client.delete("/documents/..%2F..%2Fx")
    assert response.status_code == 400


def test_vercel_api_prefix_health_route():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_documents_list_is_available_without_embeddings():
    from backend import api
    from backend import store
    original = store._client
    store._client = None
    try:
        response = client.get("/documents")
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    finally:
        store._client = original


def test_frontend_is_served_by_fastapi():
    response = client.get("/")
    assert response.status_code == 200
    assert '<div id="root">' in response.text
    asset = response.text.split('src="', 1)[1].split('"', 1)[0]
    asset_response = client.get(asset)
    assert asset_response.status_code == 200
    assert "javascript" in asset_response.headers["content-type"]
