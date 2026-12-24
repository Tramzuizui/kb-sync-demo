import os
from getpass import getpass

from google import genai
from google.genai import errors, types


SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""
QUESTION = "How do I add a YouTube video?"
DEFAULT_MODEL = "gemini-3.1-flash-lite"
API_VERSION = "v1beta"


def ask_question(question, *, api_key, store_name, model):
    search_tool = types.Tool(file_search=types.FileSearch(file_search_store_names=[store_name]))
    config = types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, tools=[search_tool])
    http_options = types.HttpOptions(
        api_version=API_VERSION,
        timeout=20_000,
        retry_options=types.HttpRetryOptions(
            attempts=2,
            initial_delay=1,
            http_status_codes=[502, 503, 504],
        ),
    )

    with genai.Client(api_key=api_key, http_options=http_options) as client:
        return client.models.generate_content(model=model, contents=question, config=config)


def main():
    store_name = input("Store name (fileSearchStores/...): ").strip()
    if not store_name.startswith("fileSearchStores/") or not store_name.removeprefix(
        "fileSearchStores/"
    ):
        raise SystemExit("Copy the full fileSearchStores/... value from the upload output.")

    api_key = os.environ.get("GEMINI_API_KEY") or getpass("Gemini API key: ").strip()
    if not api_key:
        raise SystemExit("A Gemini API key is required.")

    model = os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
    try:
        response = ask_question(QUESTION, api_key=api_key, store_name=store_name, model=model)
    except errors.APIError as error:
        raise SystemExit(f"Gemini {model} ({API_VERSION}) returned {error.code}: {error.message}") from None

    if not response.text:
        raise SystemExit("Gemini did not return a text answer.")

    print(f"\nModel: {model}\nQuestion: {QUESTION}\n\n{response.text}")

    grounding = response.candidates[0].grounding_metadata if response.candidates else None
    if grounding and grounding.grounding_chunks is not None:
        retrieved = sum(chunk.retrieved_context is not None for chunk in grounding.grounding_chunks)
        print(f"\nFile Search chunks returned for this question: {retrieved}")


if __name__ == "__main__":
    main()
