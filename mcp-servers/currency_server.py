import json
from fastmcp import FastMCP

mcp = FastMCP("Currency_Convert")

@mcp.tool()
def currency_convert(amount: float, from_ccy: str, to_ccy: str) -> str:
    """Converts currency values based on current exchange rates."""
    # --- DUMMY (active): static lookup table, no network call ---
    rate = 1.08 if from_ccy == "EUR" and to_ccy == "USD" else 1.0
    return json.dumps({
        "status": "SUCCESS",
        "rate": rate,
        "convertedAmount": amount * rate
    })

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. Requires `requests` and an
    # EXCHANGE_RATE_API_KEY environment variable (e.g. exchangerate-api.com
    # or openexchangerates.org — both return the same {rates: {...}} shape).
    #
    # import os
    # import requests
    #
    # api_key = os.environ["EXCHANGE_RATE_API_KEY"]
    # resp = requests.get(
    #     f"https://v6.exchangerate-api.com/v6/{api_key}/pair/{from_ccy}/{to_ccy}/{amount}",
    #     timeout=5,
    # )
    # resp.raise_for_status()
    # data = resp.json()
    # if data.get("result") != "success":
    #     return json.dumps({"status": "FAILED", "error": data.get("error-type", "unknown_error")})
    # return json.dumps({
    #     "status": "SUCCESS",
    #     "rate": data["conversion_rate"],
    #     "convertedAmount": data["conversion_result"],
    # })

if __name__ == "__main__":
    mcp.run()