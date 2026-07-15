"""
Lead Qualifier Bot
--------------------
Business problem: Sales teams waste time manually reading every inbound
lead to figure out who's worth chasing. This bot reads the inquiry,
scores it, explains why, and drafts the first reply for hot/warm leads.

Cost: $0 (Groq free tier). No downloads. Just an API key.
"""

import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL = "llama-3.3-70b-versatile"  # free, fast, strong reasoning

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


def display_result(result):
    score_emoji = {"HOT": "🔥", "WARM": "🌤️", "COLD": "❄️"}
    print(f"\n{score_emoji.get(result['score'], '')} SCORE: {result['score']}")
    print(f"📋 Reasoning: {result['reasoning']}")
    print(f"🔑 Key signals: {', '.join(result['key_signals'])}")
    print(f"\n✉️  Draft reply:\n{'-'*50}")
    print(result['draft_reply'])
    print(f"{'-'*50}")
    print(f"🎯 Persuasion tactic: {result['persuasion_principle_used']}\n")


if __name__ == "__main__":
    print("🤖 Lead Qualifier Bot — paste a lead inquiry below.")
    print("(Paste the full message, then press Enter twice to submit. Type 'quit' to exit.)\n")

    while True:
        print("Paste lead inquiry:")
        lines = []
        while True:
            line = input()
            if line.lower() == "quit":
                exit()
            if line == "":
                break
            lines.append(line)

        lead_text = "\n".join(lines)
        if not lead_text.strip():
            continue

        print("\n⏳ Analyzing...")
        result = qualify_lead(lead_text)
        display_result(result)
