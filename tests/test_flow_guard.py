import pytest

from gwam_dl_ingestion_automation.app.flow_guard import FlowStage, IngestionFlowGuard, IntakeRequest


def test_valid_intake_is_accepted() -> None:
    stage = IngestionFlowGuard().validate_intake(IntakeRequest("claims", "file", "mim"))
    assert stage is FlowStage.INTAKE_VALIDATED


def test_unknown_source_type_is_rejected() -> None:
    with pytest.raises(ValueError, match="source_type"):
        IngestionFlowGuard().validate_intake(IntakeRequest("claims", "queue", "mim"))
