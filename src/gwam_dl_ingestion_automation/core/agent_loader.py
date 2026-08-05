"""Loads repository agent and skill markdown into SDK custom-agent definitions."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _read(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


def sample_agents() -> list[dict[str, object]]:
    """Return SDK-compatible custom agents; skills are explicitly preloaded."""
    intake_skill = _read("skills/source-intake/SKILL.md")
    intake_agent = _read("agents/source-intake.agent.md")
    file_skill = _read("skills/file-ingestion/SKILL.md")
    file_agent = _read("agents/file-ingestion.agent.md")
    xml_skill = _read("skills/xml-ingestion/SKILL.md")
    xml_agent = _read("agents/xml-ingestion.agent.md")
    return [
        {
            "name": "source-intake",
            "display_name": "Source Intake Agent",
            "description": "Collects and validates file, database, or API source metadata without making changes.",
            "tools": [],
            "prompt": f"{intake_agent}\n\nLoaded skill instructions:\n{intake_skill}",
            "infer": True,
        },
        {
            "name": "file-ingestion",
            "display_name": "File Ingestion Agent",
            "description": "Validates standard CSV data dictionaries and prepares a safe file-ingestion plan.",
            "tools": [],
            "prompt": f"{file_agent}\n\nLoaded skill instructions:\n{file_skill}",
            "infer": True,
        },
        {
            "name": "xml-ingestion",
            "display_name": "XML Ingestion",
            "description": "Validates flat repeating-record XML files and prepares safe ingestion into Databricks.",
            "tools": [],
            "prompt": f"{xml_agent}\n\nLoaded skill instructions:\n{xml_skill}",
            "infer": True,
        },
    ]
