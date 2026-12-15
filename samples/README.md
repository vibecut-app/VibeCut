# Sample footage

What "Try with sample footage" opens. The runtime is `web/backend/sample.py`
(a template made once by the real pipeline, a copy of its own for every
visitor); this folder is the footage side: which clips, from where, by whom,
under what licence, and how they get onto the machine that serves the app.

**No footage, still or contact sheet is in the repo.** `manifest.json` is
text only.

## On the serving machine

```
python samples/footage.py check      # the manifest against the licence rules; downloads nothing
python samples/footage.py build      # download each original, verify its sha256, cut + convert to .mp4
python -m web.backend.sample prepare # index the first set and make its first cut, rules only, no AI spend
python samples/footage.py credits    # the credit lines the licences ask for
```

Files land in `$VIBECUT_SAMPLE_DIR/<set>/`, else `$VIBECUT_CACHE/samples/<set>/`,
with a `manifest.json` beside them that carries each built file's sha256
(sample.py reads that one first and refuses a file that doesn't match).
A hosted copy should build once into a shared read-only `VIBECUT_SAMPLE_DIR`
and run `prepare` per storage root, since the index and the template are
keyed to where the files are. About 310 MB of originals, 150 MB built.

The originals are WebM / Ogg, which VibeCut does not read; that is the only
reason there is a build step. Each clip is cut to the seconds the set uses,
written as H.264 at most 1920 on its long side, and stamped with a time of
day (`filmed`) so the set reads as one day with stops. The times are ours,
not the creators': the clips were filmed on different days in different
places. Nothing carries a made-up location.

## The licence rule

A clip ships only if its own licence plainly allows handing the raw file on,
commercially, changed or not: **CC0, public domain, CC BY 2.0 / 3.0 / 4.0**
(with the credit). Each file's licence was read from its own page on
Wikimedia Commons on the download date, not from a category. Out:
share-alike, non-commercial, no-derivatives, any file whose Commons licence
review is still pending, and footage taken directly from Pexels, Pixabay or
Mixkit: their licences allow use inside a project but not handing out the
clips themselves, which is what an editable sample does. (Clips those sites
released under CC0 before they changed terms, and which Commons reviewed at
the time, are CC0 for good; one such clip is used.)

A licence covers copyright only. Clips with a named or closely framed person,
with a trademark as the subject, or with music the uploader may not own were
left out for that reason; passers-by in public places remain in a few.

## The sets

| Set | Clips | Source seconds | Upright | State |
| --- | --- | --- | --- | --- |
| `day-in-my-life` ("A day out") | 17 | 154 | 5 | ships |
| `nyc-weekend` | 11 | 111 | 2 | ships; Home offers only the first set unless `VIBECUT_SAMPLE_SET=nyc-weekend` |
| `before-the-show` | 0 | | | **not shipped**, see below |

Each set's `story` and `missing` fields in the manifest say what it shows
and what the brief asked for that it lacks.

## Footage still needed (said plainly)

Open-licence archives hold almost no phone-shot, creator-style footage of one
person's day. What was found is real and coherent enough to cut, but:

- **A day out** is not the college student's day that was asked for: no
  getting ready, no classroom, no friends on camera, no walk onto a campus,
  and the clips come from several people and places (nine are one creator's
  phone clips from California). Only 5 of 17 are upright.
- **NYC weekend** is all New York but mostly subway: no coffee shop,
  shopping, friends or food; the golden-hour clip found is still under
  licence review and the night clip is 480p, so both are out.
- **Before the show** found six usable clips against a minimum of eight, and
  those carry orchestral or commercial music, named performers and a
  model's close-up under a personality-rights notice. Not shippable.

The fix for all three is the same: **footage the team films or owns**
(licence `Team-owned`). Put the files in the set's folder, add them to the
manifest with `"licence": "Team-owned"`, a `source` saying who filmed it and
that they agreed, and `filmed` times; a file that is already .mp4 / .mov can
skip the build (give it `sha256` and no `origin_url`, and list it in the
local manifest). A real student's day, 10–18 upright phone clips of 5–15 s,
would replace set one outright.
