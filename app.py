"""
Lead Qualifier Bot — Web Version
----------------------------------
Same brain as lead_qualifier.py, now with a website front door
so anyone with the link can use it — no Terminal needed.
"""

import os
import json
from flask import Flask, render_template, request
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """You are a sharp B2B sales qualifier. Given a raw lead inquiry
(an email, contact form message, or DM), you do two things:

1. Score the lead as HOT, WARM, or COLD based on real buying signals:
   - HOT: clear budget/timeline mentioned, decision-maker language, specific need
   - WARM: genuine interest but vague on budget/timeline/authority
   - COLD: fishing for free info, no urgency, likely not a real buyer

2. Draft a short, natural first-reply email (not salesy, no corporate fluff)
   that uses ONE persuasion principle appropriate to the lead:
   - Reciprocity (offer something useful first)
   - Social proof (mention relevant results/clients, keep generic if unknown)
   - Scarcity/urgency (only if genuinely relevant, never fake)

Respond ONLY in this exact JSON format, nothing else:
{
  "score": "HOT" | "WARM" | "COLD",
  "reasoning": "1-2 sentences explaining the score",
  "key_signals": ["signal 1", "signal 2"],
  "draft_reply": "the email reply text",
  "persuasion_principle_used": "which one and why"
}
"""

def qualify_lead(lead_text):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Lead inquiry:\n\n{lead_text}"}
        ],
        response_format={"type": "json_object"},
        temperature=0.4
    )
    return json.loads(response.choices[0].message.content)


@app.route("/", methods=["GET", "POST"])
def home():
    result = None
    lead_text = ""
    if request.method == "POST":
        lead_text = request.form.get("lead_text", "")
        if lead_text.strip():
            result = qualify_lead(lead_text)
    return render_template("index.html", result=result, lead_text=lead_text)


@app.route("/webhook", methods=["POST"])
def webhook():
    """
    The automatic door. No human fills this out — another app
    (Google Apps Script, a website form, Zapier, etc.) sends data here
    directly, gets a JSON answer back instantly.
    """
    data = request.get_json(force=True)
    lead_text = data.get("lead_text", "")

    if not lead_text.strip():
        return {"error": "No lead_text provided"}, 400

    result = qualify_lead(lead_text)
    return result  # Flask auto-converts this dict to JSON


if __name__ == "__main__":
    # For local testing only. Render will use gunicorn instead (see Procfile).
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
