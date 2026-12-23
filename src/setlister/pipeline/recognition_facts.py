"""Adapt recognition stats and runtime reports to tracking facts."""

from setlister.recognition.runtime import RuntimeReport
from setlister.tracking.payload import RuntimeFacts


def runtime_facts(report: RuntimeReport) -> RuntimeFacts:
    """Carry a 095 runtime report into 102 facts; the model id is recorded once, from RecognitionStats."""
    return RuntimeFacts.model_validate(report.model_dump(mode="json", exclude={"model"}))
