"""Adapt recognition stats and runtime reports to tracking facts."""

from setlister.recognition.candidates import RecognitionMode, RecognitionStats
from setlister.recognition.runtime import RuntimeReport
from setlister.tracking.payload import RecognitionFacts, RuntimeFacts


def runtime_facts(report: RuntimeReport) -> RuntimeFacts:
    """Carry a 095 runtime report into 102 facts; the model id is recorded once, from RecognitionStats."""
    return RuntimeFacts.model_validate(report.model_dump(mode="json", exclude={"model"}))


def recognition_facts(
    stats: RecognitionStats,
    runtime: RuntimeReport | None,
    *,
    catalog_sha256: str | None = None,
) -> RecognitionFacts:
    """Carry 093 stats and the 095 report into 102 facts; OFF keeps only the candidate count (093 3절)."""
    runtime_fact = None if runtime is None else runtime_facts(runtime)
    if stats.mode is RecognitionMode.OFF:
        return RecognitionFacts(mode="off", candidates=stats.candidates, runtime=runtime_fact)
    data = stats.model_dump(mode="json")
    return RecognitionFacts.model_validate(
        {**data, "catalog_sha256": catalog_sha256, "runtime": runtime_fact}
    )
