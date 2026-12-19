from __future__ import annotations

from lae_pipeline.models import IndicatorObservation

NO_OBSERVATION = "no_observation"


class ObservationLog:
    """Collects indicator observations for one release and method. A missing
    value is recorded with a reason rather than dropped, so "not measured"
    stays distinguishable from zero downstream."""

    def __init__(self, release_id: str, method_version: str):
        self.release_id = release_id
        self.method_version = method_version
        self.rows: list[IndicatorObservation] = []

    def add(self, language_key: str, indicator_id: str, value, unit: str, source_id: str,
            missing_reason: str | None = None) -> None:
        if value is None and missing_reason is None:
            missing_reason = NO_OBSERVATION
        self.rows.append(IndicatorObservation(
            language_key, indicator_id, value, unit, None, source_id,
            self.release_id, missing_reason, self.method_version))
