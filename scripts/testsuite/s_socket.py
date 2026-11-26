"""Socket.IO join: websocket first, xhr-polling fallback when the upgrade is refused."""

import json

import httpx
import pytest

from agent.errors import AuthError, BackendError
from integrations.overleaf import socketio

PROJECT = {"_id": "p1", "rootDoc_id": "d1", "rootFolder": [{"_id": "r", "docs": [{"_id": "d1", "name": "main.tex"}]}]}
JOIN = "5:::" + json.dumps({"name": "joinProjectResponse", "args": [{"project": PROJECT}]})


def framed(*packets: str) -> str:
    return "".join(f"�{len(p)}�{p}" for p in packets)


def polling_server(transports: str, body: str):
    calls = []

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(f"{req.method} {req.url.path}")
        if req.url.path == "/socket.io/1/":
            return httpx.Response(200, text=f"sid{len(calls)}:60:60:{transports}")
        if "/xhr-polling/" in req.url.path:
            return httpx.Response(200, text=body if req.method == "GET" else "1")
        return httpx.Response(404)

    return httpx.Client(base_url="https://ol.test", transport=httpx.MockTransport(handle)), calls


def test_split_payload():
    assert socketio.split_payload("1::") == ["1::"]
    assert socketio.split_payload(framed("1::", "2::", JOIN)) == ["1::", "2::", JOIN]
    assert socketio.split_payload("") == []


def test_polling_only_server():
    client, calls = polling_server("xhr-polling", framed("1::", "2::", JOIN))
    project = socketio.join_project(client, "https://ol.test", "p1", "ua", 5)
    assert project["rootDoc_id"] == "d1"
    assert "POST /socket.io/1/xhr-polling/sid1" in calls  # heartbeat answered / disconnect sent


def test_websocket_refused_falls_back_to_polling(monkeypatch):
    def refused(*args, **kwargs):
        raise BackendError("Could not open the Overleaf project socket: Handshake status 502")

    monkeypatch.setattr(socketio, "_join_websocket", refused)
    client, calls = polling_server("websocket,xhr-polling", JOIN)
    assert socketio.join_project(client, "https://ol.test", "p1", "ua", 5)["_id"] == "p1"
    assert calls.count("GET /socket.io/1/") == 2  # fresh handshake for the fallback


def test_rejection_is_an_auth_error():
    reject = "5:::" + json.dumps({"name": "connectionRejected", "args": [{"message": "no"}]})
    client, _ = polling_server("xhr-polling", reject)
    with pytest.raises(AuthError):
        socketio.join_project(client, "https://ol.test", "p1", "ua", 5)
