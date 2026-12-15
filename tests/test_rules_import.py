import pytest

from backend.rules import import_rule_from_url


class FakeResponse:
    headers = {"Content-Length": "0"}
    encoding = "utf-8"

    def __init__(self, chunks):
        self.chunks = chunks

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        return iter(self.chunks)


def test_domain_allowlist(monkeypatch):
    monkeypatch.setenv("ALLOWED_RULE_DOMAINS", "rules.example")
    with pytest.raises(ValueError, match="ALLOWED_RULE_DOMAINS"):
        import_rule_from_url("https://elsewhere.example/page", "regulation", http_get=lambda *a, **k: None)


def test_private_ip_block(monkeypatch):
    monkeypatch.setenv("ALLOWED_RULE_DOMAINS", "127.0.0.1")
    with pytest.raises(ValueError, match="Private"):
        import_rule_from_url("https://127.0.0.1/rules", "regulation", http_get=lambda *a, **k: None)


def test_download_size_cap(monkeypatch):
    monkeypatch.setenv("ALLOWED_RULE_DOMAINS", "example.com")
    monkeypatch.setattr("backend.rules.socket.getaddrinfo", lambda *a, **k: [(None, None, None, None, ("93.184.216.34", 0))])
    response = FakeResponse([b"x" * (20 * 1024 * 1024 + 1)])
    with pytest.raises(ValueError, match="20 MB"):
        import_rule_from_url("https://example.com/rules", "regulation", http_get=lambda *a, **k: response)
