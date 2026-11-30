#!/usr/bin/env python3
"""Smoke test for a deployed Baldi Online lobby: python smoke_test.py https://host.onrender.com"""
import json
import sys
import urllib.error
import urllib.request


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "BaldiLobbySmokeTest/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


if len(sys.argv) != 2:
    raise SystemExit("Uso: python smoke_test.py https://SEU-SERVICO.onrender.com")

base = sys.argv[1].rstrip("/")
try:
    health = get_json(base + "/health")
    regions = get_json(base + "/regions")
    rooms = get_json(base + "/rooms")
except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
    raise SystemExit(f"Falha no teste: {exc}")

if health.get("ok") is not True:
    raise SystemExit(f"Health check inesperado: {health}")
if not isinstance(regions.get("regions"), list):
    raise SystemExit(f"Resposta de regiões inesperada: {regions}")
if not isinstance(rooms.get("rooms"), list):
    raise SystemExit(f"Resposta de salas inesperada: {rooms}")

print("OK: Master Server respondeu por HTTPS.")
print(f"Regiões: {len(regions['regions'])}")
print(f"Salas ativas: {len(rooms['rooms'])}")
