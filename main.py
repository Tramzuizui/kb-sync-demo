import os
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError

from google import genai
from google.genai import errors, types

from scrape_articles import article_markdown, collect_articles, fetch_article
from upload_gemini import upload_article


def list_article_documents(client, store_name):
    documents_by_id = defaultdict(list)
    for document in client.file_search_stores.documents.list(parent=store_name):
        match = re.fullmatch(r"([0-9]+)\.md", document.display_name or "")
        if match:
            documents_by_id[int(match[1])].append(document)
    return documents_by_id


def remove_old_documents(client, documents, keep_name=None):
    for document in documents:
        if not document.name or document.name == keep_name:
            continue
        try:
            client.file_search_stores.documents.delete(name=document.name, config={"force": True})
        except errors.APIError as error:
            if error.code != 404:
                raise


def sync_article(client, store_name, path, content, previous):
    digest = sha256(content).hexdigest()
    if any(document.state == types.DocumentState.STATE_PENDING for document in previous):
        return "pending"

    for document in previous:
        if document.state != types.DocumentState.STATE_ACTIVE:
            continue
        if any(
            item.key == "content_sha256" and item.string_value == digest
            for item in document.custom_metadata or []
        ):
            remove_old_documents(client, previous, keep_name=document.name)
            return "skipped"

    path.write_bytes(content)
    upload_article(client, store_name, path, content_hash=digest)
    remove_old_documents(client, previous)
    return "updated" if previous else "added"


def synchronize(client, store_name):
    previous_by_id = list_article_documents(client, store_name)
    articles = collect_articles()
    counts = Counter()

    # Keep checking previously indexed articles after they leave the latest page.
    for article_id in sorted(previous_by_id.keys() - articles.keys()):
        try:
            markdown = article_markdown(fetch_article(article_id))
        except HTTPError as error:
            if error.code not in (404, 410):
                raise
            markdown = None
        if markdown:
            articles[article_id] = markdown
        else:
            counts["unavailable"] += 1
            print(f"Article unavailable on Zendesk: {article_id}", flush=True)

    with TemporaryDirectory(prefix="optibot-") as temp_dir:
        for article_id, markdown in articles.items():
            path = Path(temp_dir) / f"{article_id}.md"
            result = sync_article(
                client, store_name, path, markdown.encode("utf-8"), previous_by_id.get(article_id, []),
            )
            counts[result] += 1
            print(f"{result}: {path.name}", flush=True)

    print(
        f"added={counts['added']} updated={counts['updated']} skipped={counts['skipped']} "
        f"pending={counts['pending']} unavailable={counts['unavailable']}",
        flush=True,
    )
    print("Gemini File Search manages chunking; indexed chunk count is not reported by the API.")
    if counts["pending"]:
        raise SystemExit("Some documents are still indexing. Run again after Gemini finishes.")


def main():
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY")
    store_name = os.environ.get("GEMINI_STORE_NAME", "").strip()
    if not api_key or not re.fullmatch(r"fileSearchStores/[^/\s]+", store_name):
        raise SystemExit("Set API_KEY (or GEMINI_API_KEY) and GEMINI_STORE_NAME before running.")

    try:
        with genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta")) as client:
            synchronize(client, store_name)
    except errors.APIError as error:
        raise SystemExit(f"Gemini returned {error.code}: {error.message}") from None
    except HTTPError as error:
        raise SystemExit(f"Zendesk returned {error.code}: {error.reason}") from None


if __name__ == "__main__":
    main()
