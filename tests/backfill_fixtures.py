from analysis_snapshot_fixtures import (
    CREATED as CREATED,
)
from analysis_snapshot_fixtures import (
    SECRET as SECRET,
)
from analysis_snapshot_fixtures import (
    UPDATED as UPDATED,
)
from analysis_snapshot_fixtures import (
    add_source as add_source,
)
from analysis_snapshot_fixtures import (
    backfill_facts as backfill_facts,
)
from analysis_snapshot_fixtures import (
    live_facts as live_facts,
)
from analysis_snapshot_fixtures import (
    memory_db as memory_db,
)
from analysis_snapshot_fixtures import (
    seed_s1 as seed_s1,
)
from analysis_snapshot_fixtures import (
    seed_s2 as seed_s2,
)
from analysis_snapshot_fixtures import (
    upload_live_facts as upload_live_facts,
)
from sqlalchemy.orm import Session
from tracking_artifact_fixtures import BACKFILL_KEY as BACKFILL_KEY
from tracking_artifact_fixtures import LIVE_KEY as LIVE_KEY
from tracking_artifact_fixtures import UPLOAD_KEY as UPLOAD_KEY
from tracking_payload_fixtures import T0 as T0

from setlister.db.models import SourceStatus

SALT = "SYNTHETIC-SALT-" + "x" * 32
REGISTERED_MS = T0 + 2592000000


def seed_s0(session: Session, user_id: int) -> int:
    sid = add_source(session, user_id, SourceStatus.DONE, None, None)
    session.commit()
    return sid
