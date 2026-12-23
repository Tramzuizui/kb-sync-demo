# Knowledge sync demo

Python scrapes the OptiSigns Help Center, writes Markdown, and syncs it to a Gemini File Search store. The daily run checks the 30 articles returned by Zendesk, the YouTube guide, and previously indexed articles outside that set.

## Setup and local run

1. Install with `python -m pip install -r requirements.txt`.
2. Run `python scrape_articles.py` to write Markdown, then `python upload_gemini.py` to create and populate a store if needed.
3. Run `python ask_gemini.py` with the store name and API key to check the YouTube answer and its source link.

For the scheduled job, copy `.env.sample` to `.env` and fill in `API_KEY` and `GEMINI_STORE_NAME`. Then run:

```sh
docker build -t knowledge-sync .
docker run --rm --env-file .env knowledge-sync
```

The job stores a SHA-256 hash of each Markdown file in Gemini document metadata. It skips matching files and indexes a changed file before removing the previous version. Files from the interactive uploader that lack a hash are indexed once by the daily job. If an existing article becomes unavailable, the job reports it and keeps its previous version. Gemini manages chunking and embedding with its defaults. The job logs file counts because the document API does not report the total indexed chunk count.

## Daily run and evidence

The GitHub Actions workflow runs at 01:17 UTC (08:17 in Vietnam). Set the repository secret `GEMINI_API_KEY` and variable `GEMINI_STORE_NAME`, then run **Daily knowledge sync** manually once under **Actions**. The run logs show counts for added, updated, skipped, pending and unavailable articles.

[Verified GitHub Actions run](https://github.com/Tramzuizui/kb-sync-demo/actions/runs/51402084985/job/158823792294) — 31 unchanged articles skipped, with zero pending or unavailable.

Assistant screenshot is pending capture.
