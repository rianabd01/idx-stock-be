from datetime import datetime, timezone

from fastapi import Request, Response
from fastapi.testclient import TestClient

from app.core.security import require_authenticated_user
from app.main import app
from app.repositories.news_repository import get_news_articles
from app.routers import analytics, auth, network, news
from app.routers.analytics import normalize_source
from app.routers.auth import (
    clear_auth_cookies,
    cookie_security_params,
    extract_session_token,
    set_auth_cookies,
)
from app.routers.network import graph_response, to_edge, to_node

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_analytics_payload_validation_avoids_database():
    response = client.post(
        "/analytics/source", json={"source": "ref", "visitor_id": "short"}
    )
    assert response.status_code == 422


def test_helpers_and_routes_are_registered():
    assert normalize_source("  IDX Campaign! ") == "idxcampaign"
    node = to_node(
        {
            "id": "a",
            "type": "company",
            "label": "A",
            "data": {},
            "degree": 1,
            "in_degree": 1,
            "out_degree": 0,
            "pagerank": 0.5,
            "x": 1,
            "y": 2,
        }
    )
    edge = to_edge(
        {
            "id": "e",
            "source": "a",
            "target": "b",
            "type": "owns",
            "data": {},
            "percentage": 2.5,
            "total_shares": 10,
        }
    )
    assert graph_response({}, [node], [edge], {})["versions"] == []
    paths = set(app.openapi()["paths"])
    router_paths = {
        route.path
        for router in (analytics.router, news.router, network.router)
        for route in router.routes
    }
    assert {"/health"} <= paths
    assert {
        "/analytics/source",
        "/news/latest",
        "/network-analysis",
        "/network-analysis/search",
        "/network-analysis/nodes/{node_id:path}",
    } <= router_paths


def test_get_news_articles_distinguishes_pending_and_not_relevant():
    now = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)

    class FakeCursor:
        def __init__(self):
            self.step = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            self.step += 1

        def fetchone(self):
            return {"total_count": 2}

        def fetchall(self):
            return [
                {
                    "id": 1,
                    "source_name": "Bisnis",
                    "url": "https://example.com/1",
                    "title": "Berita Umum",
                    "summary": "Ringkasan",
                    "content": "Isi",
                    "published_at": now,
                    "scraped_at": now,
                    "sort_dt": now,
                    "analysis_id": 10,
                    "relevance": "not_relevant",
                    "analysis_confidence": 0,
                    "analysis_reasoning": "AI menyatakan tidak relevan.",
                    "impacted_tickers": [],
                },
                {
                    "id": 2,
                    "source_name": "CNBC",
                    "url": "https://example.com/2",
                    "title": "Berita Belum Dianalisis",
                    "summary": "Ringkasan 2",
                    "content": "Isi 2",
                    "published_at": now,
                    "scraped_at": now,
                    "sort_dt": now,
                    "analysis_id": None,
                    "relevance": None,
                    "analysis_confidence": None,
                    "analysis_reasoning": None,
                    "impacted_tickers": [],
                },
            ]

    class FakeConn:
        def cursor(self):
            return FakeCursor()

    articles, total, _ = get_news_articles(FakeConn(), limit=15)
    assert total == 2
    assert articles[0]["relevance"] == "not_relevant"
    assert articles[0]["analysisReasoning"] == "AI menyatakan tidak relevan."
    assert articles[1]["relevance"] == "pending"
    assert articles[1]["analysisReasoning"] == ""


def test_get_news_articles_relevance_filter_and_route(monkeypatch):
    executed_sqls = []

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            executed_sqls.append(sql)

        def fetchone(self):
            return {"total_count": 0}

        def fetchall(self):
            return []

    class FakeConn:
        def cursor(self):
            return FakeCursor()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    get_news_articles(FakeConn(), limit=10, relevance="relevant")
    assert len(executed_sqls) == 2
    for sql in executed_sqls:
        assert "aia_f.relevance = 'relevant'" in sql
        assert "article_impact_tickers ait_f" in sql

    captured = {}

    def fake_get_news_articles(conn, **kwargs):
        captured.update(kwargs)
        return [], 0, None

    monkeypatch.setattr(news, "get_connection", lambda: FakeConn())
    monkeypatch.setattr(news, "get_news_articles", fake_get_news_articles)
    monkeypatch.setattr(news, "get_available_sectors", lambda conn: [])

    resp = client.get("/news/articles?relevance=relevant")
    assert resp.status_code == 200
    assert captured["relevance"] == "relevant"


def _make_request(
    scheme: str = "http", headers: list[tuple[bytes, bytes]] | None = None
) -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "scheme": scheme,
        "path": "/auth/login",
        "headers": headers or [],
    }
    return Request(scope)


def test_auth_cookie_flags_for_https_cross_site_and_local_http():
    https_forwarded = _make_request(
        scheme="http",
        headers=[(b"x-forwarded-proto", b"https")],
    )
    assert cookie_security_params(https_forwarded) == {
        "samesite": "none",
        "secure": True,
    }

    https_direct = _make_request(scheme="https")
    assert cookie_security_params(https_direct) == {"samesite": "none", "secure": True}

    local_http = _make_request(scheme="http")
    assert cookie_security_params(local_http) == {"samesite": "lax", "secure": False}

    resp = Response()
    set_auth_cookies(resp, "tok-123", https_forwarded)
    set_cookies = resp.headers.getlist("set-cookie")
    assert len(set_cookies) == 2
    assert all(
        "SameSite=none" in c and "Secure" in c and "HttpOnly" in c for c in set_cookies
    )

    clear_resp = Response()
    clear_auth_cookies(clear_resp, https_forwarded)
    clear_cookies = clear_resp.headers.getlist("set-cookie")
    assert len(clear_cookies) == 2
    assert all("SameSite=none" in c and "Secure" in c for c in clear_cookies)


def test_extract_session_token_from_cookie_and_bearer():
    req_bearer = _make_request(headers=[(b"authorization", b"Bearer abc-token")])
    assert extract_session_token(req_bearer) == "abc-token"

    req_cookie = _make_request(headers=[(b"cookie", b"session_id=cookie-token")])
    assert extract_session_token(req_cookie) == "cookie-token"


def test_auth_me_returns_session_token():
    app.dependency_overrides[require_authenticated_user] = lambda: {
        "sub": "42",
        "email": "user@example.com",
        "name": "Tester",
        "avatar_url": None,
        "auth_provider": "email",
        "has_password": True,
        "session_token": "sess-xyz",
    }
    try:
        response = client.get("/auth/me")
        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is True
        assert body["token"] == "sess-xyz"
        assert body["user"]["email"] == "user@example.com"
    finally:
        app.dependency_overrides.clear()
