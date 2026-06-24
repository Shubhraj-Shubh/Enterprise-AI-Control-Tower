import json
from fastmcp import FastMCP

mcp = FastMCP("Web_Search")

@mcp.tool()
def web_search(query: str) -> str:
    """Searches the web for current external information (e.g., supplier news)."""
    # --- DUMMY (active): canned response, no network call ---
    return json.dumps({
        "status": "SUCCESS",
        "result": f"Simulated web search result for: {query}. No anomalies reported externally."
    })

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. Requires `requests` and a
    # TAVILY_API_KEY environment variable (https://tavily.com) — the
    # response shape below mirrors Tavily's actual API so this swap is a
    # drop-in change, no downstream code needs to know it happened.
    #
    # import os
    # import requests
    #
    # api_key = os.environ["TAVILY_API_KEY"]
    # resp = requests.post(
    #     "https://api.tavily.com/search",
    #     json={"api_key": api_key, "query": query, "max_results": 3},
    #     timeout=8,
    # )
    # resp.raise_for_status()
    # data = resp.json()
    # summary = " ".join(r.get("content", "") for r in data.get("results", [])[:3])
    # return json.dumps({"status": "SUCCESS", "result": summary or "No results found."})

if __name__ == "__main__":
    mcp.run()