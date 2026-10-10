"""
Mints a login session for the Playwright e2e run without going through Google.

CLI only: nothing in `setlister.api.main` or the routers may import this module, and it
refuses to run unless `SETLISTER_E2E=1` (specs/007, R5). Usage:

    SETLISTER_E2E=1 SETLISTER_DATABASE_URL=sqlite:///data/e2e.db SETLISTER_JWT_SECRET=... \\
        uv run python -m setlister.api.e2e_session
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.auth import issue_session_token
from setlister.db.database import Base, make_engine
from setlister.db.models import UserRecord

E2E_GOOGLE_SUB = "e2e-user"
E2E_EMAIL = "e2e@example.com"
REQUIRED_ENV = ("SETLISTER_DATABASE_URL", "SETLISTER_JWT_SECRET")


def seed_e2e_user(db: Session) -> UserRecord:
    user = db.scalar(select(UserRecord).where(UserRecord.google_sub == E2E_GOOGLE_SUB))
    if user is None:
        user = UserRecord(google_sub=E2E_GOOGLE_SUB, email=E2E_EMAIL)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def main() -> int:
    if os.environ.get("SETLISTER_E2E") != "1":
        print("refusing to mint a session: set SETLISTER_E2E=1 (e2e runs only)", file=sys.stderr)
        return 1

    # No fallbacks: `make_engine` would otherwise use the dev DB and `issue_session_token` the dev secret.
    missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
    if missing:
        print(f"refusing to mint a session: {', '.join(missing)} must be set explicitly", file=sys.stderr)
        return 1

    engine = make_engine(os.environ["SETLISTER_DATABASE_URL"])
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        print(issue_session_token(seed_e2e_user(db).id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
