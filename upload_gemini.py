import os
from getpass import getpass
from pathlib import Path
from time import monotonic, sleep

from google import genai
from google.genai import errors, types


ARTICLES_DIR = Path(__file__).with_name("articles")


def upload_article(client, store_name, path, *, content_hash=None):
    config = {"display_name": path.name, "mime_type": "text/plain"}
    if content_hash is not None:
        config["custom_metadata"] = [{"key": "content_sha256", "string_value": content_hash}]
    operation = client.file_search_stores.upload_to_file_search_store(
        file=str(path),
        file_search_store_name=store_name,
        config=config,
    )
    deadline = monotonic() + 120
    while not operation.done:
        if monotonic() >= deadline:
            raise SystemExit(f"{path.name} is still being processed: {operation.name}")
        sleep(3)
        operation = client.operations.get(operation)

    if operation.error:
        raise SystemExit(f"Gemini could not index {path.name}: {operation.error}")


def main():
    paths = sorted(ARTICLES_DIR.glob("*.md"))
    if not paths:
        raise SystemExit("Run scrape_articles.py first to download the articles.")

    store_name = input("Existing store name (fileSearchStores/..., or Enter to create): ").strip()
    api_key = os.environ.get("GEMINI_API_KEY") or getpass("Gemini API key: ").strip()
    if not api_key:
        raise SystemExit("A Gemini API key is required.")

    uploaded = skipped = pending = 0
    try:
        with genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta")) as client:
            if not store_name:
                store = client.file_search_stores.create(config={"display_name": "OptiBot articles"})
                store_name = store.name
            print(f"Store: {store_name}", flush=True)

            documents = client.file_search_stores.documents.list(parent=store_name)
            indexed_names = set()
            pending_names = set()
            for document in documents:
                if document.state == types.DocumentState.STATE_PENDING:
                    pending_names.add(document.display_name)
                elif document.state != types.DocumentState.STATE_FAILED:
                    indexed_names.add(document.display_name)

            for path in paths:
                if path.name in indexed_names:
                    skipped += 1
                    print(f"Skipped existing file: {path.name}", flush=True)
                elif path.name in pending_names:
                    pending += 1
                    print(f"Still being indexed: {path.name}", flush=True)
                else:
                    upload_article(client, store_name, path)
                    uploaded += 1
                    print(f"Indexed: {path.name}", flush=True)
    except errors.APIError as error:
        raise SystemExit(f"Gemini returned {error.code}: {error.message}") from None

    print(f"Indexed this run: {uploaded}; skipped: {skipped}; pending: {pending}")


if __name__ == "__main__":
    main()
