# Knowledge sync demo

Python scrapes the OptiSigns Help Center, writes Markdown, and syncs it to a Gemini File Search store. The daily run checks the 30 articles returned by Zendesk, the YouTube guide, and previously indexed articles outside that set.

## Setup and local run

1. Install with `python -m pip install -r requirements.txt`.
2. Run `python scrape_articles.py` to write Markdown, then `python upload_gemini.py` to create and populate a store if needed.
3. Run `python ask_gemini.py` with the store name and API key to check the YouTube answer and its source link.

Run the scraper and sync tests with `python -m unittest discover -s tests -v`. They use fixtures and mock Gemini calls, so no API key is needed.

To audit the full Markdown corpus against Zendesk, install `requirements-audit.txt` and run `python audit_scrape.py` after scraping. The verified run passed 31/31 files, checking headings, relative links, working anchors, code blocks, and page chrome.

For the local web demo, fill in `.env` as described below, run `python -m pip install -r requirements-web.txt` and `python web_app.py`, then open [OptiBot](http://127.0.0.1:5000). The sample question uses the same Gemini File Search store as the terminal demo.

For the scheduled job, copy `.env.sample` to `.env` and fill in `API_KEY` and `GEMINI_STORE_NAME`. Then run:

```sh
docker build -t knowledge-sync .
docker run --rm --env-file .env knowledge-sync
```

The job stores a SHA-256 hash in each document's metadata, skips matches, and indexes replacements before removing old versions. Gemini uses default chunking with `gemini-embedding-001`. We verified 31 active documents. The total indexed chunk count is unavailable through the File Search API. See the [retrieval evaluation](docs/retrieval-evaluation.md) for the chunking rationale, four test cases, and reproduction steps.

## Daily run and evidence

The GitHub Actions workflow runs at 01:17 UTC (08:17 in Vietnam). Set the repository secret `GEMINI_API_KEY` and variable `GEMINI_STORE_NAME`, then run **Daily knowledge sync** manually once under **Actions**. The run logs show counts for added, updated, skipped, pending and unavailable articles.

[Verified GitHub Actions run](https://github.com/Tramzuizui/kb-sync-demo/actions/runs/51402084985/job/158823792294) — 31 unchanged articles skipped, with zero pending or unavailable.

**Assistant sanity check.** The screenshot shows the local UI answering the required YouTube question against the same API-populated store that the daily job updates. A run against that store inside Google AI Studio Playground remains unverified. See the [verification notes](docs/retrieval-evaluation.md#google-ai-studio-and-api-verification) for the reason and how to reproduce the API check.

<img src="docs/optibot-youtube.png" alt="OptiBot answers the YouTube setup question and links to the original OptiSigns guide" width="640">
