"""Home Assistant endpoints and credential-safe live state transport."""

import os
from urllib.parse import urlsplit, urlunsplit

import requests


def endpoint(path, *, websocket=False):
    base = os.getenv("HA_URL", "").strip()
    token = os.getenv("HA_TOKEN", "").strip()
    if not base or not token:
        raise ValueError("HA_URL oder HA_TOKEN fehlt im Container")
    url = urlsplit(base)
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError("HA_URL prüfen")
    scheme = {"http": "ws", "https": "wss"}[url.scheme] if websocket else url.scheme
    return urlunsplit((scheme, url.netloc, url.path.rstrip("/") + path, "", "")), token


def states():
    url, token = endpoint("/api/states")
    try:
        response = requests.get(
            url,
            headers={"Authorization": "Bearer " + token},
            timeout=(5, 15),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise ValueError(f"HA HTTP-Fehler: {response.status_code}")
        payload = response.json()
    except requests.RequestException:
        raise ValueError("HA-Verbindung fehlgeschlagen: URL, Netzwerk und TLS prüfen") from None
    if not isinstance(payload, list):
        raise ValueError("Ungültige HA-Antwort")
    return [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("entity_id"), str)
        and isinstance(item.get("state"), str)
        and isinstance(item.get("attributes"), dict)
    ]
