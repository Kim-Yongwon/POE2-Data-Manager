"""Resolve the current Path of Exile 2 CDN revision from the patch server."""
import json
import re
import socket
import time


CDN_URL = re.compile(r"https://patch-poe2\.poecdn\.com/[0-9]+(?:\.[0-9]+)+/")
URL_PREFIX = "https://".encode("utf-16le")
MAX_REPLY = 4096


def read_patch_url(reply):
    start = reply.find(URL_PREFIX)
    if start <= 0:
        return None
    end = start + reply[start - 1] * 2
    if len(reply) < end:
        return None
    url = reply[start:end].decode("utf-16le")
    if not CDN_URL.fullmatch(url):
        raise ValueError("Unexpected URL in patch server response")
    return url


def discover_patch():
    deadline = time.monotonic() + 12
    reply = b""
    with socket.create_connection(("patch.pathofexile2.com", 13060), timeout=8) as connection:
        connection.sendall(bytes([1, 7]))
        while len(reply) < MAX_REPLY:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            connection.settimeout(remaining)
            chunk = connection.recv(MAX_REPLY - len(reply))
            if not chunk:
                break
            reply += chunk
            url = read_patch_url(reply)
            if url:
                return {"cdn": url, "patch": url.rstrip("/").rsplit("/", 1)[-1]}
    raise RuntimeError("No complete official CDN patch response")


if __name__ == "__main__":
    print(json.dumps(discover_patch()))
