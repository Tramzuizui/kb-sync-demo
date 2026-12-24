import argparse
import os
import re
from pathlib import Path
from statistics import median

from google.genai import errors
from httpx2 import TimeoutException

from ask_gemini import DEFAULT_MODEL, ask_question
from web_app import format_answer


ARTICLES_DIR = Path(__file__).with_name("articles")
CASES = {
    "earthquake": (
        "What unit is the Refresh Interval in the Japan Earthquake app, and when does it refresh in a playlist?",
        "53095698149011",
        "The interval is measured in seconds. In a playlist, the app refreshes each time it loads.",
    ),
    "youtube": (
        "How do I add a YouTube video?",
        "360051014713",
        "Create the YouTube app under Files/Assets, paste the URL, save the asset, and assign it to a screen.",
    ),
    "access": (
        "Why might your team access my account?",
        "53216900345875",
        "Support or device diagnostics, read-only diagnostics by default, approval for changes, and logged access.",
    ),
    "grafana": (
        "Compare how an OptiSigns screen displays a Grafana Cloud dashboard and a public Grafana dashboard link. "
        "Which one requires a service account token?",
        "55447693635731",
        "Grafana Cloud requires a token and displays a periodically refreshed screenshot. A public link requires "
        "no token and displays the public dashboard.",
    ),
}


def profile_articles():
    counts = {}
    heading_counts = []
    for path in sorted(ARTICLES_DIR.glob("*.md")):
        _, _, body = path.read_text(encoding="utf-8").partition("\n")
        heading_counts.append(len(re.findall(r"^#{2,6} ", body, re.MULTILINE)))
        body = re.sub(r"^Article URL:.*$", "", body, flags=re.MULTILINE)
        body = re.sub(r"!?\[([^\]]*)\]\([^\n)]*\)", r"\1", body)
        body = re.sub(r"<[^>]+>", "", body)
        counts[path.stem] = len(re.findall(r"\b\w+(?:['’-]\w+)*\b", body))

    if not counts:
        raise SystemExit("Run scrape_articles.py first to profile the local Markdown corpus.")

    sizes = list(counts.values())
    print(f"Articles: {len(sizes)} | Body words: {sum(sizes):,}")
    print(f"Words per article: min={min(sizes):,}, median={median(sizes):,g}, max={max(sizes):,}")
    print(f"Articles with at least 1,000 words: {sum(size >= 1000 for size in sizes)}")
    print(f"Median subheadings per article: {median(heading_counts):g}")
    return counts


def main():
    parser = argparse.ArgumentParser(description="Profile the corpus and run a small Gemini retrieval evaluation.")
    parser.add_argument("--profile-only", action="store_true", help="Measure local articles without calling Gemini.")
    parser.add_argument("--case", choices=CASES, help="Run one case instead of the full set.")
    args = parser.parse_args()
    counts = profile_articles()
    if args.profile_only:
        return

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY")
    store = os.environ.get("GEMINI_STORE_NAME", "").strip()
    if not api_key or not re.fullmatch(r"fileSearchStores/[^/\s]+", store):
        raise SystemExit("Set API_KEY and GEMINI_STORE_NAME in .env before evaluating retrieval.")

    model = os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
    print(f"\nModel: {model}")
    cases = [args.case] if args.case else CASES
    for name in cases:
        question, expected_id, expected_facts = CASES[name]
        print(f"\n[{name}] {question}", flush=True)
        print(f"Expected article: {expected_id} | Body words: {counts.get(expected_id, 'not in local snapshot')}")
        print(f"Expected facts: {expected_facts}")
        try:
            response = ask_question(question, api_key=api_key, store_name=store, model=model)
        except (errors.APIError, TimeoutException) as error:
            print(f"API error ({getattr(error, 'code', 'timeout')}); no answer to score.")
            continue

        answer, sources, _ = format_answer((response.text or "").strip())
        cited_ids = {url.rsplit("/", 1)[-1].split("-", 1)[0] for url in sources}
        print(f"Correct article cited: {'yes' if expected_id in cited_ids else 'no'}")
        print(f"Review the expected facts against this answer:\n{answer}")


if __name__ == "__main__":
    main()
