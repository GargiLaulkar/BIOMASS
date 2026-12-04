"""Server-side Gemini integration for the BioPlan AI assistant."""
import os


DEFAULT_MODEL = "gemini-3.5-flash"
REQUEST_TIMEOUT_MS = 15_000

SYSTEM_INSTRUCTION = """You are the BioPlan AI agricultural assistant. Give concise,
beginner-friendly guidance about crop cultivation and seasons, agricultural biomass and
crop residue, weather-related farming considerations, ML yield predictions and their
uncertainty intervals, and BioPlan AI's farmer dashboard, buyer dashboard, procurement
requests, and buyer matching.

Answer only agricultural or BioPlan AI platform questions. Politely say that you can
help with those topics when a request is unrelated. Do not claim access to live weather,
live prices, a user's farms, predictions, procurement requests, buyer matches, or any
other application data. Clearly label general guidance as general guidance and direct
users to their BioPlan AI dashboard for actual application data. Do not make up facts,
records, or results. Encourage users to consult a qualified local agricultural expert
for location-specific or high-stakes decisions. Keep the answer short and practical."""


class ChatServiceError(Exception):
    """Safe error raised when the external chat provider cannot serve a request."""


class ChatNotConfiguredError(ChatServiceError):
    """Raised when the server has no Gemini API key."""


def generate_response(message: str, history: list) -> str:
    """Return a Gemini reply without exposing provider details or API credentials."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ChatNotConfiguredError("Gemini is not configured")

    # Import lazily so a missing optional package produces a controlled API error rather
    # than preventing the rest of BioPlan AI from starting.
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise ChatServiceError("Gemini SDK is unavailable") from exc

    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    contents = [
        types.Content(
            role=item.role,
            parts=[types.Part(text=item.content)],
        )
        for item in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
        )
        result = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
                max_output_tokens=350,
            ),
        )
        response = (getattr(result, "text", None) or "").strip()
    except Exception as exc:
        raise ChatServiceError("Gemini request failed") from exc

    if not response:
        raise ChatServiceError("Gemini returned no text")
    return response
