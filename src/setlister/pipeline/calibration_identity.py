"""Exact frozen-provider mappings supplement declarations without rewriting listening labels."""

import re
import unicodedata
from collections.abc import Sequence

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.blind_pilot import ResolvedIdentity, ResolvedKind, resolve_identity
from setlister.pipeline.label_review import ReviewSpan
from setlister.pipeline.review_search import ReviewSearchAlias


def resolve_calibration_identity(
    span: ReviewSpan, catalog: Sequence[CatalogEntry], aliases: Sequence[ReviewSearchAlias]
) -> ResolvedIdentity:
    if any(alias.song_id not in {song.song_id for song in catalog} for alias in aliases):
        raise ValueError("provider alias points outside the frozen catalog")
    original = resolve_identity(span, catalog)
    if original.kind != ResolvedKind.UNKNOWN:
        return original

    def normalized(text: str) -> str:
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())

    candidates = sorted(
        {
            alias.song_id
            for alias in aliases
            if normalized(alias.title) == normalized(span.title)
            and normalized(alias.artist) == normalized(span.artist)
        }
    )
    if not candidates:
        return original
    unique = len(candidates) == 1
    return ResolvedIdentity(
        kind=ResolvedKind.KNOWN if unique else ResolvedKind.AMBIGUOUS,
        song_id=candidates[0] if unique else None,
        candidates=candidates,
        source_target=span.target,
        evidence="unique_exact_frozen_provider_title_artist"
        if unique
        else "multiple_exact_provider_identities",
    )
