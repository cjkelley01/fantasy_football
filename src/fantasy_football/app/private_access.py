"""Opt-in Windows Serve listener. Never use forwarded identity on the local API."""

import ntpath
import re
from dataclasses import dataclass

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.routing import Match

SERVE_PORT = 18080
LOOPBACK = "127.0.0.1"
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_READ = {
    "/assets/{asset_path:path}",
    "/{frontend_path:path}",
    "/api/v1/history/cgl",
    "/api/v1/snapshots",
    "/api/v1/snapshots/{snapshot_id}",
    "/api/v1/runs",
    "/api/v1/runs/{run_id}",
    *(
        "/api/v1/snapshots/{snapshot_id}/" + suffix
        for suffix in (
            "draft-roster-evidence",
            "teams/{team_id}/weekly-lineup",
            "league-results",
            "recent-results",
            "shared-forecast",
            "baseline-status",
            "managers",
        )
    ),
    *(
        "/api/v1/runs/{run_id}/" + suffix
        for suffix in (
            "progress",
            "result",
            "freshness",
            "candidates",
            "candidates/{candidate_id}",
            "states/{state_id}",
        )
    ),
}
_ANALYSIS = {
    *(
        "/api/v1/analyses/" + name
        for name in (
            "projected-baseline",
            "observed-lineup-projection",
            "projected-scenario",
            "baseline",
            "manual-scenario",
            "projected-opportunities",
            "transaction-plan",
            "trade-discovery",
            "acquisition-outlook",
            "acquisition-check",
            "action-search",
        )
    ),
    *(
        "/api/v1/runs/" + name
        for name in (
            "focused-acquisition",
            "baseline",
            "baseline/ensure",
            "manual-scenario",
            "action-search",
        )
    ),
}


@dataclass(frozen=True)
class PrivateSite:
    host: str
    users: frozenset[str]

    @classmethod
    def configured(cls, env, port):
        host = env.get("WAR_ROOM_SERVE_HOST")
        users = env.get("WAR_ROOM_SERVE_USERS")
        if host is None and users is None:
            return None
        if not host or not re.fullmatch(rf"{_LABEL}\.{_LABEL}\.ts\.net", host):
            raise ValueError(
                "WAR_ROOM_SERVE_HOST must be a lowercase MagicDNS machine FQDN"
            )
        names = (users or "").split(",")
        if len(set(names)) != len(names) or any(
            not re.fullmatch(rf"[a-z0-9._+-]+@{_LABEL}(?:\.{_LABEL})+", user)
            for user in names
        ):
            raise ValueError(
                "WAR_ROOM_SERVE_USERS requires distinct lowercase email logins"
            )
        if port == SERVE_PORT:
            raise ValueError("Private Serve port conflicts with local port")
        return cls(host, frozenset(names))


def service_pid():
    import psutil

    service = psutil.win_service_get("Tailscale")
    pid = service.pid()
    if service.status() != "running" or not pid or pid <= 0:
        raise OSError("Tailscale service unavailable")
    return pid


def _verified_daemon_child(service, owner_pid):
    """Windows Tailscale supervises a direct child of the same executable."""
    import psutil

    child = psutil.Process(owner_pid)
    parent_path = ntpath.normcase(service.exe())
    return (
        ntpath.basename(parent_path) == "tailscaled.exe"
        and ntpath.normcase(child.exe()) == parent_path
        and child.ppid() == service.pid
        and child.create_time() >= service.create_time()
        and child.username().casefold() == service.username().casefold()
        and child.is_running()
        and service.is_running()
    )


def from_service(client, server):
    """Match the live outbound TCP owner to the SCM service or its daemon child."""
    import psutil

    try:
        pid = service_pid()
        owners = [
            row.pid
            for row in psutil.net_connections(kind="tcp4")
            if row.laddr == client
            and row.raddr == server
            and row.status == psutil.CONN_ESTABLISHED
        ]
        if len(owners) != 1 or not owners[0]:
            return False
        owner = owners[0]
        if owner != pid and not _verified_daemon_child(psutil.Process(pid), owner):
            return False
        return service_pid() == pid
    except (OSError, psutil.Error):
        return False


def allowed_route(app, scope):
    path = scope["path"]
    if path.startswith("/assets/") and not re.fullmatch(
        r"/assets/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:js|css|woff2?|png|svg|webp|ico)", path
    ):
        return False
    for route in app.routes:
        if route.matches(scope)[0] == Match.FULL:
            if route.path == "/{frontend_path:path}" and path.split("/")[1] in (
                "api",
                "docs",
                "redoc",
            ):
                return False
            return route.path in (_READ if scope["method"] == "GET" else _ANALYSIS)
    return False


def trusted_request(site, scope, headers):
    host = [site.host]
    origin = ["https://" + site.host]
    method = scope["method"]
    return (
        method in ("GET", "POST")
        and headers.getlist("host") == host
        and headers.getlist("x-forwarded-host") == host
        and headers.getlist("x-forwarded-proto") == ["https"]
        and len(headers.getlist("tailscale-user-login")) == 1
        and headers["tailscale-user-login"] in site.users
        and headers.getlist("origin") in ([origin, []] if method == "GET" else [origin])
        and (method == "GET" or headers.getlist("content-type") == ["application/json"])
        and "upgrade" not in headers
    )


class BrowserBoundary:
    def __init__(self, app, site, local_port):
        self.local_port = local_port
        self.app = app
        self.site = site

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        headers = Headers(scope=scope)
        server = tuple(scope.get("server") or ())
        client = tuple(scope.get("client") or ())
        private = self.site is not None and server == (LOOPBACK, SERVE_PORT)
        if (
            server == (LOOPBACK, self.local_port)
            and len(client) == 2
            and client[0] == LOOPBACK
        ):
            if not any(
                k.startswith(("tailscale-", "x-forwarded-")) or k == "forwarded"
                for k in headers
            ):
                return await self.app(scope, receive, send)
        elif (
            private
            and len(client) == 2
            and client[0] == LOOPBACK
            and trusted_request(self.site, scope, headers)
            and allowed_route(self.app, scope)
            and await run_in_threadpool(from_service, client, server)
        ):
            # Only trusted requests reach the existing loopback-only application.
            inner = dict(scope)
            inner["headers"] = [
                (k, v)
                for k, v in scope["headers"]
                if not k.startswith((b"tailscale-", b"x-forwarded-"))
                and k
                not in {b"forwarded", b"origin", b"host", b"cookie", b"authorization"}
            ]
            inner["headers"].append((b"host", b"127.0.0.1"))

            async def secure(message):
                if message["type"] == "http.response.start":
                    out = MutableHeaders(scope=message)
                    out["cache-control"] = "private, no-store"
                    out["referrer-policy"] = "no-referrer"
                    out["x-content-type-options"] = "nosniff"
                    out["content-security-policy"] = (
                        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; connect-src 'self'; script-src 'self'"
                    )
                await send(message)

            return await self.app(inner, receive, secure)
        denied = JSONResponse(
            {"error": {"code": "private_access_denied", "message": "Access denied."}},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )
        return await denied(scope, receive, send)
