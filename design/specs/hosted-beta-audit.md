# Hosted beta: audit and design (2026-12-14)

Goal: external testers open a URL, upload their own footage, use the real
editing pipeline, revise the edit and download the result. Target host: a
Replit Reserved VM (Linux). Branch `claude/hosted-beta`, cut from `main` at
`7b08ff0` (which already holds #81).

**Two decisions are the owner's and are not made here** (CLAUDE.team.md):

1. "Public / hosted copies run with AI off" and "Public website / hosting:
   no go yet" (as of 2026-11-08). This branch makes hosting *possible*; it
   deploys nothing. AI on a hosted copy stays off until `VIBECUT_HOSTED_AI=1`
   is set in the host's secrets, and then runs under hard caps.
2. Which key pays. The only AI key is the $25 course key, meant for
   coursework. The caps default to $0.50 a person and $5 in all.

Everything below is one switch: **`VIBECUT_HOSTED=1`**. Without it the app
is the one-person local app it was, byte for byte in behaviour: every
hosted check is behind `hosted.on()`.

---

## 1. Audit: what stood in the way

### 1.1 One user, by construction

`web/backend/app.py` (about 6,100 lines, about 200 endpoints) keeps **one
open project in the process**: `PROJECT`, `CLIPS`, `SESSION`, `WORKFLOW`,
`PLAN`, `LOCK`, `SONGS`, `MAKE`, `REDRESS`, `PREFS`, `MIXES`, and the job
tables in `indexer.JOBS`, `make.JOBS`, `export.JOBS`, `reference`, `vibes`,
`shipcheck.CHECKS`. Around it, a creator's own files live under one cache
folder: projects, habits, defaults, caption memory, My resources, recipes,
vibes, the taste layer, the AI switch, preferences, the YouTube channel.

Put on a server as it was, every visitor would share one project, one undo
log, one set of habits and one export folder. There was no identity at all:
`resources.who()` treated "a browser on this computer" as signed in.

### 1.2 macOS-only pieces

All of these already check `sys.platform == "darwin"` and report why they
can't run elsewhere; none is faked on Linux.

| Piece | Where | On Linux |
| --- | --- | --- |
| Vision (labels, faces, embeddings, OCR) | `vision.py` + `vision/vibevision.swift`, `vibebody.swift` | "not on macOS": colour fallback for look-alikes; no labels, faces or bodies |
| Sound classifier (voice / music / laughter) | `sound.py` + `sound/vibesound.swift` | the level-based speech mask (`signals`), as before sound.py existed |
| Speech-to-text | `speech.py` + `speech/vibespeech.swift` | subtitles, talking-head mode, heard voiceover lines: refused with the reason; typing still works |
| Places and venues | `places.py` + `place/vibeplace.swift` | no place names; lines fall back to the time of day |
| Caption helper for Remix | `remix.py:499` (AppKit, built with `swiftc`) | the reference-reels Remix can't draw its captions and stops with that reason; Make (the main path) doesn't use it |
| HEIC photos | `photos.py` (`sips`) | HEIC refused with the reason; JPEG and PNG work |
| Spotlight search for moved clips | `locate.py` (`mdfind`) | not used: hosted clips are always uploaded |
| Save to Photos, Show in Finder | `app.py` (`osascript`, `open -R`) | **refused in hosted mode** |
| YouTube sign-in | `youtube.py` (Keychain via `security`, a listener on 127.0.0.1) | **refused in hosted mode** |
| `say` | tests only | n/a |
| Hardware decode / encode | `export.py:493,799`, `stable.py:92,172`, `cutgrammar/media.py:345`, `cutgrammar/rendered.py:173` | software decode, `libx264 -preset veryfast` |

What this means for a tester on the hosted copy: the cut is made from the
numpy readings (exposure, motion, sharpness, sound level, cut grammar,
recording time). What needs Vision degrades the way it already did off a
Mac: no labels, so no label-based caption phrases, venue names or
"detail / wide" shot reading; no faces, so crops fall back to detail, then
the middle, and "talk to the lens" isn't told from overheard talk. With AI
on, the AI editor (`editorial.py`, on main since 2026-12-14) still sees
frames of every clip and each clip's picture line; its sound line reads
"not read on this computer" and no words are heard for it, so it cuts
from the picture alone.

### 1.3 Local paths and filesystem assumptions

| What | Where | Hosted |
| --- | --- | --- |
| Cache root `~/.cache/vibecut` (`VIBECUT_CACHE`) | `indexer.py:28` and every module that hangs off `indexer.CACHE` | one per person: `<data>/users/<id>/cache` |
| Exports `~/Movies/VibeCut` (`VIBECUT_EXPORTS`) | `export.py:32,54`, `templates.py:484` | one per person: `<data>/users/<id>/exports` |
| Temp files (`tempfile`) | export, mixer, reverse, stabilise | one per person: `<data>/users/<id>/tmp` as `TMPDIR` |
| Places a moved clip is searched for | `locate.py:40` (`~/Movies` …) | never searched |
| The creator's music folder (a path in `settings.json`) | `musiclib.py` | never read; endpoint refused |
| Fallback for a read-only music folder | `cutgrammar/music.py:113` (`~/.cache/vibecut/music`) | not reached (no folder) |
| Songs VibeCut renders or downloads | `cutgrammar/openverse.py`, `ccmixter.py`, `songpack.py`, `sfxpack.py` | one shared, read-mostly folder `<data>/shared` (`VIBECUT_SHARED_CACHE`): licence-clean songs, nobody's own data |

### 1.4 Localhost

- `python -m web.backend` bound `127.0.0.1:8765`. Hosted: `0.0.0.0` on
  `PORT`, else `VIBECUT_PORT`, else 8080.
- The Vite dev proxy to `127.0.0.1:8765` is for development only; a hosted
  copy serves the built `web/frontend/dist` itself. The frontend already
  calls relative `/api/...` URLs, so nothing in it names a host.
- `resources.py`'s "a browser on this computer is signed in" rule: on a
  hosted copy everyone who got past the invite is signed in as themself.
- YouTube's OAuth answer comes back to a listener on 127.0.0.1: only ever
  the creator's own Mac. Refused when hosted (`/api/youtube` still answers
  "not set up" so the Share box reads right).

### 1.5 Keys

`web/.env` was read by `llm.py` (which loaded every key in it into the
process), `oai.py`, `cloud.py` and `youtube.py`. On a hosted copy no file
is read for keys (`hosted.env_files_ok()`): they come from the environment
(Replit Secrets) only.

### 1.6 Endpoints that took a server path or a link from the client

`/api/import {paths, folder}`, `/api/locate`, `/api/music/folder`,
`/api/voiceover {path}`, `/api/templates/learn {source}`,
`/api/references {source}`, `/api/remix {refs}`, `/api/vibes {links}`,
`/api/music/trend {source}`, `/api/polish/open {path}` and a recipe's
`font_file`, and the board op `add_audio {path}` through `/api/ops` or the
chat. On a creator's Mac these are the point (her files, her folder). On a
server each one is "read any file the server can read" or "make the server
fetch any address".

### 1.7 Memory and time

- `/api/upload` already streamed to disk; it had no size limit, no count
  limit, trusted the file's name and handed whatever arrived to ffmpeg.
- No ffmpeg run had a time limit; no job had a deadline.
- Nothing was ever deleted: uploads, indexes, exports, temp folders.
- AI spending was limited only by the creator seeing the price first.

---

## 2. Design

### 2.1 A worker process per person (`gateway.py`)

Threading an owner through 200 endpoints and thirty modules of
process-level state would have touched the editing code everywhere and
left ownership as a check any endpoint could forget. Instead:

```
browser ── https ──► gateway (Starlette, 0.0.0.0:$PORT)
                       │  invite code → signed cookie → who you are
                       │  one worker per person, started on first request
                       ▼
          worker = the app itself (python -m web.backend --worker)
          own VIBECUT_CACHE / VIBECUT_EXPORTS / TMPDIR under <data>/users/<id>/
          listening on a private Unix socket only the gateway talks to
```

- **Identity** is an invite code from the host's secrets
  (`VIBECUT_INVITE_CODES`, personal: the code *is* the account, the same
  person on any device; `VIBECUT_SHARED_CODES`: a code many people may
  have, each browser a new person). No third-party sign-up. The browser
  holds one cookie, `vc_session = <id>.<expiry>.<HMAC>` signed with
  `VIBECUT_SECRET`: HttpOnly, SameSite=Lax, Secure behind https. Removing
  a personal code from the secret signs its person out. Wrong codes are
  limited to 8 tries in ten minutes per address.
- **Ownership is structural.** A request goes to the caller's own worker
  and to no other. Another person's project, clip, export or job id isn't
  refused by a check: it does not exist in the process that answers.
- **Nothing mutable is shared** except two files written under a lock: the
  spend ledger and the shared song cache.
- **Workers come and go**: at most `VIBECUT_MAX_WORKERS` (6) at once; one
  that has been idle `VIBECUT_IDLE_MIN` (20) minutes with nothing running
  is stopped (`/api/_worker/busy`); a worker reopens the open project, so
  stopping loses nothing. When all are busy a newcomer is told the beta is
  full (503, Retry-After), never handed someone else's.
- **The pass-through** speaks HTTP/1.1 to the worker's socket itself, both
  ways as a stream, with no new dependency: an upload goes browser → disk
  without sitting in memory, a download the same. It strips the session
  cookie and every forwarded-for header before the worker sees a request,
  adds the worker's own token, caps bodies as they stream (64 MB; clips
  have their own cap), refuses a change that comes from another site's page
  (Origin / Sec-Fetch-Site), and rewrites `Cache-Control: public` to
  `private` so no shared cache keeps a person's pictures.

### 2.2 What a worker does differently (`hosted.py`)

- **`Firewall`** (ASGI, before any handler): the request must carry the
  gateway's token; no `..` or control characters in the address; the
  desktop-only endpoints are refused with a sentence saying why; the query
  and the JSON body are walked and **any string that names a file or folder
  on the server outside the person's own roots is refused**, wherever it
  sits, as is any `file:` / `concat:` / `pipe:` … address. Keys that carry
  sources (`path`, `paths`, `source`, `refs`, `links`, `font_file` …) must
  hold one of the person's own files or a link the link rule allows.
- Behind that, each handler that takes a path checks again
  (`hosted.own` / `hosted.source`): `/api/import`, `/api/voiceover`,
  `/api/templates/learn`, `/api/references`, `/api/remix`, `/api/vibes`,
  `/api/music/trend`, `/api/polish/open`, a recipe's font file, and the
  `add_audio` op inside `board.py` itself, so the chat's ops and a replayed
  log meet it too. Paths are compared after symlinks and `..` are resolved.
- **Links** (yt-dlp) are off unless `VIBECUT_LINKS=1`; switched on, a link
  is http(s) only and never resolves to a loopback, private, link-local or
  reserved address (another worker, a metadata service).
- **Uploads** are sniffed by their first bytes before ffmpeg opens them:
  ffmpeg picks a demuxer by content, so a playlist named `clip.mp4` would
  make it read other files. Only real ISO media, JPEG, PNG, WebM and audio
  pass. Names are reduced to a bare name. Limits: 500 MB a clip, 120 files
  and 5 GB a person (all env).
- **`/api/upload/chunk`**: the hosted page sends a clip in 8 MB pieces
  (resumable; a piece out of order is answered with where the file stands),
  because a proxy in front may cap one request (see 4).
- **Every ffmpeg / ffprobe / yt-dlp child is bounded**: `watch_children`
  wraps `subprocess.Popen` once, so no call site can forget; a run past
  `VIBECUT_FFMPEG_TIMEOUT_S` (900) is killed. An export stops with an error
  past `VIBECUT_JOB_TIMEOUT_S` (1800).
- **Cleanup**: a person's temp folder is swept hourly; uploads no project
  uses are deleted after a day; a person's whole folder is deleted
  `VIBECUT_KEEP_DAYS` (14) after they were last seen, and the invite form
  says so.

### 2.3 AI, keys and money (`budget.py`, `oai.py`)

- Keys come from the environment only, are never written to a file, never
  sent to the browser and never logged. The gateway hands a worker **no**
  environment variable whose name looks like a secret (KEY, SECRET, TOKEN,
  PASSWORD, CODES …), and adds back `OPENAI_API_KEY` only when the owner
  set `VIBECUT_HOSTED_AI=1`. The Claude key never reaches a worker, so the
  automatic Claude calls (best moment, remix judge, phrases) are off.
- **Two hard caps, held before a call.** `oai.ask_json` is the one place a
  request leaves for OpenAI (story plan, self-check, chat, the Director's
  readings). Before it posts, the most that request could cost (its whole
  prompt uncached, every token it may write) is set aside against the
  person's ledger (`VIBECUT_AI_USER_USD`, $0.50) and everyone's
  (`VIBECUT_AI_TOTAL_USD`, $5.00) under a file lock. No room: the model is
  never asked, and the person is told which limit it was. Afterwards the
  hold is replaced by what the reply's usage says it cost, also when the
  answer failed. The app's own rule stays on top: the AI switch, and every
  edit and message shows its price first.
- **What one AI edit can hold.** The AI editor's call may write up to
  16,000 tokens, so at the listed price it sets aside about $0.18–0.25
  before it is sent (and settles to what it really cost, a few cents to
  about $0.10), and the look at the finished cut about $0.13 more. With
  the default $0.50 a person that is roughly three AI edits and some chat
  messages each; an edit whose hold doesn't fit what the person has left
  is refused before the model is asked. With AI on, frames of the person's
  clips (up to 150, small) go to OpenAI; the price line says so before
  Make.
- **No silent substitute.** On the creator's Mac a failed AI plan falls
  back to the rules' edit and says so. On a hosted copy the person asked
  for the AI's edit at a price they saw, so a failed plan **fails the
  Make** (`make.AIPlanFailed`, `job.ai_failed`): nothing lands, the message
  says "Try again, or make it without AI", and the try is recorded on the
  video as failed. A Make sent with its AI price when AI can't answer is
  refused (409) rather than quietly made by the rules. A failed chat
  message was already an error (502).
- **Whether a real model answered is on the record.** Every usage carries
  `endpoint` and `live` (true only when api.openai.com answered and no
  stand-in was used); they ride on the project's `make` / `chat` / `check`
  events and `GET /api/ai/log` lists them with model, tokens, cost and
  failure. `OPENAI_BASE_URL` points the calls elsewhere for tests; such
  answers read `live: false`.

### 2.4 The page

`capabilities.hosted` and `capabilities.limits` tell the frontend. Hosted:
Home says where the clips go ("uploaded to this beta's server … only you
can open them") and the limits, offers **Try it with sample clips**
(`POST /api/sample`: seven clips drawn by ffmpeg, nobody's footage, copied
into the person's own uploads; never started by itself), has Sign out; the
music-folder controls are hidden; uploads go in pieces; a 401 from the API
reloads to the invite form.

### 2.5 Environment

| Variable | Default | What |
| --- | --- | --- |
| `VIBECUT_HOSTED` | off | `1` = hosted mode |
| `VIBECUT_SECRET` | none, **required** | 16+ random characters; signs sessions |
| `VIBECUT_INVITE_CODES` | none | personal codes, comma separated, `label:code` allowed, 6+ characters |
| `VIBECUT_SHARED_CODES` | none | codes many people may share |
| `PORT` / `VIBECUT_PORT` / `VIBECUT_HOST` | 8080 / `0.0.0.0` | where it listens |
| `VIBECUT_DATA` | `<repo>/.data` | everyone's storage |
| `VIBECUT_HOSTED_AI` | off | `1` = AI may be used (owner's decision) |
| `OPENAI_API_KEY` | none | the key that pays, as a secret |
| `VIBECUT_AI_USER_USD` / `VIBECUT_AI_TOTAL_USD` | 0.50 / 5.00 | spend caps |
| `VIBECUT_UPLOAD_MB` / `VIBECUT_UPLOAD_FILES` / `VIBECUT_USER_GB` | 500 / 120 / 5 | upload limits |
| `VIBECUT_BODY_MB` | 64 | any other request body |
| `VIBECUT_FFMPEG_TIMEOUT_S` / `VIBECUT_JOB_TIMEOUT_S` | 900 / 1800 | time limits |
| `VIBECUT_MAX_WORKERS` / `VIBECUT_IDLE_MIN` / `VIBECUT_WORKER_START_S` | 6 / 20 / 120 | people at once |
| `VIBECUT_INDEX_WORKERS` | 2 | index processes per person |
| `VIBECUT_KEEP_DAYS` / `VIBECUT_SESSION_DAYS` | 14 / 14 | data and session lifetime |
| `VIBECUT_LINKS` | off | `1` = people may paste links for the server to fetch |

### 2.6 ffmpeg

Needed: libx264, aac, and the filters `scale`, `crop`, `fade`, `xfade`
(with custom expressions), `gblur`, `zoompan`, `loudnorm`, `ebur128`,
`lut3d`, `lutrgb`, `colorchannelmixer`, `rgbashift`, `noise`, `hue`,
`blend`, `curves`, `eq`, `unsharp`, `vignette`, `atempo`, `reverse`,
`aresample`, `pan`, and the `lavfi` sources `gradients`, `color`, `sine`
for the sample clips. **`drawtext` is not required** anywhere (captions
are drawn by the browser and sent as PNG frames; `selfcheck.py` draws its
numbers in numpy), nor libass. **vid.stab is optional**: `stable.py`
detects it and otherwise steadies in numpy. `replit.nix` asks for
`ffmpeg-full`; Debian's `ffmpeg` (the Dockerfile) has all of the above.

---

## 3. Tests

- `tests/test_hosted.py` (in one process, no network): what an upload
  really is, names, whose a path is (inside, outside, through a symlink,
  through `..`), the firewall, links, the spend caps (held before a call,
  settled after, a person's and everyone's), the session cookie, the
  worker's token, upload size / count / quota, an upload in pieces, every
  path-taking endpoint, the desktop-only endpoints, the ffmpeg time limit,
  the sweep. Each refusal sits beside the same request that should pass.
- `tests/test_hosted_gateway.py` (the real server on a local port, HTTP
  only): two people. One uploads → analyze → AI edit → chat revision →
  preview → export → download; the other takes the sample clips and an
  edit by the rules; then every id the first produced is asked for with the
  second's session and isn't there. OpenAI is played by a stand-in server,
  and the test prints that no real model was invoked. It makes the model
  fail and asserts the Make and the message fail, with a retry, and that
  nothing lands. `--live --spend-ok` asks the real model instead (about
  $0.15 for the edit, its check and one chat message on the seven sample
  clips; never more than the $0.50 cap): **the owner's yes first**.

Run on 2026-12-14: both pass on the Mac, and both pass **on Linux** inside
the image the Dockerfile builds (Debian, aarch64, Python 3.12, ffmpeg 7.1:
upload → analyze → AI edit → chat → preview → export → download, 203
checks). Not run on x86_64 or on Replit itself. No real model was called
at any point. To repeat the Linux run:

    docker build -t vibecut-hosted .
    docker run --rm vibecut-hosted sh -c "pip install -q httpx && \
      python tests/test_hosted.py && python tests/test_hosted_gateway.py"

(`httpx` is only the in-process test client's dependency; the app doesn't
need it.)

---

## 4. What is not solved (read before inviting anyone)

1. **Replit's published filesystem is not durable.** Their docs say it
   resets on every publish. Projects, uploads and exports under
   `VIBECUT_DATA` are lost on a redeploy (whether a plain restart keeps
   them is not documented). For a short beta that may be acceptable if
   testers are told; otherwise `VIBECUT_DATA` must sit on storage that
   lasts (Replit App Storage is an object store, not a folder, so that is
   real work: not done).
2. **A request-size limit in front of the app.** Replit documents a 32 MiB
   limit for Autoscale; whether it applies to a Reserved VM is not
   confirmed. Uploads are safe either way (8 MB pieces). **A download of an
   export larger than that limit is untested**; if it is capped, downloads
   need range requests or a lower export bitrate.
3. **All workers run as one OS user.** Isolation is the gateway plus the
   firewall plus per-person folders, not the kernel. A bug that let one
   worker read an arbitrary path would reach other people's folders. The
   firewall, the handler checks, the sniffing and the tests are the
   defence; containers per person would be the stronger one.
4. **Capacity.** One Python process (about 150–250 MB) plus ffmpeg per
   active person. Exports run in software (libx264): several times slower
   than on a Mac. There is no queue across people: six people exporting at
   once on 2 vCPUs will each wait a long time. Sized for a handful of
   testers, on the 2 vCPU / 8 GB VM or larger.
5. **Linux reads less than the Mac** (1.2): no Vision, no sound classifier,
   no speech, no place names. The edit is made, but it is the plainer one.
   Putting those readings on Linux (open models) is its own project.
6. **Not time-limited end to end:** a Make job has no deadline of its own
   beyond each ffmpeg run and the model's 180 s timeout.
7. **A hold can be stranded.** If a worker is killed during a model call
   its hold stays on the ledgers. That errs toward refusing AI, never
   toward overspending; deleting `held` in `<data>/spend.json` clears it.
8. **Wording.** Some messages still say "on this Mac" in hosted mode
   (where they describe what needs macOS that is true; elsewhere it reads
   oddly). The landing copy and the profile page are unchanged.
9. **An export's record includes its path on the server** (the person's
   own folder). Harmless, but it shows the folder layout.
10. Found on the way, not fixed (not part of this work): `storyboard.build`
    raises on a shoot whose every clip the rough cut left out (a 500 from
    `/api/make` instead of "nothing usable").

---

## 5. Deploying on Replit (the owner's steps)

Nothing here was done: no account, no deploy, no public link.

1. Import the repo into Replit from GitHub, branch `claude/hosted-beta`
   (or `main` once merged). `.replit` and `replit.nix` are in the repo.
2. In **Secrets** (and check they are listed under the deployment's own
   secrets when publishing; Replit's docs disagree on whether workspace
   secrets carry over):
   - `VIBECUT_SECRET` = 32+ random characters
   - `VIBECUT_INVITE_CODES` = e.g. `sam:river-otter-4821,li:paper-kite-7730`
   - only if AI is to be on: `VIBECUT_HOSTED_AI=1`, `OPENAI_API_KEY`, and
     the caps `VIBECUT_AI_USER_USD`, `VIBECUT_AI_TOTAL_USD`
3. **Publish → Reserved VM**, 2 vCPU / 8 GB or larger. Build and run
   commands come from `.replit`:
   - build: `pip install -r requirements.txt && cd web/frontend && npm ci && npm run build`
   - run: `VIBECUT_HOSTED=1 PORT=8080 python -m web.backend`
   `.replit` asks for the `nodejs-22` module (what the Docker run used;
   Vite 8 wants 20.19+ or 22.12+). If Replit doesn't offer that name, pick
   the newest Node module it lists and put its name there.
4. Leave the deployment's own access setting Public (the app's invite form
   is the gate) or, stricter, set it to private / invite only.
5. Open the URL: the invite form. Enter a code. `/healthz` answers `ok`.
6. In the Shell, once: `ffmpeg -hide_banner -filters | grep -E "xfade|loudnorm|lut3d|zoompan|vidstab"`
   (vid.stab missing is fine).

To run the same thing anywhere else: `docker build -t vibecut-hosted . &&
docker run --rm -p 8080:8080 -v vibecut-data:/data -e VIBECUT_SECRET=… -e
VIBECUT_INVITE_CODES=… vibecut-hosted`.
