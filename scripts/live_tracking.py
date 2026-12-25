"""Run the TrackSync API with live MLflow analysis tracking (specs/116, 120).

Local opt-in by default; ``--dev`` serves with the Dev image CMD options.
"""

import argparse
import os
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--dev", action="store_true", help="serve like deploy/backend.Dockerfile CMD")
    args = parser.parse_args(argv)
    if args.dev and (args.host is not None or args.port is not None):
        parser.error("--dev serves with the Dev image options; drop --host and --port")
    if args.dev and not os.environ.get("SETLISTER_GIT_SHA"):
        parser.error("Dev live tracking needs SETLISTER_GIT_SHA (the release commit)")

    import uvicorn

    from setlister.api.main import app
    from setlister.pipeline.live_tracking import install_live_tracking
    from setlister.tracking.lifecycle import TrackingRuntime

    def runtime() -> TrackingRuntime | None:
        value = getattr(app.state, "tracking", None)
        return value if isinstance(value, TrackingRuntime) else None

    if not install_live_tracking(os.environ, runtime=runtime):
        parser.error("live tracking needs a valid SETLISTER_TRACKING_URI configuration")
    if args.dev:
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            workers=1,
            root_path="/api",
            proxy_headers=True,
            forwarded_allow_ips="*",
            access_log=False,
        )
    else:
        uvicorn.run(
            app,
            host="127.0.0.1" if args.host is None else args.host,
            port=8000 if args.port is None else args.port,
            workers=1,
        )


if __name__ == "__main__":
    main()
