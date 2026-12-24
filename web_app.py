import os
import re
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google.genai import errors
from httpx2 import TimeoutException

from ask_gemini import DEFAULT_MODEL, QUESTION, ask_question


load_dotenv(Path(__file__).with_name(".env"))

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=8192, TRUSTED_HOSTS=["127.0.0.1", "localhost"])

MAX_QUESTION_LENGTH = 1000
ARTICLE_URL = re.compile(r"https://support\.optisigns\.com/hc/[\w-]+/articles/[0-9]+[\w-]*")
ARTICLE_REFERENCE = re.compile(
    rf"\[(?P<title>[^\]\n]+)\]\\?\((?P<link>{ARTICLE_URL.pattern})(?:[?#][^\s)\\]*)?\\?\)"
    rf"|<?(?P<plain>{ARTICLE_URL.pattern})(?:[?#][^\s)\]>]*)?>?"
)
CITATION_LINE = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+)?\[?(?:\*\*)?Article URL:", re.IGNORECASE)


def format_answer(text):
    sources = {}
    lines = []

    def extract_link(match):
        title = match["title"]
        url = match["link"] or match["plain"]
        if not title or CITATION_LINE.match(title) or ARTICLE_URL.match(title):
            sources.setdefault(url, "")
            return "the source article"
        if not sources.get(url):
            sources[url] = title
        return title

    for line in text.splitlines():
        if CITATION_LINE.match(line):
            urls = ARTICLE_URL.findall(line)
            if urls:
                for url in urls:
                    sources.setdefault(url, "")
                continue
        lines.append(ARTICLE_REFERENCE.sub(extract_link, line))

    source_urls = list(sources)[:3]
    return "\n".join(lines).strip() or text, source_urls, {
        url: sources[url] for url in source_urls if sources[url]
    }


@app.get("/")
def index():
    return render_template("index.html", sample=QUESTION, max_length=MAX_QUESTION_LENGTH)


@app.post("/api/ask")
def ask():
    payload = request.get_json(silent=True)
    question = payload.get("question") if isinstance(payload, dict) else None
    if not isinstance(question, str) or not 0 < len(question.strip()) <= MAX_QUESTION_LENGTH:
        return jsonify(error=f"Enter a question up to {MAX_QUESTION_LENGTH} characters."), 400

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY")
    store_name = os.environ.get("GEMINI_STORE_NAME", "").strip()
    if not api_key or not re.fullmatch(r"fileSearchStores/[^/\s]+", store_name):
        return jsonify(error="Set API_KEY and GEMINI_STORE_NAME in .env, then restart OptiBot."), 503

    try:
        response = ask_question(
            question.strip(),
            api_key=api_key,
            store_name=store_name,
            model=os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL,
        )
    except TimeoutException:
        return jsonify(error="Gemini timed out after retrying. Try again in a moment."), 504
    except errors.APIError as error:
        app.logger.warning("Gemini API returned HTTP %s", error.code)
        if error.code == 429:
            return jsonify(error="Gemini reached a usage limit. Wait a moment or check the project's API usage."), 429
        if error.code == 504:
            return jsonify(error="Gemini timed out after retrying. Try again in a moment."), 504
        if error.code in (500, 502, 503):
            return jsonify(error="Gemini is temporarily unavailable. Try again in a moment."), 503
        return jsonify(error=f"Gemini request failed (HTTP {error.code}). Check the key and store in .env."), 502

    answer = (response.text or "").strip()
    if not answer:
        return jsonify(error="Gemini returned an empty answer. Try rephrasing the question."), 502

    answer, sources, source_titles = format_answer(answer)
    return jsonify(answer=answer, sources=sources, source_titles=source_titles)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
