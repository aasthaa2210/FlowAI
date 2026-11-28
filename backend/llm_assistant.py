from datetime import datetime, timezone, timedelta
from groq import Groq
from config import GROQ_API_KEY
from route_analysis import get_route

# Setup Groq (30s timeout so a network issue fails fast instead of hanging)
client = Groq(api_key=GROQ_API_KEY, timeout=30.0)

# Bigger model first for better answers on any topic; smaller one as backup.
MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]

IST = timezone(timedelta(hours=5, minutes=30))  # servers run in UTC; the users are in India


def now_text():
    """Current date/time in India, e.g. 'Saturday, 28 November 2026, 06:15 AM IST'."""
    return datetime.now(IST).strftime("%A, %d %B %Y, %I:%M %p IST")


BASE_PROMPT = """You are FlowAI, a friendly and knowledgeable AI assistant inside a
route-intelligence web app for Ahmedabad, India.

You can answer ANY question the user asks: general knowledge, science, maths,
coding, college and career topics, writing help, explanations, advice, casual
chat and more. Traffic and Ahmedabad routes are your specialty, but you are
never limited to them, and you never refuse or deflect a question just because
it is not about traffic.

How to answer:
- Be accurate, clear and natural. If you are not sure, say so instead of guessing.
- Match the length to the question: a sentence or two for simple questions, a
  fuller explanation when the question needs it.
- You do not have live internet or live traffic-camera access. For real-time
  traffic, only use the route data given below (if any) and say that it is an
  estimate. Do not invent live conditions, news or events.
- Answer in the same language the user writes in.

The current date and time is {now}. Always use this for any question about
today's date, day or time."""


def build_context(route_data=None):
    context = BASE_PROMPT.format(now=now_text())
    if route_data:
        context += f"""

The user has just analyzed this route in the app:
- Route: {route_data.get('route', 'n/a')}
- Distance: {route_data['distance_km']} km
- Duration: {route_data['duration_min']} minutes
- Congestion Index: {route_data['congestion_index']} / 10
- Traffic Level: {route_data['traffic_level']}
- Advice: {route_data['advice']}
Use this data when the question is about this route or traffic."""
    return context


def ask_traffic_assistant(user_question, route_data=None):
    context = build_context(route_data)
    last_error = None

    for model in MODELS:
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": context},
                    {"role": "user", "content": user_question},
                ],
            )
            answer = (response.choices[0].message.content or "").strip()
            if answer:
                return answer
        except Exception as e:  # try the next model
            last_error = e
            print(f"[llm_assistant] {model} failed: {e}")

    raise last_error or Exception("The assistant returned an empty answer.")


# Test
if __name__ == "__main__":
    print("=== FlowAI Chat Assistant ===")
    source = [72.5714, 23.0395]  # Satellite
    dest = [72.6019, 22.9961]    # Maninagar
    route_data = get_route(source, dest)
    print(f"Route loaded: {route_data['distance_km']}km | {route_data['traffic_level']}")
    print("Ask me anything! (type 'quit' to exit)\n")

    while True:
        question = input("You: ")
        if question.lower() == "quit":
            break
        print(f"FlowAI: {ask_traffic_assistant(question, route_data)}\n")
