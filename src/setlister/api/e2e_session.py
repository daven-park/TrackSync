"""
Mints a login session for the Playwright e2e run without going through Google.

CLI only: nothing in `setlister.api.main` or the routers may import this module, and it
refuses to run unless `SETLISTER_E2E=1` (specs/007, R5). Usage:

    SETLISTER_E2E=1 SETLISTER_DATABASE_URL=sqlite:///data/e2e.db SETLISTER_JWT_SECRET=... \\
        uv run python -m setlister.api.e2e_session
"""

from __future__ import annotations

import sys


def main() -> int:
    print("refusing to mint a session: set SETLISTER_E2E=1 (e2e runs only)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
