"""Hosted mode: VibeCut on a server other people reach, not on the creator's Mac.

One switch, `VIBECUT_HOSTED=1`. With it off nothing here does anything and the
app is the one-person local app it has always been.

How a hosted copy keeps people apart (design/specs/hosted-beta-audit.md):

- **A worker process per person** (gateway.py). The app keeps one open
  project and a lot of module-level state (the session, the lock, the song
  list, the make job, habits, defaults, caption memory …). Rather than thread
  an owner through 200 endpoints, each signed-in person gets their own copy of
  the app as a process, with its own storage root as `VIBECUT_CACHE` /
  `VIBECUT_EXPORTS`. Nothing mutable is shared, and a project, clip, export or
  job id from someone else's worker simply isn't there: 404.
- **This file is what a worker does differently** when it is one of those
  copies: it refuses the desktop-only endpoints, lets no request name a file
  outside the person's own root (`Firewall`), checks what an upload really is
  before ffmpeg opens it (`sniff`), holds uploads to a size and a quota, bounds
  every ffmpeg run (`watch_children`) and sweeps what is left over.

Every limit is read from the environment when it is used, so a deployment (or
a test) sets it without touching code. Defaults are deliberately low.
"""

from __future__ import annotations

import ipaddress
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent.parent


def on() -> bool:
    return os.environ.get("VIBECUT_HOSTED") == "1"


def _num(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return float(default)


# ---------------------------------------------------------------------------
# limits (all env; the defaults suit a small private beta on one VM)

def upload_bytes() -> int:
    """The largest single clip a browser may send."""
    return int(_num("VIBECUT_UPLOAD_MB", 500) * 1024 * 1024)


def upload_files() -> int:
    """How many uploaded files one person may have waiting or in projects."""
    return int(_num("VIBECUT_UPLOAD_FILES", 120))


def user_bytes() -> int:
    """Everything one person may keep on the server: uploads, index, exports."""
    return int(_num("VIBECUT_USER_GB", 5) * 1024 ** 3)


def body_bytes() -> int:
    """The largest body of any other request (a voice take, a caption frame, JSON)."""
    return int(_num("VIBECUT_BODY_MB", 64) * 1024 * 1024)


def ffmpeg_seconds() -> float:
    """No single ffmpeg / ffprobe / yt-dlp run lasts longer than this."""
    return _num("VIBECUT_FFMPEG_TIMEOUT_S", 900)


def job_seconds() -> float:
    """No export or make job lasts longer than this."""
    return _num("VIBECUT_JOB_TIMEOUT_S", 1800)


def keep_days() -> float:
    """A person's data is deleted this long after they were last seen."""
    return _num("VIBECUT_KEEP_DAYS", 14)


def links_ok() -> bool:
    """May a person paste a link for the server to fetch (yt-dlp)? Off unless the owner says so."""
    return (not on()) or os.environ.get("VIBECUT_LINKS") == "1"


def index_workers(default: int) -> int:
    """Index processes per person: every worker has its own pool, so keep it small."""
    return max(1, int(_num("VIBECUT_INDEX_WORKERS", 2))) if on() else default


def limits_public() -> dict:
    """What the browser may know about the limits, to say them before they are hit."""
    return {"upload_mb": round(upload_bytes() / 1024 / 1024), "upload_files": upload_files(),
            "user_gb": round(user_bytes() / 1024 ** 3, 1), "keep_days": keep_days(), "links": links_ok()}


# ---------------------------------------------------------------------------
# refusing

class Refused(Exception):
    """Said to the person in a plain sentence; app.py turns it into the reply."""

    def __init__(self, detail: str, status: int = 403) -> None:
        super().__init__(detail)
        self.detail, self.status = detail, status


HOSTED_ONLY_LOCAL = "isn't available in the hosted beta: it works on files and apps of the computer VibeCut runs on."

# Endpoints that only make sense on the creator's own computer. Each is (method or "*", path prefix,
# what it is, in the person's words). Checked before the request reaches its handler.
DESKTOP_ONLY = (
    ("POST", "/api/music/folder", "Choosing a music folder"),
    ("POST", "/api/export/", "/photos", "Save to Photos"),
    ("POST", "/api/export/", "/reveal", "Show in Finder"),
    ("*", "/api/youtube", "", "Posting to YouTube from VibeCut"),
    ("POST", "/api/export/", "/youtube", "Posting to YouTube from VibeCut"),
)


def desktop_only(method: str, path: str) -> str | None:
    """-> the refusal for a desktop-only endpoint in hosted mode, or None."""
    if not on():
        return None
    for row in DESKTOP_ONLY:
        m, prefix, suffix, what = row if len(row) == 4 else (row[0], row[1], "", row[2])
        if m not in ("*", method) or not path.startswith(prefix):
            continue
        if suffix and not (path.endswith(suffix) or (suffix + "/") in path):
            continue
        if path == "/api/youtube" and method == "GET":
            return None     # the Share box asks whether YouTube is set up: the answer is no, not an error
        return f"{what} {HOSTED_ONLY_LOCAL}"
    return None


# ---------------------------------------------------------------------------
# whose file is it

def roots() -> list[Path]:
    """Where this worker's person keeps everything: the only places a request may name."""
    out = []
    for name in ("VIBECUT_CACHE", "VIBECUT_EXPORTS"):
        v = os.environ.get(name)
        if v:
            out.append(Path(v).expanduser())
    return out


def owned(path: str | os.PathLike) -> bool:
    """Is `path` (after symlinks and ..) inside this person's own storage?"""
    try:
        real = Path(os.path.realpath(os.path.expanduser(str(path))))
    except (OSError, ValueError):
        return False
    for r in roots():
        try:
            real.relative_to(Path(os.path.realpath(r)))
            return True
        except ValueError:
            continue
    return False


def own(path: str, what: str = "That file") -> str:
    """`path` if it is this person's; refused otherwise. Off the hosted copy every path is fine."""
    if on() and not owned(path):
        raise Refused(f"{what} isn't one of your uploads.")
    return path


def is_link(s: str) -> bool:
    return isinstance(s, str) and s.strip().lower().startswith(("http://", "https://"))


def check_link(url: str) -> str:
    """A link the server would fetch for someone: http(s) only, and never an
    address on this machine or its private network (another person's worker, a
    cloud metadata service). Refused outright unless links are switched on."""
    if not on():
        return url
    if not links_ok():
        raise Refused("Links are switched off in the hosted beta. Save the video and upload the file instead.")
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Refused("Only http and https links can be used.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except OSError as e:
        raise Refused("That link's address couldn't be found.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
                or ip.is_unspecified):
            raise Refused("That link points at a private address, which the hosted beta never fetches.")
    return url


def source(s: str, what: str = "That file") -> str:
    """A `source` a request gave: a link (by the link rule) or one of the person's own files."""
    s = (s or "").strip()
    if not on():
        return s
    return check_link(s) if is_link(s) else own(s, what)


# ---------------------------------------------------------------------------
# the request firewall: nothing a browser sends may name a server file that isn't the person's

PATH_KEYS = {"path", "paths", "folder", "file", "files", "source", "sources", "refs", "links", "font_file",
             "src_path", "dir", "directory"}
URL_SCHEMES = ("file:", "ftp:", "sftp:", "smb:", "concat:", "subfile:", "pipe:", "tcp:", "udp:", "rtmp:",
               "rtsp:", "gopher:", "crypto:", "async:", "cache:", "hls+", "unix:", "fd:")


def _names_other_file(v: str) -> bool:
    """Does this string name a file or folder on the server outside the person's roots?"""
    s = v.strip()
    if not s or len(s) > 4096 or "\x00" in s:
        return "\x00" in s
    if s in ("/", "~", ".", "\\"):
        return False        # a lone slash or tilde in someone's caption names nothing a handler would open
    low = s.lower()
    if low.startswith(URL_SCHEMES):
        return True
    if is_link(s):
        return False
    cand = os.path.expanduser(s)
    if os.path.isabs(cand):
        # an absolute path that exists is a server file; one that doesn't names nothing, but a
        # request has no business pointing outside either way once it climbs out with ..
        return (os.path.lexists(cand) or ".." in Path(cand).parts) and not owned(cand)
    if "/" in s or "\\" in s:
        return (".." in Path(s).parts or os.path.lexists(os.path.join(os.getcwd(), s))) and not owned(os.path.abspath(s))
    return False


def scan(value, key: str | None = None) -> None:
    """Walk a request's JSON (or its query): refuse any string that names a
    server file outside the person's roots, and any link the link rule
    refuses when it sits under a key that carries sources."""
    if isinstance(value, dict):
        for k, v in value.items():
            scan(v, str(k))
    elif isinstance(value, (list, tuple)):
        for v in value:
            scan(v, key)
    elif isinstance(value, str):
        if _names_other_file(value):
            raise Refused("That names a file on the server that isn't one of your uploads.")
        if key in PATH_KEYS:
            # these keys carry sources. A link goes by the link rule; anything shaped like a path,
            # or that exists where the server would look for it, must be the person's own. A plain
            # word ("defaults", "upload": some ops label where a thing came from) is not a path.
            s = value.strip()
            if is_link(s):
                check_link(s)
            elif s and (s.startswith(("/", "~", ".")) or "/" in s or "\\" in s
                        or os.path.lexists(os.path.abspath(os.path.expanduser(s)))) and not owned(s):
                raise Refused("That names a file on the server that isn't one of your uploads.")


class Firewall:
    """ASGI middleware for a hosted worker. Before the app sees a request:

    1. it must come from the gateway (the worker's own token), never from a
       page or another worker reaching the socket some other way;
    2. its path has no `..` or control characters;
    3. it isn't a desktop-only endpoint;
    4. its query and, for JSON, its body name no server file but the person's.

    The JSON body is read once here and handed on unchanged."""

    def __init__(self, app) -> None:
        self.app = app
        self.token = os.environ.get("VIBECUT_WORKER_TOKEN", "")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not on():
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        path = scope.get("path", "")
        method = scope.get("method", "GET")
        if self.token and headers.get("x-vibecut-gate") != self.token:
            return await _deny(send, 403, "Not reachable directly.")
        raw = unquote(scope.get("raw_path", b"").decode("latin-1")) if scope.get("raw_path") else path
        if any(seg in ("..", ".") for seg in (path + "/" + raw).split("/")) or "\\" in path or "\x00" in path:
            return await _deny(send, 400, "Bad address.")
        why = desktop_only(method, path)
        if why:
            return await _deny(send, 403, why)
        try:
            scan(dict(parse_qsl(scope.get("query_string", b"").decode("latin-1"))))
        except Refused as e:
            return await _deny(send, e.status, e.detail)
        ctype = headers.get("content-type", "")
        if method in ("POST", "PUT", "PATCH", "DELETE") and not ctype.strip():
            # FastAPI reads a body with no content type as JSON. Such a body would reach a handler
            # unread by the scan below, so it is declared as what it is: bytes (an upload).
            scope = {**scope, "headers": [*scope.get("headers", []), (b"content-type", b"application/octet-stream")]}
        if method in ("POST", "PUT", "PATCH", "DELETE") and "json" in ctype:
            body = b""
            more = True
            while more:
                msg = await receive()
                if msg["type"] == "http.disconnect":
                    return
                body += msg.get("body", b"")
                more = msg.get("more_body", False)
                if len(body) > body_bytes():
                    return await _deny(send, 413, "That request is too large.")
            try:
                if body.strip():
                    scan(json.loads(body))
            except Refused as e:
                return await _deny(send, e.status, e.detail)
            except ValueError:
                pass      # not JSON after all: the handler says so

            sent = False

            async def replay():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, replay, send)
            return
        await self.app(scope, receive, send)


async def _deny(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


# ---------------------------------------------------------------------------
# uploads: what a file really is, before ffmpeg is pointed at it

# ffmpeg picks a demuxer from a file's content, not its name. A text playlist
# (HLS, ffconcat) saved as "clip.mp4" would make it open whatever the playlist
# names -- other files on the server. So an upload must *be* one of these.
_ISO_BOXES = (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot")


def sniff(head: bytes) -> str | None:
    """-> "video" (ISO media: mp4 / mov / m4a / heic), "jpeg", "png", "audio",
    "webm", or None for anything else. `head`: the file's first bytes (≥ 16)."""
    if len(head) < 12:
        return None
    if head[4:8] in _ISO_BOXES:
        return "video"
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE" or head[:4] in (b"OggS", b"fLaC") or head[:3] == b"ID3" \
            or (head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio"
    return None


MEDIA_KINDS = {".mp4": ("video",), ".mov": ("video",), ".m4v": ("video",), ".jpg": ("jpeg",), ".jpeg": ("jpeg",),
               ".png": ("png",), ".heic": ("video",), ".heif": ("video",),
               ".m4a": ("video",), ".mp3": ("audio",), ".wav": ("audio",), ".ogg": ("audio",), ".flac": ("audio",),
               ".aac": ("audio",), ".webm": ("webm",), ".mkv": ("webm",)}


def kind_ok(name: str, head: bytes) -> bool:
    """Is the file what its name says? Off the hosted copy nothing is checked."""
    if not on():
        return True
    return sniff(head) in MEDIA_KINDS.get(Path(name).suffix.lower(), ())


def check_file(path: str | os.PathLike) -> None:
    """A saved upload that isn't what its name says is deleted and refused."""
    if not on():
        return
    try:
        with open(path, "rb") as fh:
            head = fh.read(64)
    except OSError:
        head = b""
    if not kind_ok(str(path), head):
        try:
            os.remove(path)
        except OSError:
            pass
        raise Refused("That file isn't the kind its name says, so it wasn't kept.", 400)


def safe_name(name: str, fallback: str = "clip") -> str:
    """A file name with nothing in it but a name: no folders, control characters or leading dots."""
    base = os.path.basename(name.replace("\\", "/")).strip()
    base = "".join(ch for ch in base if ch.isprintable() and ch not in '/\\:*?"<>|')[:120].lstrip(".")
    return base or fallback


def tree_bytes(root: str | os.PathLike) -> tuple[int, int]:
    """-> (bytes, files) under `root`."""
    total = n = 0
    for d, _dirs, files in os.walk(root):
        for f in files:
            try:
                total += os.lstat(os.path.join(d, f)).st_size
                n += 1
            except OSError:
                pass
    return total, n


def room_for_upload(uploads: Path, incoming: int | None) -> None:
    """Refuse an upload the person has no room for: too big, too many, or over their quota."""
    if not on():
        return
    if incoming is not None and incoming > upload_bytes():
        raise Refused(f"That file is larger than the {limits_public()['upload_mb']} MB a clip can be in the beta.", 413)
    _b, n = tree_bytes(uploads) if uploads.exists() else (0, 0)
    if n >= upload_files():
        raise Refused(f"You have {n} uploaded files, the most the beta keeps for one person. "
                      "Delete a project you no longer need to make room.", 413)
    used = sum(tree_bytes(r)[0] for r in roots() if r.exists())
    if used + (incoming or 0) > user_bytes():
        raise Refused(f"Your space in the beta ({limits_public()['user_gb']} GB) is full. "
                      "Delete a project or an export you no longer need.", 413)


# ---------------------------------------------------------------------------
# every ffmpeg run is bounded

_watch_lock = threading.Lock()
_watched: dict[int, tuple[subprocess.Popen, float]] = {}
_watching = False
BOUNDED = ("ffmpeg", "ffprobe", "yt-dlp", "swiftc", "sips")


def watch_children() -> None:
    """From now on a child process that is ffmpeg, ffprobe or yt-dlp is killed
    once it has run for `ffmpeg_seconds()`. One place, so no call site can
    forget: subprocess.run and Popen both go through Popen."""
    global _watching
    if _watching:
        return
    _watching = True
    real = subprocess.Popen

    class Bounded(real):   # type: ignore[misc, valid-type]
        def __init__(self, args, *a, **kw):
            super().__init__(args, *a, **kw)
            try:
                first = args if isinstance(args, (str, bytes, os.PathLike)) else list(args)[0]
                if os.path.basename(os.fsdecode(first)).split(".")[0] in BOUNDED:
                    with _watch_lock:
                        _watched[self.pid] = (self, time.time() + ffmpeg_seconds())
            except Exception:  # noqa: BLE001 -- never a reason for the run itself to fail
                pass

    subprocess.Popen = Bounded   # type: ignore[misc]

    def loop() -> None:
        while True:
            time.sleep(2.0)
            now = time.time()
            with _watch_lock:
                rows = list(_watched.items())
            for pid, (proc, deadline) in rows:
                if proc.poll() is not None:
                    with _watch_lock:
                        _watched.pop(pid, None)
                elif now > deadline:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    with _watch_lock:
                        _watched.pop(pid, None)

    threading.Thread(target=loop, daemon=True, name="vibecut-watchdog").start()


def running_children() -> int:
    with _watch_lock:
        return sum(1 for p, _ in _watched.values() if p.poll() is None)


# ---------------------------------------------------------------------------
# cleaning up

def sweep(folder: str | os.PathLike, older_s: float, keep: set[str] | None = None) -> int:
    """Delete what is directly inside `folder` and hasn't been touched for
    `older_s` seconds, except paths in `keep` (and anything holding one). -> how many went."""
    gone = 0
    now = time.time()
    keep = {os.path.realpath(k) for k in (keep or set())}
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return 0
    for e in entries:
        try:
            real = os.path.realpath(e.path)
            if any(k == real or k.startswith(real + os.sep) for k in keep):
                continue
            newest = e.stat(follow_symlinks=False).st_mtime
            if e.is_dir(follow_symlinks=False):
                for d, _ds, fs in os.walk(e.path):
                    for f in fs:
                        try:
                            newest = max(newest, os.lstat(os.path.join(d, f)).st_mtime)
                        except OSError:
                            pass
            if now - newest < older_s:
                continue
            if e.is_dir(follow_symlinks=False):
                shutil.rmtree(e.path, ignore_errors=True)
            else:
                os.remove(e.path)
            gone += 1
        except OSError:
            continue
    return gone


def env_files_ok() -> bool:
    """May keys be read from web/.env? On the creator's Mac yes; on a hosted
    copy never: keys come from the environment (the host's secrets) only."""
    return not on()
