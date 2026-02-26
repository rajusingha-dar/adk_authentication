# ADK Authentication Learning — with Tavily API

---

## What This Project Is About

When your ADK agent needs to call an **external API** (Tavily, Weather API, GitHub, Stripe, Google Calendar, etc.), that API almost always asks *"who are you? prove it."*

That proof is called **authentication**.

This project uses **Tavily Search API** to teach you the authentication concepts in ADK because:
- Tavily uses the simplest auth type: **API Key**
- You can get a free key at [tavily.com](https://tavily.com)
- It's a real external API, so the lessons are real

---

## The Big Picture — Authentication Types in ADK

Before jumping into code, you need to know what types of authentication exist. The document you shared shows ADK supports the same auth types as OpenAPI 3.0:

```
┌─────────────────────────────────────────────────────────────────┐
│                  EXTERNAL API AUTH TYPES                        │
│                                                                 │
│  1. API Key          → Simple secret string                     │
│                        "Here is my key: tvly-abc123"            │
│                        ← THIS IS WHAT TAVILY USES               │
│                                                                 │
│  2. HTTP Bearer      → Short-lived token (already obtained)     │
│                        "Authorization: Bearer eyJhbGci..."      │
│                                                                 │
│  3. OAuth 2.0        → User logs in, grants permission          │
│                        "Please allow this app to read           │
│                         your Google Calendar"                   │
│                                                                 │
│  4. OpenID Connect   → Like OAuth2 but also gives user identity │
│                        Used by Google, Microsoft, Okta etc.     │
│                                                                 │
│  5. Service Account  → Machine-to-machine (Google Cloud)        │
│                        No human login needed                    │
└─────────────────────────────────────────────────────────────────┘
```

Each type is progressively more complex. We start with **API Key** because it teaches the core pattern without the OAuth complexity.

---

## What Is an API Key? (Plain English)

Imagine a restaurant that has a VIP entrance. To get in, you show a card with a special code. The bouncer checks the code — if valid, you're in.

That card is your **API key**.

- It's just a string like `tvly-aBcDeFgH1234567890`
- You get it once when you sign up for the service
- You include it in every request you make to that API
- If the key is wrong or missing → the API returns **401 Unauthorized**
- If the key is valid → the API processes your request

**Where does the key go in a request?** It depends on the API. It can go in:

```python
# Option A: Request body (Tavily's way)
json={"api_key": "tvly-xxx", "query": "..."}

# Option B: Header
headers={"Authorization": "Bearer tvly-xxx"}

# Option C: Query parameter
url = "https://api.example.com/search?api_key=tvly-xxx"
```

Tavily uses **Option A** — the key goes in the JSON request body.

---

## The Core Authentication Question in ADK

When your tool runs, it needs to ask itself:

```
"Do I have a valid credential to make this API call?"
```

The answer drives the entire flow:

```
Tool is called by the LLM
       │
       ▼
┌─────────────────────────────────┐
│ Is the API key in session state?│
└─────────────────────────────────┘
       │                │
      YES               NO
       │                │
       ▼                ▼
  Use cached key   Load from environment (.env)
       │                │
       │                ▼
       │         Found in env?
       │           │        │
       │          YES       NO
       │           │        │
       │           ▼        ▼
       │     Cache it    Return error
       │     in state    to LLM
       │           │
       └─────┬─────┘
             │
             ▼
      Make the API call
             │
             ▼
     Got 401 error?
       │        │
      YES       NO
       │        │
       ▼        ▼
  Clear key   Return
  from state  results
  Return error
```

---

## Project Structure

```
adk_auth_learning/
├── pyproject.toml        # UV project config
├── .env                  # Your API keys (never commit this)
├── agent.py              # LlmAgent with tavily_search tool
├── main.py               # Runner — sends 2 turns to prove caching
├── tools/
│   ├── __init__.py
│   └── tavily_search.py  # ← The main lesson: auth pattern inside a tool
└── README.md             # This file
```

---

## Setup

```bash
# 1. Install dependencies
uv sync

# 2. Add your keys to .env
OPENAI_API_KEY=your_openai_key
TAVILY_API_KEY=your_tavily_key   # get free key at tavily.com

# 3. Run
uv run python main.py
```

---

## The Authentication Pattern in Code

Open `tools/tavily_search.py`. The entire auth logic follows this 5-step pattern:

### Step 1 — Check state first (the cache)

```python
api_key = tool_context.state.get(TAVILY_KEY_STATE_KEY)
```

`tool_context.state` is the session state. If we already loaded the key in a previous call this session, it's stored here and we skip loading it again.

### Step 2 — If not in state, load from environment

```python
api_key = os.getenv("TAVILY_API_KEY")
```

First time the tool runs, the key isn't in state yet, so we pull it from `.env`.

### Step 3 — Cache it in state

```python
tool_context.state[TAVILY_KEY_STATE_KEY] = api_key
```

We write the key into session state. Now the **next tool call** in this session will find it in Step 1 and skip the `os.getenv()` call entirely.

### Step 4 — Make the API call using the key

```python
response = await client.post(
    TAVILY_API_URL,
    json={"api_key": api_key, "query": query, ...}
)
```

The key is sent in the request body to Tavily.

### Step 5 — Handle auth errors gracefully

```python
if e.response.status_code == 401:
    tool_context.state[TAVILY_KEY_STATE_KEY] = None  # clear bad key
    return {"status": "error", "message": "Invalid API key"}
```

If Tavily rejects the key (wrong key, expired, etc.), we clear it from state and report the error. The next call will try to re-load from environment.

---

## What You'll See When You Run It

```
============================================================
TURN 1: First search — key loads from environment
============================================================
[TAVILY TOOL] API key loaded from environment and cached in state
[TAVILY TOOL] Searching for: 'latest news about Google ADK framework'
[TAVILY TOOL] Got 3 results

[AGENT] Here's what I found about Google ADK...

[STATE] tavily_api_key in state: tvly-aBcDeF... (truncated)

============================================================
TURN 2: Second search — key loads from session state (cached)
============================================================
[TAVILY TOOL] API key loaded from session state (cached)   ← no env call!
[TAVILY TOOL] Searching for: 'Python async programming best practices'
[TAVILY TOOL] Got 3 results

[AGENT] Here are the best practices for Python async...
```

The key difference between Turn 1 and Turn 2 is the first print line:
- Turn 1 says `"loaded from environment"`
- Turn 2 says `"loaded from session state (cached)"`

That's the caching pattern working.

---

## How `tool_context` Is Available in the Tool

You might wonder — where does `tool_context` come from? You never create it. ADK **injects it automatically**.

The rule is simple: if your function has a parameter named `tool_context` with type `ToolContext`, ADK sees it and passes the context in for you.

```python
# ADK sees this signature and auto-injects tool_context
async def tavily_search(query: str, tool_context: ToolContext) -> dict:
    ...
```

The LLM only sees `query` as a parameter to call. It never sees or touches `tool_context`. That parameter is invisible to the LLM — it's purely between your code and ADK.

---

## Comparing the Auth Types — What Changes

Now that you've learned API Key auth, here's how the pattern changes for other auth types:

### API Key (this project — Tavily)
```
Key is a static string
You own it, it doesn't expire often
Just include it in every request
No user interaction needed
```

### OAuth 2.0 (e.g., Google Calendar)
```
You have a Client ID + Secret (like an API key for your app)
But you ALSO need the USER to log in and say "yes, allow this"
ADK pauses the agent, gives the user a login URL
User logs in → authorization code comes back
ADK exchanges that code for an access token
Access token expires → ADK uses refresh token to get a new one
Much more complex, but user's data is protected
```

### Service Account (Google Cloud APIs)
```
A JSON file with a private key
Represents a "robot user" in Google Cloud
No human login needed
ADK exchanges the JSON key for a short-lived bearer token
Used for server-to-server calls (BigQuery, Cloud Storage, etc.)
```

The **state-caching pattern** (Steps 1–3 above) is the same in all cases — the difference is just how you initially obtain the credential.

---

## Why Store the Key in State at All?

You might think: "Why not just call `os.getenv()` every single time? It's just one line."

Fair question. Here's why state caching matters:

1. **Works the same way regardless of where the key comes from** — in production you might load the key from a database, a secret manager (like Google Secret Manager), or an OAuth flow. All of those involve async calls. Caching in state means you only pay that cost once per session.

2. **Works across agents in a multi-agent pipeline** — if Agent A loads the credential and caches it in `session.state`, Agent B in the same pipeline can read it from state without loading it again.

3. **Mirrors how OAuth tokens work** — access tokens expire and need refreshing. The caching + invalidation pattern (clear state on 401) is the same whether you're dealing with a simple API key or a complex OAuth token.

---

## Key Concepts Summary

| Concept | What it is | Where you see it |
|---|---|---|
| `tool_context` | ADK-injected context inside a tool | `tavily_search.py` function signature |
| `tool_context.state` | Session state accessible from within a tool | Read/write the API key |
| State caching | Store credential in state to avoid re-loading | Steps 1 and 3 |
| 401 handling | Clear bad credential from state | `except HTTPStatusError` block |
| `ToolContext` vs `CallbackContext` | Tool uses `ToolContext`; agent/model callbacks use `CallbackContext` | Different imports |

---

## What's Next

Once you're comfortable with API Key auth in a tool, the natural next steps are:

- **`before_tool_callback` for auth** — check for credentials *before* the tool even runs, using the callback pattern from the `7. Tool-Specific Actions` section
- **OAuth 2.0 flow** — the full `request_credential` / `get_auth_response` dance for user-facing authorization (Google Calendar, GitHub, etc.)
- **Secret Manager integration** — load API keys from Google Cloud Secret Manager instead of `.env` for production