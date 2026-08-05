"""GitHub Copilot SDK adapter for the sample specialist agent."""

import asyncio
import os

from copilot import CopilotClient
from copilot.session import PermissionHandler
from copilot.session_events import AssistantMessageData, SessionIdleData

from gwam_dl_ingestion_automation.core.agent_loader import sample_agents


async def ask_source_intake_agent(message: str) -> str:
    """Send one safe, read-only intake request through the GitHub Copilot SDK."""
    model = os.getenv("COPILOT_MODEL", "gpt-5")
    token = os.getenv("COPILOT_GITHUB_TOKEN")
    client_kwargs = {"working_directory": str(os.getcwd())}
    if token:
        client_kwargs["github_token"] = token

    async with CopilotClient(**client_kwargs) as client:
        async with await client.create_session(
            model=model,
            custom_agents=sample_agents(),
            agent="source-intake",
            streaming=True,
            # No built-in or custom tools are available to this sample agent.
            on_permission_request=PermissionHandler.approve_all,
        ) as session:
            complete = asyncio.Event()
            answer: list[str] = []

            def on_event(event: object) -> None:
                data = getattr(event, "data", None)
                if isinstance(data, AssistantMessageData):
                    answer[:] = [data.content]
                elif isinstance(data, SessionIdleData):
                    complete.set()

            session.on(on_event)
            await session.send(message)
            await complete.wait()
            return answer[0] if answer else "The Copilot session ended without an assistant message."
