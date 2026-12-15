"""Finding reference candidates through the YouTube Data API v3. Official API only.

What the platform's rules ask of this module, and where it does it
(YouTube API Services Developer Policies, read 2026-12-14):

  III.E.4.d  API data kept without the owner's authorization is refreshed or
             deleted within 30 days.  -> every candidate carries `fetched_at`;
             `refresh()` re-reads it through videos.list and drops what is
             gone; `purge()` deletes what is older than `store_days`.
             Candidates live in the research folder, never in the repo.
  III.E.4.h  No new or derived metrics from API data.  -> the platform's
             numbers are stored as returned, under `platform`, and nothing
             here or anywhere in the engine computes from them: no ratios,
             scores, ranks or tiers. Our own creative assessment
             (rubric.py) never reads them and is labelled as ours.
  III.E.2    No aggregating API data across channels.  -> none is made.
  III.E.1.a  No copies of YouTube audiovisual content.  -> nothing is
             downloaded here or by the analysis provider.
  III.F.2    Say YouTube is the source.  -> each candidate keeps
             `source: "YouTube Data API"` and its watch link; the CLI prints
             both whenever it lists candidates.

A high view count is how the platform orders one of the searches. It is
never read as "well edited": `found_by` records which ordering surfaced a
video and nothing else follows from it.

Quota (default project): search.list has its own allowance of 100 calls a
day; videos.list costs 1 unit of the 10,000 shared. `Quota` counts both
and stops before the allowance, not after.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

from . import config
from .categories import CATEGORIES

SOURCE = "YouTube Data API"
ISO_DUR = re.compile(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")
ORDERS = ("date", "rating", "viewCount", "relevance", "title")
DURATIONS = ("any", "short", "medium", "long")


class YouTubeError(Exception):
    pass


class QuotaSpent(YouTubeError):
    pass


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def http_get(url: str, headers: dict, timeout: float = 30.0) -> dict:
    """One GET. The key travels in a header, so it is never in a URL that could be logged."""
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode())["error"]["message"]
        except Exception:
            msg = e.reason
        raise YouTubeError(f"YouTube API {e.code}: {msg}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise YouTubeError(f"YouTube API unreachable: {e}") from None


class Quota:
    """Today's calls, kept on disk so two runs on one day share the allowance."""

    def __init__(self, cfg: dict):
        self.cfg = cfg["youtube"]
        self.path = config.data_dir(cfg) / "youtube-quota.json"
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 8 * 3600))  # resets at midnight Pacific
        saved = config.read_json(self.path, {})
        self.state = saved if saved.get("day") == day else {"day": day, "searches": 0, "units": 0}

    def take(self, searches: int = 0, units: int = 0) -> None:
        if self.state["searches"] + searches > self.cfg["searches_per_day"]:
            raise QuotaSpent(f"today's {self.cfg['searches_per_day']} searches are used")
        if self.state["units"] + units > self.cfg["units_per_day"]:
            raise QuotaSpent("today's quota units are used")
        self.state["searches"] += searches
        self.state["units"] += units
        config.write_json(self.path, self.state)


class Client:
    def __init__(self, cfg: dict, api_key: str | None = None, get=http_get):
        self.cfg, self.yt = cfg, cfg["youtube"]
        self.key = api_key or config.key("YOUTUBE_API_KEY")
        self.get, self.quota = get, Quota(cfg)

    def _call(self, path: str, params: dict) -> dict:
        if not self.key:
            raise YouTubeError("no YOUTUBE_API_KEY in the environment")
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return self.get(f"{self.yt['endpoint']}/{path}?{q}", {"X-goog-api-key": self.key, "Accept": "application/json"})

    def search(self, q: str | None = None, order: str = "relevance", duration: str = "any", lang: str | None = None,
               published_after: str | None = None, published_before: str | None = None, channel: str | None = None,
               yt_category: str | None = None, region: str | None = None, n: int | None = None) -> list[str]:
        """Video ids for one search (one call of the 100 a day). Every filter is the platform's own."""
        if order not in ORDERS or duration not in DURATIONS:
            raise ValueError("unknown order or duration")
        self.quota.take(searches=1)
        d = self._call("search", {
            "part": "id", "type": "video", "q": q, "order": order, "videoDuration": duration,
            "relevanceLanguage": lang, "publishedAfter": published_after, "publishedBefore": published_before,
            "channelId": channel, "videoCategoryId": yt_category, "regionCode": region or self.yt.get("region"),
            "safeSearch": "moderate", "maxResults": min(50, n or self.yt["results_per_search"])})
        return [i["id"]["videoId"] for i in d.get("items", []) if i.get("id", {}).get("videoId")]

    def videos(self, ids: list[str]) -> list[dict]:
        """What YouTube says about each video, as returned. Ids it no longer serves are simply absent."""
        out = []
        for k in range(0, len(ids), 50):
            self.quota.take(units=1)
            d = self._call("videos", {"part": "snippet,contentDetails,statistics,status", "id": ",".join(ids[k:k + 50])})
            out += [candidate(i) for i in d.get("items", [])]
        return out


def seconds(iso: str | None) -> float | None:
    m = ISO_DUR.match(iso or "")
    if not m:
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return float(((d * 24 + h) * 60 + mi) * 60 + s)


def candidate(item: dict) -> dict:
    """One videos.list item as a candidate. Platform numbers stay under `platform`, untouched."""
    sn, cd, st, stats = (item.get(k, {}) for k in ("snippet", "contentDetails", "status", "statistics"))
    dur = seconds(cd.get("duration"))
    blocked = None
    if st.get("privacyStatus") not in (None, "public"):
        blocked = "not public"
    elif sn.get("liveBroadcastContent") in ("live", "upcoming"):
        blocked = "a live stream, not an edited video"
    elif st.get("madeForKids"):
        blocked = "made for kids"
    elif not dur:
        blocked = "no duration"
    return {
        "id": "yt:" + item["id"], "video_id": item["id"], "url": "https://www.youtube.com/watch?v=" + item["id"],
        "source": SOURCE, "fetched_at": _now(),
        "title": sn.get("title"), "channel_id": sn.get("channelId"), "channel": sn.get("channelTitle"),
        "published_at": sn.get("publishedAt"), "language": sn.get("defaultAudioLanguage") or sn.get("defaultLanguage"),
        "yt_category": sn.get("categoryId"), "duration_s": dur, "license": st.get("license"),
        "embeddable": st.get("embeddable"), "region_blocked": (cd.get("regionRestriction") or {}).get("blocked"),
        "platform": {"note": "as returned by YouTube; never combined, scored or ranked by VibeCut",
                     "view_count": stats.get("viewCount"), "like_count": stats.get("likeCount"),
                     "comment_count": stats.get("commentCount")},
        "analysable": blocked is None, "not_analysable_because": blocked,
    }


def plan(cfg: dict, categories: list[str] | None = None, topic: str | None = None, creator: str | None = None,
         orders: list[str] | None = None, published_after: str | None = None, published_before: str | None = None,
         duration: str | None = None, lang: str | None = None) -> list[dict]:
    """The searches a discovery run would make, before any is made (so its quota can be shown).

    Per category: its first phrase under each ordering. "date" and
    "relevance" are what surface newer and smaller channels; "viewCount" is
    the platform's own ordering and brings established ones. The recent
    search is bounded to the last `recent_days`; the others are not, so
    older examples come too.
    """
    yt = cfg["youtube"]
    orders = orders or yt["orders"]
    recent = (datetime.now(timezone.utc) - timedelta(days=yt["recent_days"])).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    if topic or creator:
        for o in orders:
            out.append({"category": (categories or [None])[0], "q": topic, "order": o, "duration": duration or "any",
                        "lang": lang, "channel": creator, "published_after": published_after,
                        "published_before": published_before, "yt_category": None})
        return out
    for cid in categories or list(CATEGORIES):
        c = CATEGORIES[cid]
        for k, o in enumerate(orders):
            out.append({"category": cid, "q": c["queries"][k % len(c["queries"])], "order": o,
                        "duration": duration or c["duration"][k % len(c["duration"])], "lang": lang or c["lang"],
                        "channel": None, "yt_category": c.get("yt_category"),
                        "published_after": published_after or (recent if o == "date" else None),
                        "published_before": published_before})
    return out


def discover(client: Client, searches: list[dict], known: set[str] | None = None, log=lambda s: None) -> dict:
    """Run the searches and keep a spread of candidates.

    No video twice (or one already studied: `known`), at most `per_creator`
    from one channel overall and `per_creator_in_category` inside a
    category, and no more than `max_candidates`. Categories are filled in
    turn, one video each per round, so a search that returns fifty can't
    crowd out the rest. A failed search is recorded and the run goes on.
    """
    yt = client.yt
    known = set(known or ())
    found: dict[str, list[dict]] = {}
    failures, seen = [], set()
    for s in searches:
        try:
            ids = client.search(q=s["q"], order=s["order"], duration=s["duration"], lang=s["lang"],
                                published_after=s["published_after"], published_before=s["published_before"],
                                channel=s["channel"], yt_category=s["yt_category"])
        except QuotaSpent as e:
            failures.append({"search": s, "reason": str(e)})
            log(f"stopped: {e}")
            break
        except YouTubeError as e:
            failures.append({"search": s, "reason": str(e)})
            log(f"search failed ({s['q']!r}, {s['order']}): {e}")
            continue
        fresh = [i for i in ids if "yt:" + i not in known and i not in seen]
        seen.update(fresh)
        try:
            rows = client.videos(fresh) if fresh else []
        except YouTubeError as e:
            failures.append({"search": s, "reason": str(e)})
            continue
        for r in rows:
            r.update(category=s["category"], found_by={"query": s["q"], "order": s["order"], "duration": s["duration"]})
            found.setdefault(s["category"] or "topic", []).append(r)
        log(f"{s['category'] or 'topic'} · {s['q']!r} by {s['order']}: {len(rows)} new")
    kept, per_ch, per_cat_ch, skipped = [], Counter(), Counter(), Counter()
    queues = {c: [r for r in rows] for c, rows in found.items()}
    while any(queues.values()) and len(kept) < yt["max_candidates"]:
        for c, q in queues.items():
            while q:
                r = q.pop(0)
                ch = r["channel_id"]
                if not r["analysable"]:
                    skipped[r["not_analysable_because"]] += 1
                elif per_ch[ch] >= yt["per_creator"] or per_cat_ch[c, ch] >= yt["per_creator_in_category"]:
                    skipped["too many from one creator"] += 1
                else:
                    per_ch[ch] += 1
                    per_cat_ch[c, ch] += 1
                    kept.append(r)
                    break
            if len(kept) >= yt["max_candidates"]:
                break
    return {"candidates": kept, "skipped": dict(skipped), "failures": failures,
            "quota": dict(client.quota.state), "source": SOURCE}


# ---- the 30-day rule -------------------------------------------------------

def _age_days(row: dict) -> float:
    t = datetime.strptime(row["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() / 86400


class Candidates:
    """The candidate list in the research folder: API data, so it expires."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.path = config.data_dir(cfg) / "candidates.json"
        self.rows: dict[str, dict] = config.read_json(self.path, {"candidates": {}})["candidates"]

    def add(self, rows: list[dict]) -> int:
        new = [r for r in rows if r["id"] not in self.rows]
        self.rows.update({r["id"]: r for r in new})
        return len(new)

    def stale(self) -> list[str]:
        return [k for k, r in self.rows.items() if _age_days(r) >= self.cfg["youtube"]["store_days"]]

    def purge(self) -> int:
        """Delete what has been kept past the allowed days without a refresh."""
        old = self.stale()
        for k in old:
            del self.rows[k]
        return len(old)

    def refresh(self, client: Client, only_stale: bool = False) -> dict:
        """Re-read from YouTube; a video it no longer returns is removed here too."""
        ids = self.stale() if only_stale else list(self.rows)
        fresh = {r["id"]: r for r in client.videos([self.rows[k]["video_id"] for k in ids])}
        gone = [k for k in ids if k not in fresh]
        for k in ids:
            if k in fresh:
                keep = {f: self.rows[k].get(f) for f in ("category", "found_by")}
                self.rows[k] = {**fresh[k], **keep}
            else:
                del self.rows[k]
        return {"refreshed": len(fresh), "removed": gone}

    def save(self) -> None:
        config.write_json(self.path, {"source": SOURCE, "terms": "https://www.youtube.com/t/terms",
                                      "candidates": self.rows})
