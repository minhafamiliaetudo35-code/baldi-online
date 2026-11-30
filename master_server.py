#!/usr/bin/env python3
"""Baldi Online public lobby registry.

This service lists game rooms. It does NOT relay ENet/gameplay traffic.
Uses only Python's standard library and is compatible with Render Web Services.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import json
import os
import re
import secrets
import threading
import time

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8099"))
ROOM_TTL_SECONDS = 60
MAX_ROOMS = 300
MAX_BODY_BYTES = 4096
MAX_PLAYERS = 8
VALID_REGIONS = {"sa", "na", "eu", "asia", "oceania"}
ROOMS: dict[str, dict] = {}
LOCK = threading.Lock()

# Simple global guard against accidental or automated room floods.
REGISTER_WINDOW_SECONDS = 60
MAX_REGISTRATIONS_PER_WINDOW = 40
REGISTRATION_TIMES: list[float] = []

REGIONS = [
    {"id": "sa", "name": "South America", "emoji": "🇧🇷"},
    {"id": "na", "name": "North America", "emoji": "🇺🇸"},
    {"id": "eu", "name": "Europe", "emoji": "🇪🇺"},
    {"id": "asia", "name": "Asia", "emoji": "🌏"},
    {"id": "oceania", "name": "Oceania", "emoji": "🇦🇺"},
]

HOSTNAME_RE = re.compile(r"^(?=.{1,100}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$")


def cleanup_expired_rooms() -> None:
    cutoff = time.time() - ROOM_TTL_SECONDS
    with LOCK:
        for room_id in list(ROOMS):
            if ROOMS[room_id].get("last_seen", 0) < cutoff:
                del ROOMS[room_id]


def public_room(room: dict) -> dict:
    """Return public room data without the private host token."""
    return {
        "id": room["id"],
        "name": room["name"],
        "host": room["host"],
        "address": room["address"],
        "port": room["port"],
        "region": room["region"],
        "players": room["players"],
        "max_players": room["max_players"],
        "mode": room["mode"],
    }


def _clean_text(value: object, fallback: str, limit: int) -> str:
    text = str(value if value is not None else fallback).strip()
    # Remove control characters so names cannot forge log lines or UI output.
    text = "".join(ch for ch in text if ch.isprintable())
    return (text or fallback)[:limit]


def _valid_host_address(value: object) -> str | None:
    address = str(value or "").strip()
    if not address or len(address) > 100:
        return None
    # This accepts IPv4/IPv6 literals and DNS names. Private IPs are allowed for
    # LAN tests, but they will not be reachable by players outside that LAN.
    try:
        import ipaddress
        ipaddress.ip_address(address)
        return address
    except ValueError:
        if HOSTNAME_RE.fullmatch(address) and ".." not in address:
            return address
    return None


def _registration_allowed() -> bool:
    now = time.time()
    with LOCK:
        while REGISTRATION_TIMES and REGISTRATION_TIMES[0] < now - REGISTER_WINDOW_SECONDS:
            REGISTRATION_TIMES.pop(0)
        if len(REGISTRATION_TIMES) >= MAX_REGISTRATIONS_PER_WINDOW:
            return False
        REGISTRATION_TIMES.append(now)
        return True


class LobbyHandler(BaseHTTPRequestHandler):
    server_version = "BaldiLobby/1.0"

    def send_json(self, status: int, data: dict) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY_BYTES:
                return None
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            return data if isinstance(data, dict) else None
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return None

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_json(200, {"ok": True})

    def do_GET(self) -> None:  # noqa: N802
        cleanup_expired_rooms()
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self.send_json(200, {
                "ok": True,
                "service": "Baldi Online Lobby",
                "message": "Lobby online!",
                "endpoints": {
                    "health": "/health",
                    "rooms": "/rooms",
                    "regions": "/regions",
                },
            })
        if parsed.path == "/health":
            return self.send_json(200, {
                "ok": True,
                "service": "Baldi Online Lobby",
                "rooms": len(ROOMS),
                "time": int(time.time()),
            })
        if parsed.path == "/regions":
            return self.send_json(200, {"regions": REGIONS})
        if parsed.path == "/rooms":
            query = parse_qs(parsed.query)
            wanted = (query.get("region", ["all"])[0] or "all").lower()
            if wanted not in VALID_REGIONS and wanted != "all":
                return self.send_json(400, {"error": "invalid region"})
            with LOCK:
                rooms = [public_room(room) for room in ROOMS.values()]
            if wanted != "all":
                rooms = [room for room in rooms if room["region"] == wanted]
            return self.send_json(200, {"rooms": rooms})
        return self.send_json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        data = self._read_json()
        if data is None:
            return self.send_json(400, {"error": "invalid JSON or body size"})

        if parsed.path == "/register":
            if not _registration_allowed():
                return self.send_json(429, {"error": "too many registrations; try again later"})

            address = _valid_host_address(data.get("address"))
            if address is None:
                return self.send_json(400, {"error": "address must be an IP address or hostname"})

            region = str(data.get("region", "sa")).lower()
            if region not in VALID_REGIONS:
                return self.send_json(400, {"error": "invalid region"})

            try:
                port = int(data.get("port", 2456))
                players = int(data.get("players", 1))
            except (TypeError, ValueError):
                return self.send_json(400, {"error": "port and players must be numbers"})
            if not 1 <= port <= 65535:
                return self.send_json(400, {"error": "port must be between 1 and 65535"})
            if not 1 <= players <= MAX_PLAYERS:
                return self.send_json(400, {"error": f"players must be between 1 and {MAX_PLAYERS}"})

            room_id = secrets.token_urlsafe(9)
            room_token = secrets.token_urlsafe(32)
            room = {
                "id": room_id,
                "room_token": room_token,  # private; never returned by GET /rooms
                "name": _clean_text(data.get("name"), "Sala do Baldi", 28),
                "host": _clean_text(data.get("host"), "Anfitrião", 24),
                "address": address,
                "port": port,
                "region": region,
                "players": players,
                "max_players": MAX_PLAYERS,
                "mode": _clean_text(data.get("mode"), "Escola", 20),
                "last_seen": time.time(),
            }
            with LOCK:
                if len(ROOMS) >= MAX_ROOMS:
                    return self.send_json(503, {"error": "lobby is full; try again later"})
                ROOMS[room_id] = room
            return self.send_json(201, {
                "room": public_room(room),
                "room_token": room_token,
            })

        if parsed.path == "/heartbeat":
            token = str(data.get("room_token", ""))
            if len(token) < 24:
                return self.send_json(401, {"error": "invalid room token"})
            try:
                players = int(data.get("players", 1))
            except (TypeError, ValueError):
                return self.send_json(400, {"error": "players must be a number"})
            if not 1 <= players <= MAX_PLAYERS:
                return self.send_json(400, {"error": f"players must be between 1 and {MAX_PLAYERS}"})
            with LOCK:
                room = next((r for r in ROOMS.values() if secrets.compare_digest(r["room_token"], token)), None)
                if room is None:
                    return self.send_json(404, {"error": "room expired or token invalid"})
                room["last_seen"] = time.time()
                room["players"] = players
            return self.send_json(200, {"ok": True})

        return self.send_json(404, {"error": "not found"})

    def do_DELETE(self) -> None:  # noqa: N802
        # The Godot client sends DELETE /<room_token> when the host leaves.
        token = urlparse(self.path).path.strip("/")
        if not token:
            return self.send_json(404, {"ok": False})
        with LOCK:
            room_id = next((rid for rid, room in ROOMS.items()
                            if secrets.compare_digest(room["room_token"], token)), None)
            existed = room_id is not None
            if existed:
                del ROOMS[room_id]
        return self.send_json(200 if existed else 404, {"ok": existed})

    def log_message(self, fmt: str, *args: object) -> None:
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), LobbyHandler)
    print(f"Baldi Online Lobby listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
