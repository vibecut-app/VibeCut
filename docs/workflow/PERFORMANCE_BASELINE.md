# Performance baseline

Cloud container (shared CPU), Linux, AI off; not her Mac. Treat as
relative numbers.

| Step | Clips | Time |
| --- | --- | --- |
| Upload + read | 1 short | 4.3 s |
| Upload + read | 8 wide | 7.2 s |
| Upload + read | 60 drawn | 20.9 s |
| First cut (Make) | 1 | 62 s (mostly the music search timing out: no catalogue network here) |
| First cut (Make) | 8 | 12.3 s |
| First cut (Make) | 60 | 41.2 s (43 shots) |
| Export | 8 (26.6 s video) | 35.5 s |

Earlier, on her Mac: `design/eval/perf/` and the "Speed: work done once"
section of CLAUDE.md. Nothing in this sprint changed speed.
