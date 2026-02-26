# tools/tavily_search.py
#
# This file teaches TWO things:
#
#   1. How to build a custom FunctionTool that calls an external API (Tavily)
#   2. How ADK handles API Key authentication using the state-based pattern
#
# AUTHENTICATION TYPE: API Key (simplest type)
#   - Tavily requires a key sent in the request body: {"api_key": "tvly-..."}
#   - No OAuth flow, no redirects, no user login required
#   - Just a secret string that proves you are allowed to use the API
#
# HOW ADK HANDLES IT (the pattern we follow):
#   Step 1 → Check if the key is already cached in session state
#   Step 2 → If not cached, load it from .env / environment
#   Step 3 → Cache it in state so we don't reload it every single call
#   Step 4 → Make the actual API call using the key
#   Step 5 → Return the result

import os
import httpx
from google.adk.tools import ToolContext

# The key we use to store/retrieve the API key from session state
TAVILY_KEY_STATE_KEY = "tavily_api_key"
TAVILY_API_URL = "https://api.tavily.com/search"


async def tavily_search(query: str, tool_context: ToolContext) -> dict:
    """
    Search the web using Tavily API.

    This tool demonstrates API Key authentication in ADK:
    - Loads the API key from state (if already cached) or from environment
    - Caches the key into state for subsequent calls
    - Uses the key to call the Tavily API

    Args:
        query: The search query string.
        tool_context: Injected by ADK. Gives access to state.

    Returns:
        A dict with search results or an error message.
    """

    # ── STEP 1: Check if API key is already in session state ──────────────────
    api_key = tool_context.state.get(TAVILY_KEY_STATE_KEY)

    if api_key:
        print(f"[TAVILY TOOL] API key loaded from session state (cached)")
    else:
        # ── STEP 2: Not in state — load from environment ───────────────────────
        api_key = os.getenv("TAVILY_API_KEY")

        if not api_key:
            # No key anywhere — tell the agent clearly
            return {
                "status": "error",
                "message": "TAVILY_API_KEY not found. Add it to your .env file.",
            }

        # ── STEP 3: Cache it into session state for future calls ───────────────
        # Now any subsequent tool call in this session won't need to hit os.getenv again
        tool_context.state[TAVILY_KEY_STATE_KEY] = api_key
        print(f"[TAVILY TOOL] API key loaded from environment and cached in state")

    # ── STEP 4: Make the actual API call ──────────────────────────────────────
    print(f"[TAVILY TOOL] Searching for: '{query}'")

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                TAVILY_API_URL,
                json={
                    "api_key": api_key,       # ← API key sent in request body
                    "query": query,
                    "max_results": 3,          # keep it small for learning
                    "search_depth": "basic",
                },
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            # Key is wrong or expired — clear it from state so next call re-loads
            tool_context.state[TAVILY_KEY_STATE_KEY] = None
            return {"status": "error", "message": "Invalid Tavily API key. Check your .env file."}
        return {"status": "error", "message": f"HTTP error: {e.response.status_code}"}

    except httpx.RequestError as e:
        return {"status": "error", "message": f"Network error: {str(e)}"}

    # ── STEP 5: Extract and return clean results ───────────────────────────────
    results = data.get("results", [])
    clean_results = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "summary": r.get("content", "")[:300],  # trim long content
        }
        for r in results
    ]

    print(f"[TAVILY TOOL] Got {len(clean_results)} results")

    return {
        "status": "success",
        "query": query,
        "results": clean_results,
    }