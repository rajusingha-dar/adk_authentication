# agent.py
# A simple agent with the Tavily search tool attached

from google.adk.agents import LlmAgent
from tools.tavily_search import tavily_search

agent = LlmAgent(
    name="SearchAgent",
    model="openai/gpt-4o-mini",
    instruction=(
        "You are a helpful research assistant. "
        "When the user asks you to search or find information, "
        "use the tavily_search tool to get current results from the web. "
        "Summarise what you find clearly."
    ),
    tools=[tavily_search],
)