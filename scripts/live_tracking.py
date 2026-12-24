"""Run the TrackSync API with live MLflow analysis tracking (specs/116). Local opt-in; Dev waits for C4."""

import argparse
import os
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    import uvicorn

    from setlister.api.main import app
    from setlister.pipeline.live_tracking import install_live_tracking
    from setlister.tracking.lifecycle import TrackingRuntime

    def runtime() -> TrackingRuntime | None:
        value = getattr(app.state, "tracking", None)
        return value if isinstance(value, TrackingRuntime) else None

    if not install_live_tracking(os.environ, runtime=runtime):
        parser.error("live tracking needs a valid SETLISTER_TRACKING_URI configuration")
    uvicorn.run(app, host=args.host, port=args.port, workers=1)


if __name__ == "__main__":
    main()
