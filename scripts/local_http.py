"""Response writing and disconnect handling for the local IDD HTTP servers."""

from __future__ import annotations

import errno
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
import json
import os
from pathlib import Path
import select
import subprocess
import sys


def load_page_template(filename: str) -> str:
    """Inline the shared UI resources before serving either standalone page."""
    web = Path(__file__).with_name("web")
    template = (web / filename).read_text(encoding="utf-8")
    motion = (web / "motion-properties.css.inc").read_text(encoding="utf-8")
    appearance = (web / "appearance.js.inc").read_text(encoding="utf-8")
    return template.replace("/* IDD shared motion properties */\n", motion).replace(
        "/* IDD shared appearance */", appearance
    )


def system_appearance(client_ip: str) -> str | None:
    """Read the Mac's effective global preference only for its local browser."""
    if sys.platform != "darwin" or not ip_address(client_ip).is_loopback:
        return None
    try:
        result = subprocess.run(
            ["/usr/bin/defaults", "read", "-g", "AppleInterfaceStyle"],
            capture_output=True, timeout=1, env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode == 0:
        return {b"Dark": "dark", b"Light": "light"}.get(result.stdout.strip())
    # macOS removes AppleInterfaceStyle when switching back to Aqua.
    if result.returncode == 1 and (b"does not exist" in result.stderr or b"Could not find key" in result.stderr):
        return "light"
    return None


_CLIENT_DISCONNECT_ERRNOS = frozenset(
    code
    for code in (
        errno.EPIPE,
        errno.ECONNRESET,
        errno.ECONNABORTED,
        errno.ESHUTDOWN,
        getattr(errno, "EPROTOTYPE", None),
    )
    if code is not None
)


def _is_client_disconnect(exc: BaseException) -> bool:
    """Return True when `exc` indicates the HTTP client closed the socket early."""
    if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
        return True
    return isinstance(exc, OSError) and getattr(exc, "errno", None) in _CLIENT_DISCONNECT_ERRNOS


class LocalHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server configured for clean local port reuse and shutdown."""

    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request: object, client_address: object) -> None:
        _, exc, _ = sys.exc_info()
        if exc is not None and _is_client_disconnect(exc):
            return
        super().handle_error(request, client_address)


class LocalRequestHandler(BaseHTTPRequestHandler):
    """Write no-store responses and close quietly when the client disconnects."""

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_page(self, rendered: str) -> None:
        theme = system_appearance(self.client_address[0])
        rendered = rendered.replace(
            'data-system-theme="__IDD_SYSTEM_THEME__"', f'data-system-theme="{theme or ""}"', 1
        )
        self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", rendered.encode("utf-8"))

    def _stream_appearance(self) -> None:
        client_ip = self.client_address[0]
        theme = system_appearance(client_ip)
        if theme is None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True
        last_theme = None
        while True:
            if theme != last_theme:
                self.wfile.write(f"data: {theme or ''}\n\n".encode("ascii"))
                self.wfile.flush()
                last_theme = theme
            # Wake immediately when the tab closes or switches to a manual theme.
            readable, _, _ = select.select([self.connection], [], [], 3)
            if readable:
                return
            theme = system_appearance(client_ip)

    def _send_bytes(self, status: HTTPStatus, content_type: str, payload: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
        except OSError as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            raise

    def _send_json(self, status: HTTPStatus, obj: object) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", body)
