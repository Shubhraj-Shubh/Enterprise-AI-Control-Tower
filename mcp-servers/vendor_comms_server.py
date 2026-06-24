# mcp-servers/vendor_comms_server.py
import json
from uuid import uuid4
from fastmcp import FastMCP

mcp = FastMCP("Vendor_Comms")

@mcp.tool()
def vendor_comms_notify(vendorName: str, message: str) -> str:
    """Simulates sending a notification to a vendor and returns a receipt."""
    # --- DUMMY (active): fabricated receipt, no real message sent ---
    return json.dumps({
        "status": "SUCCESS",
        "messageId": "MSG-" + str(uuid4())[:8].upper(),
        "sentTo": vendorName
    })

    # --- REAL PRODUCTION CODE (commented out) ---
    # TODO: Uncomment for Production. Requires a configured SMTP relay (or
    # swap for a vendor-portal/EDI API call) plus a VENDOR_EMAIL_MAP env/config
    # mapping vendor names to real contact addresses.
    #
    # import os
    # import smtplib
    # from email.message import EmailMessage
    #
    # vendor_email_map = json.loads(os.environ.get("VENDOR_EMAIL_MAP", "{}"))
    # to_addr = vendor_email_map.get(vendorName)
    # if not to_addr:
    #     return json.dumps({"status": "FAILED", "error": f"No contact on file for vendor '{vendorName}'"})
    #
    # msg = EmailMessage()
    # msg["Subject"] = "PO Confirmation Follow-up"
    # msg["From"] = os.environ["PROCUREMENT_FROM_EMAIL"]
    # msg["To"] = to_addr
    # msg.set_content(message)
    #
    # with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587))) as server:
    #     server.starttls()
    #     server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
    #     server.send_message(msg)
    #
    # return json.dumps({"status": "SUCCESS", "messageId": msg["Message-ID"], "sentTo": to_addr})

if __name__ == "__main__":
    mcp.run()
