"""Helpers for server.bat (project folder).

    python tools/server_helper.py links normal   prints the phone camera links (this laptop and Wi-Fi)
    python tools/server_helper.py links test     prints the server links (laptop and Wi-Fi)
    python tools/server_helper.py announce MODE  waits until the server is ready, then prints the links again
    python tools/server_helper.py links nextjs   prints the Next.js dashboard links
    python tools/server_helper.py test-videos    waits for the server, then says which video plays as which camera

Only the standard library: it runs before the server is up and does not load torch.
"""

from __future__ import annotations

import json
import socket
import sys
import time
import urllib.error
import urllib.request

PORT = 8000
BASE = f"http://localhost:{PORT}"

# The server itself plays the videos chosen on /camera (server/data/playlist.json; by default the
# four backup videos in videos/backup/), each processed first (app/core/playlist.py).
CAMERAS = ("front", "back", "left", "right")


def wifi_ip() -> str | None:
    """The laptop's address on the network (the one with the default route). Sends nothing."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def links(mode: str) -> None:
    ip = wifi_ip()
    print()
    if mode == "nextjs":
        print("  Next.js dashboard:")
        print("    This laptop : http://localhost:3000")
        if ip:
            print(f"    Wi-Fi       : http://{ip}:3000")
        print()
        print("  Stop: close this window, press Ctrl+C, or double-click stop_nextjs.bat")
        print()
        return
    no_net = "not connected to a network"
    line = "  " + "=" * 66
    print(line)
    if mode == "test":
        print("  TEST SERVER (videos play as the 4 cameras)")
    else:
        print("  NORMAL SERVER (phones send their camera frames)")
    print(line)
    print("  SERVER")
    print(f"    On this laptop   : http://localhost:{PORT}")
    print(f"    From a phone     : http://{ip}:{PORT}" if ip else f"    From a phone     : {no_net}")
    print()
    print("  VIDEO PROCESSING PAGE (give videos: each is checked fully, then shown with the results)")
    print(f"    On this laptop   : http://localhost:{PORT}/camera")
    print(f"    From a phone     : http://{ip}:{PORT}/camera" if ip else f"    From a phone     : {no_net}")
    print("    (or type the address with /camera in any app's server box)")
    print()
    if mode != "test":
        print("  LIVE PHONE CAMERA PAGE (open on each camera phone, choose its position, press Play)")
        print(f"    On this laptop   : http://localhost:{PORT}/camera/live.html")
        print(f"    From a phone     : http://{ip}:{PORT}/camera/live.html" if ip else f"    From a phone     : {no_net}")
        print()
    print("  TYPE THIS IN THE APPS (React Native / Flutter on a phone, same Wi-Fi):")
    print(f"    {ip}:{PORT}" if ip else f"    {no_net} (on this laptop use localhost:{PORT})")
    print(f"    (React / Next.js on this laptop: localhost:{PORT})")
    print(line)
    print("  Stop: close this window, press Ctrl+C, or double-click stop_server.bat")
    print()


def announce(mode: str, timeout_s: float = 300) -> int:
    """Print the addresses again once the server answers: the start-up logs push the first copy away."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            if _get("/api/health").get("detector") == "ready":
                break
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(2)
    else:
        return 1
    print("\n  SERVER IS READY", flush=True)
    links(mode)
    sys.stdout.flush()
    return 0


def _get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=3) as r:
        return json.load(r)


def playlist_lines(status: dict) -> list[str]:
    """GET /api/playlist in plain words, one line per camera."""
    words = {"playing": "plays", "starting": "starting", "running": "being processed", "queued": "waits to be processed",
             "waiting": "waits", "failed": "could not be processed", "off": "off (no video chosen)"}
    out = []
    for cam in CAMERAS:
        c = status.get("cameras", {}).get(cam) or {}
        name = (c.get("path") or "").rsplit("/", 1)[-1]
        state = words.get(c.get("state"), c.get("state") or "?")
        out.append(f"{cam:>5}: {name + ' ' if name else ''}{state}")
    return out


def test_videos(timeout_s: float = 180) -> int:
    """Wait until the detector is ready, then say which processed video plays as which camera."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            if _get("/api/health").get("detector") == "ready":
                break
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(2)
    else:
        print("[test] server did not get ready")
        return 1
    try:
        status = _get("/api/playlist")
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"[test] could not read the chosen videos: {e}")
        return 1
    print("[test] videos (processed first, then they play; change them on <address>/camera):")
    for line in playlist_lines(status):
        print(f"[test]   {line}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "links" and argv[1] in ("normal", "test", "nextjs"):
        links(argv[1])
        return 0
    if len(argv) >= 2 and argv[0] == "announce" and argv[1] in ("normal", "test"):
        return announce(argv[1])
    if argv[:1] == ["test-videos"]:
        return test_videos()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
