from types import SimpleNamespace

import psutil
import pytest
from fastapi.testclient import TestClient

from fantasy_football.app import private_access as access
from fantasy_football.app.contracts import BaselineAnalysisRequest
from fantasy_football.app.http import create_app
from tests.test_app_service import (
    FixtureStore,
    _model,
    _precision,
    _scenario_snapshot,
    _selector,
    _simulation,
)

HOST = "server.example.ts.net"
ENV = {
    "WAR_ROOM_SERVE_HOST": HOST,
    "WAR_ROOM_SERVE_USERS": "one@example.com,two@example.com",
}
SITE = access.PrivateSite.configured(ENV, 8000)
HEADERS = {
    "host": HOST,
    "x-forwarded-proto": "https",
    "x-forwarded-host": HOST,
    "tailscale-user-login": "one@example.com",
}
ORIGIN = "https://" + HOST
BASE = "http://127.0.0.1:18080"


def test_config():
    assert access.PrivateSite.configured({}, 8000) is None
    for host in [
        "localhost",
        "*.example.ts.net",
        "server.example.ts.net:443",
        "https://" + HOST,
        "",
        HOST + ".evil",
    ]:
        with pytest.raises(ValueError, match="HOST"):
            access.PrivateSite.configured(dict(ENV, WAR_ROOM_SERVE_HOST=host), 8000)
    for users in [
        "",
        "*",
        "one@example.com,one@example.com",
        "@example.com",
        "a@example.com,",
    ]:
        with pytest.raises(ValueError, match="USERS"):
            access.PrivateSite.configured(dict(ENV, WAR_ROOM_SERVE_USERS=users), 8000)
    with pytest.raises(ValueError, match="port"):
        access.PrivateSite.configured(ENV, 18080)


def test_socket_ownership(monkeypatch):
    src, dst = ("127.0.0.1", 32123), ("127.0.0.1", 18080)
    row = SimpleNamespace(laddr=src, raddr=dst, status="ESTABLISHED", pid=20)
    monkeypatch.setattr(access, "service_pid", lambda: 20)
    monkeypatch.setattr(psutil, "net_connections", lambda kind: [row])
    assert access.from_service(src, dst)
    assert not access.from_service(dst, src)
    row.pid = 19
    assert not access.from_service(src, dst)
    row.pid = 20
    ids = iter([20, 21])
    monkeypatch.setattr(access, "service_pid", lambda: next(ids))
    assert not access.from_service(src, dst)

    def unavailable():
        raise psutil.AccessDenied()

    monkeypatch.setattr(access, "service_pid", unavailable)
    assert not access.from_service(src, dst)


def test_windows_supervised_daemon_ownership(monkeypatch):
    src, dst = ("127.0.0.1", 32123), ("127.0.0.1", 18080)
    path = r"C:\Program Files\Tailscale\tailscaled.exe"
    parent = SimpleNamespace(
        pid=20,
        exe=lambda: path,
        create_time=lambda: 100,
        username=lambda: "NT AUTHORITY\\SYSTEM",
        is_running=lambda: True,
    )
    child = SimpleNamespace(
        pid=21,
        exe=lambda: path.lower(),
        ppid=lambda: 20,
        create_time=lambda: 101,
        username=parent.username,
        is_running=lambda: True,
    )
    row = SimpleNamespace(laddr=src, raddr=dst, status="ESTABLISHED", pid=21)
    monkeypatch.setattr(access, "service_pid", lambda: 20)
    monkeypatch.setattr(psutil, "net_connections", lambda kind: [row])
    monkeypatch.setattr(psutil, "Process", lambda pid: {20: parent, 21: child}[pid])
    assert access.from_service(src, dst)

    for key, value in [
        ("exe", lambda: r"C:\Temp\tailscaled.exe"),
        ("ppid", lambda: 99),
        ("create_time", lambda: 99),
        ("username", lambda: "other"),
        ("is_running", lambda: False),
    ]:
        original = getattr(child, key)
        setattr(child, key, value)
        assert not access.from_service(src, dst)
        setattr(child, key, original)

    parent.is_running = lambda: False
    assert not access.from_service(src, dst)
    parent.is_running = lambda: True

    def unavailable():
        raise psutil.AccessDenied()

    original = child.exe
    child.exe = unavailable
    assert not access.from_service(src, dst)
    child.exe = original
    monkeypatch.setattr(psutil, "net_connections", lambda kind: [row, row])
    assert not access.from_service(src, dst)
    monkeypatch.setattr(psutil, "net_connections", lambda kind: [row])
    ids = iter([20, 22])
    monkeypatch.setattr(access, "service_pid", lambda: next(ids))
    assert not access.from_service(src, dst)


@pytest.fixture
def snapshot():
    return _scenario_snapshot()


@pytest.fixture
def private(snapshot, tmp_path, monkeypatch):
    from fantasy_football.app.service import ApplicationDependencies, ApplicationService

    service = ApplicationService(ApplicationDependencies(FixtureStore(snapshot)))
    (tmp_path / "index.html").write_text("private site")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("ok")
    monkeypatch.setattr(access, "from_service", lambda src, dst: True)
    app = create_app(
        service, frontend_directory=tmp_path, launcher_run_id="local-secret"
    )
    with TestClient(
        access.BrowserBoundary(app, SITE, 8000),
        base_url=BASE,
        client=("127.0.0.1", 32123),
    ) as client:
        yield client


def test_shared_views_and_analysis(private, snapshot):
    for login in SITE.users:
        headers = dict(HEADERS)
        headers["tailscale-user-login"] = login
        for path in [
            "/",
            "/assets/app.js",
            "/league/matchups",
            "/api/v1/snapshots",
            f"/api/v1/snapshots/{snapshot.snapshot_id}/managers",
        ]:
            response = private.get(path, headers=headers)
            assert response.status_code == 200, (path, response.text)
            assert "no-store" in response.headers["cache-control"]
            assert "local-secret" not in response.text
    body = BaselineAnalysisRequest(
        snapshot=_selector(snapshot),
        simulation=_simulation(),
        precision=_precision(),
        outcome_model=_model(),
    ).model_dump(mode="json")
    res = private.post(
        "/api/v1/analyses/baseline", headers=dict(HEADERS, origin=ORIGIN), json=body
    )
    assert res.status_code == 200, res.text


def test_local_isolation(private, monkeypatch):
    url = "http://127.0.0.1:8000/api/v1/health"
    assert private.get(url).json()["launcher_run_id"] == "local-secret"
    assert (
        private.get(
            url, headers={"tailscale-user-login": "one@example.com"}
        ).status_code
        == 403
    )
    assert private.get(url, headers={"host": HOST}).status_code == 400
    assert private.get("/api/v1/health").status_code == 403
    monkeypatch.setattr(access, "from_service", lambda src, dst: False)
    assert private.get("/", headers=HEADERS).status_code == 403


def test_denials(private):
    for key, value in [
        ("origin", "null"),
        ("origin", "https://" + HOST + ".evil"),
        ("origin", "http://" + HOST),
        ("host", "localhost"),
        ("x-forwarded-host", "localhost"),
        ("tailscale-user-login", "other@example.com"),
        ("x-forwarded-proto", "http"),
    ]:
        assert private.get("/", headers={**HEADERS, key: value}).status_code == 403
    for key, value in HEADERS.items():
        assert (
            private.get(
                "/", headers={k: v for k, v in HEADERS.items() if k != key}
            ).status_code
            == 403
        )
        assert (
            private.get("/", headers=[*HEADERS.items(), (key, value)]).status_code
            == 403
        )
    for path in [
        "/api/v1/health",
        "/api/v1/refresh/profile",
        "/api/v1/refreshes/current",
        "/api/v1/refresh/settlement",
        "/docs",
        "/openapi.json",
        "/assets/source.js.map",
    ]:
        assert private.get(path, headers=HEADERS).status_code == 403
    duplicate = [
        *HEADERS.items(),
        ("origin", ORIGIN),
        ("origin", "https://other.example"),
    ]
    assert (
        private.post(
            "/api/v1/analyses/baseline", headers=duplicate, json={}
        ).status_code
        == 403
    )
    assert private.get("/assets/.private.js", headers=HEADERS).status_code == 403
    assert private.get("/api/v1/%68ealth", headers=HEADERS).status_code == 403
    valid = dict(HEADERS, origin=ORIGIN)
    for path in [
        "/api/v1/refreshes",
        "/api/v1/runs/test/cancel",
        "/api/v1/refreshes/id/cancel",
    ]:
        assert private.post(path, headers=valid, json={}).status_code == 403
    assert private.delete("/api/v1/runs/id", headers=valid).status_code == 403
    path = "/api/v1/analyses/baseline"
    assert private.post(path, headers=HEADERS, json={}).status_code == 403
    assert private.post(path, headers=valid, content="bad").status_code == 403
    assert (
        private.post(
            path, headers=dict(HEADERS, origin="http://localhost"), json={}
        ).status_code
        == 403
    )


def test_no_site_or_wrong_listener_cannot_enable_private_access():
    from fastapi import FastAPI

    app = FastAPI()
    for site, url in [(None, BASE), (SITE, "http://127.0.0.1:18081"), (SITE, BASE)]:
        with TestClient(
            access.BrowserBoundary(app, site, 8000),
            base_url=url,
            client=("127.0.0.1", 12345),
        ) as client:
            assert client.get("/api/v1/health").status_code == 403
            assert client.get("/api/v1/health", headers=HEADERS).status_code == 403


def test_loopback_peer_and_both_listeners(monkeypatch):
    """Real local TCP with this test process standing in for the service PID."""
    import os
    import socket
    import threading
    import time

    import httpx
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()

    @app.get("/api/v1/snapshots")
    def saved():
        return ["saved"]

    @app.get("/api/v1/health")
    def local():
        return "local"

    with socket.socket() as primary, socket.socket() as proxy:
        for listener in (primary, proxy):
            listener.bind(("127.0.0.1", 0))
        port = primary.getsockname()[1]
        shared = proxy.getsockname()[1]
        monkeypatch.setattr(access, "SERVE_PORT", shared)
        monkeypatch.setattr(access, "service_pid", os.getpid)
        server = uvicorn.Server(
            uvicorn.Config(
                access.BrowserBoundary(app, SITE, port),
                proxy_headers=False,
                access_log=False,
                log_config=None,
            )
        )
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [primary, proxy]}, daemon=True
        )
        worker.start()
        try:
            end = time.monotonic() + 5
            while worker.is_alive() and not server.started and time.monotonic() < end:
                time.sleep(0.01)
            assert server.started
            with httpx.Client(trust_env=False) as c:
                url = f"http://127.0.0.1:{shared}/api/v1"
                assert c.get(f"http://127.0.0.1:{port}/api/v1/health").json() == "local"
                assert c.get(url + "/health", headers=HEADERS).status_code == 403
                assert c.get(url + "/snapshots", headers=HEADERS).json() == ["saved"]
                monkeypatch.setattr(access, "service_pid", lambda: os.getpid() + 1)
                assert c.get(url + "/snapshots", headers=HEADERS).status_code == 403
        finally:
            server.should_exit = True
            worker.join(5)
            assert not worker.is_alive()
