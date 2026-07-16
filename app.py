"""
Lead Qualifier Bot — Web Version
----------------------------------
Same brain as lead_qualifier.py, now with a website front door
so anyone with the link can use it — no Terminal needed.
"""

import os
import json
import time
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

Here are worked examples showing the exact judgment quality expected:

EXAMPLE 1 (HOT):
Lead: "We're a 30-person clinic losing patients because our front desk can't call back fast enough. I'm the owner, need this running within 3 weeks, have budget set aside already."
Score: HOT
Why: Specific business size (30-person), named pain point (losing patients), decision-maker language ("I'm the owner"), concrete timeline (3 weeks), budget confirmed.

EXAMPLE 2 (WARM):
Lead: "This looks interesting, we get a lot of inquiries and sometimes miss them. Can you tell me more about pricing?"
Score: WARM
Why: Real pain acknowledged ("sometimes miss them") but no timeline, no confirmed authority to buy, no urgency — genuine interest, not yet ready.

EXAMPLE 3 (COLD):
Lead: "hey is this free? just curious how it works"
Score: COLD
Why: No business context, no pain point stated, casual tone signals browsing not buying, price-first question with no stated need.

Use this same level of specific, evidence-based reasoning for every lead you score — cite the actual words/signals in the message, don't guess generically.
"""

# ---------------------------------------------------------------
# RAG PIECE, now dynamic: instead of one hardcoded business,
# we store MANY businesses in a file, each with their own "reference binder."
# The right one is picked using a business_id.
# ---------------------------------------------------------------
BUSINESSES_FILE = "businesses.json"

def load_businesses():
    if os.path.exists(BUSINESSES_FILE):
        return json.load(open(BUSINESSES_FILE))
    return {}

def save_business(business_id, profile):
    businesses = load_businesses()
    businesses[business_id] = profile
    json.dump(businesses, open(BUSINESSES_FILE, "w"), indent=2)

def get_business_context_text(business_id):
    businesses = load_businesses()
    profile = businesses.get(business_id)

    if not profile:
        # Unknown business_id - safe generic fallback, never crash
        return """
BUSINESS NAME: Unknown
WHAT WE DO: Not specified
PRICING: Not specified
KEY DIFFERENTIATOR: Not specified
TYPICAL RESPONSE TIME: Not specified
CONTACT PERSON: Not specified

RULES FOR THE AI:
- No business context available. Keep the draft reply generic and polite,
  asking the lead to share more about their needs. Do not invent any facts.
"""

    return f"""
BUSINESS NAME: {profile.get('business_name', 'Not specified')}
WHAT WE DO: {profile.get('what_we_do', 'Not specified')}
PRICING: {profile.get('pricing', 'Not specified')}
KEY DIFFERENTIATOR: {profile.get('differentiator', 'Not specified')}
TYPICAL RESPONSE TIME: {profile.get('response_time', 'Not specified')}
CONTACT PERSON: {profile.get('contact_person', 'Not specified')}

RULES FOR THE AI:
- Only mention facts listed above. Never invent pricing, features, or promises not stated here.
- If the lead asks something not covered above, the draft reply should say the team will
  confirm details on a call — do not guess or make up an answer.
"""

def qualify_lead(lead_text, business_id="demo", max_retries=2):
    """
    Tries to get a real AI score, using the specific business's profile.
    Retries on failure, falls back gracefully if Groq is unavailable.
    """
    business_context = get_business_context_text(business_id)
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"BUSINESS CONTEXT (use this to draft an accurate reply):\n{business_context}\n\nLead inquiry:\n\n{lead_text}"}
                ],
                response_format={"type": "json_object"},
                temperature=0.4,
                timeout=15
            )
            return json.loads(response.choices[0].message.content)

        except Exception as e:
            last_error = e
            print(f"  ⚠️ Attempt {attempt + 1} failed: {e}")
            if attempt < max_retries:
                time.sleep(2)

    print(f"  ❌ All retries failed. Last error: {last_error}")
    return {
        "score": "UNSCORED",
        "reasoning": "AI scoring temporarily unavailable — lead was still captured and needs manual review.",
        "key_signals": [],
        "draft_reply": "Thanks for reaching out! We've received your message and will get back to you shortly.",
        "persuasion_principle_used": "N/A - fallback response"
    }


@app.route("/", methods=["GET", "POST"])
def home():
    result = None
    lead_text = ""
    business_id = request.args.get("biz", "demo")  # e.g. yoursite.com/?biz=clinic1
    if request.method == "POST":
        lead_text = request.form.get("lead_text", "")
        business_id = request.form.get("business_id", business_id)
        if lead_text.strip():
            result = qualify_lead(lead_text, business_id=business_id)
    return render_template("index.html", result=result, lead_text=lead_text, business_id=business_id)


@app.route("/setup", methods=["GET", "POST"])
def setup():
    """
    Self-serve onboarding: a new business fills this out once,
    gets a business_id back, and their profile is remembered
    automatically for every future lead they receive.
    """
    saved_id = None
    if request.method == "POST":
        business_id = request.form.get("business_id", "").strip().lower().replace(" ", "-")
        profile = {
            "business_name": request.form.get("business_name", ""),
            "what_we_do": request.form.get("what_we_do", ""),
            "pricing": request.form.get("pricing", ""),
            "differentiator": request.form.get("differentiator", ""),
            "response_time": request.form.get("response_time", ""),
            "contact_person": request.form.get("contact_person", "")
        }
        save_business(business_id, profile)
        saved_id = business_id

    return render_template("setup.html", saved_id=saved_id)


@app.route("/webhook", methods=["POST"])
def webhook():
    """
    The automatic door. Now expects a business_id so it knows
    WHICH business's profile to use when scoring/drafting.
    """
    data = request.get_json(force=True)
    lead_text = data.get("lead_text", "")
    business_id = data.get("business_id", "demo")

    if not lead_text.strip():
        return {"error": "No lead_text provided"}, 400

    result = qualify_lead(lead_text, business_id=business_id)
    return result


if __name__ == "__main__":
    # For local testing only. Render will use gunicorn instead (see Procfile).
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
