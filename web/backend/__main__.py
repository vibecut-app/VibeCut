"""python -m web.backend

On the creator's own computer: the app on 127.0.0.1 (VIBECUT_PORT, 8765).

With VIBECUT_HOSTED=1: the hosted beta's front door (gateway.py) on
0.0.0.0, on PORT (what a host hands out) or VIBECUT_PORT, 8080 by default.
It starts one copy of the app per signed-in person, each as
`python -m web.backend --worker` on a private Unix socket; nobody runs
`--worker` by hand.
"""

import os
import sys

import uvicorn

if __name__ == "__main__":
    hosted = os.environ.get("VIBECUT_HOSTED") == "1"
    if "--worker" in sys.argv:
        sock = os.environ.get("VIBECUT_WORKER_SOCK")
        if not sock:
            raise SystemExit("--worker is started by the gateway (it needs VIBECUT_WORKER_SOCK)")
        uvicorn.run("web.backend.app:app", uds=sock, log_level="warning")
    elif hosted:
        port = int(os.environ.get("PORT") or os.environ.get("VIBECUT_PORT") or 8080)
        uvicorn.run("web.backend.gateway:app", host=os.environ.get("VIBECUT_HOST", "0.0.0.0"), port=port,
                    log_level="warning", proxy_headers=True, forwarded_allow_ips="*", timeout_keep_alive=30)
    else:
        uvicorn.run("web.backend.app:app", host="127.0.0.1",
                    port=int(os.environ.get("VIBECUT_PORT", 8765)), log_level="warning")
