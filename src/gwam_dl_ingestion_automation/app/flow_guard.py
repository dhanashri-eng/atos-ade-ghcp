"""Deterministic gates for the initial ingestion workflow."""

from dataclasses import dataclass
from enum import StrEnum


class FlowStage(StrEnum):
    IDLE = "idle"
    INTAKE_VALIDATED = "intake_validated"
    AWAITING_GENERATION = "awaiting_generation"


@dataclass(frozen=True)
class IntakeRequest:
    source_name: str
    source_type: str
    lob: str


class IngestionFlowGuard:
    """Validates required intake metadata before any future side effect."""

    allowed_source_types = frozenset({"file", "database", "api"})
    allowed_lobs = frozenset({"mim", "grd", "ga", "rtl"})

    def validate_intake(self, request: IntakeRequest) -> FlowStage:
        if not request.source_name.strip():
            raise ValueError("source_name is required")
        if request.source_type.lower() not in self.allowed_source_types:
            raise ValueError("source_type must be file, database, or api")
        if request.lob.lower() not in self.allowed_lobs:
            raise ValueError("lob must be one of mim, grd, ga, or rtl")
        return FlowStage.INTAKE_VALIDATED
