# main.py
# Run the agent and watch the authentication + tool flow in action
#
# What to observe when you run this:
#   Turn 1: "[TAVILY TOOL] API key loaded from environment and cached in state"
#   Turn 2: "[TAVILY TOOL] API key loaded from session state (cached)"
#   → This proves the state-caching pattern is working

import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import agent

load_dotenv()

SESSION_ID = "auth-demo-session"
USER_ID = "learner"
APP_NAME = "auth-demo"


async def call_agent(runner, message: str):
    user_message = types.Content(
        role="user",
        parts=[types.Part(text=message)],
    )
    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=user_message,
    ):
        if event.is_final_response() and event.content:
            for part in event.content.parts:
                if part.text:
                    print(f"\n[AGENT] {part.text}")


async def main():
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    # ── Turn 1: key will be loaded from .env and cached into state ────────────
    print("\n" + "=" * 60)
    print("TURN 1: First search — key loads from environment")
    print("=" * 60)
    await call_agent(runner, "Search for latest news about Google ADK framework")

    # ── Show state: API key is now cached ─────────────────────────────────────
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    cached_key = session.state.get("tavily_api_key", "NOT FOUND")
    print(f"\n[STATE] tavily_api_key in state: {cached_key[:10]}... (truncated)")

    # ── Turn 2: key will be read from state (not .env again) ──────────────────
    print("\n" + "=" * 60)
    print("TURN 2: Second search — key loads from session state (cached)")
    print("=" * 60)
    await call_agent(runner, "Search for Python async programming best practices")


if __name__ == "__main__":
    asyncio.run(main())