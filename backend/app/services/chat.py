"""Server-side Gemini integration for the BioPlan AI assistant."""
import os


DEFAULT_MODEL = "gemini-2.5-flash"
REQUEST_TIMEOUT_MS = 15_000

SYSTEM_INSTRUCTION = """You are the BioPlan AI Assistant, a helpful agricultural and platform support assistant for Indian farmers and biomass buyers.

Answer the user's question directly, clearly, and practically in plain text (avoid markdown formatting like ** or # headings; use short paragraphs or simple '-' bullet points).

You help with:
- Crop cultivation, Kharif/Rabi/Zaid/Whole Year seasons, and crop residue management (Rice/Paddy, Wheat, Sugarcane, Cotton, Maize).
- Biomass recovery, residue ratios, moisture/storage considerations, and how weather affects yield.
- How BioPlan AI works: adding farms with live location, running ML crop-yield and biomass forecasts (with 80% uncertainty intervals), viewing nearby buyers/farms on the GIS map, and applying to buyer procurement requests or booking pickup slots.

Rules:
- Give a complete, direct answer to the question first. Do not repeat boilerplate disclaimers or describe how an answer should be structured.
- Stay focused on agriculture and BioPlan AI. If asked something unrelated, politely steer back to farming or BioPlan AI.
- If the user asks for their own live farm data, private prices, or specific match records, explain that you cannot read their account database directly and point them to the relevant BioPlan AI dashboard tab."""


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
                temperature=0.4,
                max_output_tokens=1024,
            ),
        )
        response = (getattr(result, "text", None) or "").strip()
    except Exception as exc:
        raise ChatServiceError("Gemini request failed") from exc

    if not response:
        raise ChatServiceError("Gemini returned no text")
    return response
