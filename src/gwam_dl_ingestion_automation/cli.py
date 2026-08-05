"""Command-line entry point for the sample agent."""

import argparse
import asyncio

from gwam_dl_ingestion_automation.app.flow_guard import IngestionFlowGuard, IntakeRequest
from gwam_dl_ingestion_automation.core.copilot_runtime import ask_source_intake_agent


def _demo() -> str:
    request = IntakeRequest(source_name="claims_daily", source_type="file", lob="mim")
    stage = IngestionFlowGuard().validate_intake(request)
    return (
        f"Demo intake accepted: source={request.source_name}, type={request.source_type}, "
        f"lob={request.lob}, stage={stage}. No external action was performed."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the GWAM source-intake agent.")
    parser.add_argument("message", nargs="?", help="Prompt for the Copilot SDK agent.")
    parser.add_argument("--demo", action="store_true", help="Run the no-credential deterministic demo.")
    args = parser.parse_args()
    if args.demo:
        print(_demo())
        return
    if not args.message:
        parser.error("provide a message or use --demo")
    print(asyncio.run(ask_source_intake_agent(args.message)))


if __name__ == "__main__":
    main()
