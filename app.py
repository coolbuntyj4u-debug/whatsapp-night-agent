from datetime import datetime, time
import os
from zoneinfo import ZoneInfo
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

# Environment variables (configure these in Render)
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "night_agent_123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")

# Timezone & custom reply configuration
TIMEZONE = ZoneInfo("Asia/Kolkata")
CUSTOM_REPLY = "Thanks for messaging, will reply you by 10am tomorrow"


def is_night_hours() -> bool:
  """Return True if current IST time is between 9:30 PM (21:30) and 6:00 AM (06:00)."""
  now = datetime.now(TIMEZONE).time()
  return now >= time(21, 30) or now <= time(6, 0)


def send_whatsapp_reply(recipient_phone: str, reply_text: str) -> None:
  """Send a WhatsApp text message via Meta Cloud API."""
  if not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
    print("Missing WHATSAPP_TOKEN or PHONE_NUMBER_ID environment variables.")
    return

  url = f"https://graph.facebook.com/v25.0/{PHONE_NUMBER_ID}/messages"
  headers = {
      "Authorization": f"Bearer {WHATSAPP_TOKEN}",
      "Content-Type": "application/json",
  }
  payload = {
      "messaging_product": "whatsapp",
      "to": recipient_phone,
      "type": "text",
      "text": {"body": reply_text},
  }
  response = requests.post(url, headers=headers, json=payload, timeout=10)
  if response.status_code >= 400:
    print(f"WhatsApp API error ({response.status_code}): {response.text}")


@app.route("/", methods=["GET"])
def health():
  return "WhatsApp Night Auto-Reply Agent is running", 200


@app.route("/webhook", methods=["GET"])
def verify_webhook():
  """Verify Meta webhook subscription."""
  mode = request.args.get("hub.mode")
  token = request.args.get("hub.verify_token")
  challenge = request.args.get("hub.challenge")

  if mode == "subscribe" and token == VERIFY_TOKEN:
    return challenge, 200
  return "Forbidden", 403


@app.route("/webhook", methods=["POST"])
def handle_message():
  """Receive incoming WhatsApp messages and reply during 9:30 PM - 6:00 AM IST."""
  data = request.get_json(silent=True) or {}
  try:
    for entry in data.get("entry", []):
      for change in entry.get("changes", []):
        value = change.get("value", {})
        for message in value.get("messages", []):
          if message.get("type") == "text" and is_night_hours():
            sender = message.get("from")
            if sender:
              send_whatsapp_reply(sender, CUSTOM_REPLY)
  except Exception as exc:
    print(f"Error processing webhook payload: {exc}")

  return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
