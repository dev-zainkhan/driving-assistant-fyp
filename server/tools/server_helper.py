"""Helpers for server.bat (project folder).

    python tools/server_helper.py links normal   prints the phone camera links (this laptop and Wi-Fi)
    python tools/server_helper.py links test     prints the server links (laptop and Wi-Fi)
    python tools/server_helper.py announce MODE  waits until the server is ready, then prints the links again
    python tools/server_helper.py links nextjs   prints the Next.js dashboard links
    python tools/server_helper.py test-videos    waits for the server, then plays the test videos as the 4 cameras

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

# Backup mode videos for "server.bat test" (paths as GET /api/sources/videos lists them).
# The road videos from the user's phone (WhatsApp, 2026-12-12) come first, each at its own camera.
DEMO_VIDEOS = {
    "front": "videos/demo/road_1.mp4",  # WhatsApp Video 2026-12-12 at 7.48.22 PM
    "back": "videos/demo/road_2.mp4",  # 7.48.35 PM
    "right": "videos/demo/road_3.mp4",  # 7.49.00 PM
    "left": "videos/demo/road_4.mp4",  # 7.49.00 PM (1)
}
# The older test videos, used when the demo videos are not there (the GitHub copy has only abc.mp4).
TEST_VIDEOS = {
    "front": "videos/abc.mp4",
    "back": "videos/test/back.webm",
    "left": "videos/test/left.webm",
    "right": "videos/test/right.webm",
}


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


def pick_videos(listed: set[str]) -> dict[str, str]:
    """For each camera its DEMO_VIDEOS road video if it is there, else its TEST_VIDEOS video;
    a missing one is replaced by abc.mp4 (the GitHub copy has only abc.mp4)."""
    out = {}
    for pos, path in DEMO_VIDEOS.items():
        if path in listed:
            out[pos] = path
    for pos, path in TEST_VIDEOS.items():
        if pos in out:
            continue
        if path in listed:
            out[pos] = path
        elif TEST_VIDEOS["front"] in listed:
            out[pos] = TEST_VIDEOS["front"]
    return out


def test_videos(timeout_s: float = 180) -> int:
    """Wait until the detector is ready, then start backup mode with TEST_VIDEOS."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            if _get("/api/health").get("detector") == "ready":
                break
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(2)
    else:
        print("[test] server did not get ready, videos not started")
        return 1
    try:
        listed = {v["path"] for v in _get("/api/sources/videos").get("videos", [])}
    except (urllib.error.URLError, OSError, ValueError):
        listed = set(TEST_VIDEOS.values())
    files = pick_videos(listed)
    if not files:
        print("[test] no test videos found in the videos folder")
        return 1
    body = json.dumps(files).encode()
    req = urllib.request.Request(
        # backup=true: cameras with an uploaded video play that one (its saved boxes) instead
        BASE + "/api/sources/files?backup=true", data=body, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            answer = json.load(r)
            started = answer.get("started", [])
            if answer.get("uploaded"):
                print(f"[test] uploaded videos play on: {', '.join(answer['uploaded'])} (server videos are the backup)")
    except urllib.error.HTTPError as e:
        print(f"[test] could not start the videos: {e.read().decode(errors='replace')}")
        return 1
    print(f"[test] videos playing on: {', '.join(started)}")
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
