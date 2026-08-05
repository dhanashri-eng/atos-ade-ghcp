from pathlib import Path

import pytest
from starlette.testclient import TestClient

from gwam_dl_ingestion_automation.core.data_ingestion import DatabricksVolumeSink, configured_sink, ingest_csv
from gwam_dl_ingestion_automation.core.file_intake import build_file_ingestion_plan
from gwam_dl_ingestion_automation.core.xml_ingestion import ingest_xml
from gwam_dl_ingestion_automation.server import app


@pytest.fixture(autouse=True)
def use_local_sink_for_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INGESTION_SINK", "local")


def test_standard_sample_creates_safe_plan() -> None:
    plan = build_file_ingestion_plan("samples/claims_daily.csv")
    assert plan.column_count == 5
    assert plan.next_stage == "awaiting_generation"
    assert plan.side_effects is False


def test_file_outside_safe_roots_is_rejected() -> None:
    with pytest.raises(ValueError, match="samples"):
        build_file_ingestion_plan("../reference.md")


def test_localhost_prompt_runs_file_ingestion_agent() -> None:
    response = TestClient(app).post("/api/chat", json={"message": "ingest file samples/claims_daily.csv"})
    assert response.status_code == 200
    assert response.json()["agent"] == "file-ingestion"
    assert response.json()["plan"]["column_count"] == 5


def test_home_page_offers_file_and_xml_agent_selection() -> None:
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "File Ingestion Agent" in response.text
    assert "XML Ingestion Agent" in response.text
    assert 'id="agentSelect"' in response.text


def test_upload_cleanses_and_ingests_csv() -> None:
    content = b"Customer ID, Customer Name\n 1 , Alice \n\n1,Alice\n2, Bob\n"
    response = TestClient(app).post(
        "/api/files/ingest", files={"file": ("customers.csv", content, "text/csv")}
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["headers"] == ["customer_id", "customer_name"]
    assert payload["output_rows"] == 2
    assert payload["blank_rows_removed"] == 1
    assert payload["duplicate_rows_removed"] == 1
    assert payload["sink"] == "local-folder"


def test_100_row_sample_has_ten_columns_and_is_cleansed() -> None:
    content = (Path("samples/agentic_customers_100_rows.csv")).read_bytes()
    plan = ingest_csv("agentic_customers_100_rows.csv", content)
    assert len(plan.headers) == 10
    assert plan.input_rows == 100
    assert plan.output_rows == 98
    assert plan.blank_rows_removed == 1
    assert plan.duplicate_rows_removed == 1


def test_databricks_volume_path_selects_files_api_sink(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INGESTION_SINK", "databricks")
    monkeypatch.setenv("DATABRICKS_INGESTION_FOLDER", "/Volumes/client_pilot/bronze/demo_volume")
    assert isinstance(configured_sink(), DatabricksVolumeSink)


def test_xml_ingestion_cleanses_and_ingests_records() -> None:
    content = b"""<customers><customer><Customer_ID> 1 </Customer_ID><Name> Alice </Name></customer><customer><Customer_ID>1</Customer_ID><Name>Alice</Name></customer><customer><Customer_ID> 2 </Customer_ID><Name> Bob </Name></customer></customers>"""
    result = ingest_xml("customers.xml", content)
    assert result.headers == ["customer_id", "name"]
    assert result.input_rows == 3
    assert result.output_rows == 2
    assert result.duplicate_rows_removed == 1


def test_xml_route_uses_xml_ingestion_agent() -> None:
    content = b"<records><record><id>1</id></record></records>"
    response = TestClient(app).post(
        "/api/xml/ingest", files={"file": ("records.xml", content, "application/xml")}
    )
    assert response.status_code == 201
    assert response.json()["agent"] == "XML Ingestion"
