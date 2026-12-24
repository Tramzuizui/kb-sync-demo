# Retrieval evaluation

## Google AI Studio and API verification

We did not find a selector for an existing File Search Store in the Google AI Studio Playground we tested. Attaching the YouTube article directly to a chat would test whether Gemini can answer from that attachment. The requirement to retrieve the article from the programmatically populated store needs a separate check.

We ran the required YouTube question with the task's system prompt through Gemini's File Search tool, using the same 31-document store populated by `upload_gemini.py` and maintained by the daily job. Both `ask_gemini.py` and the local UI use this query path. The [local demo screenshot](optibot-youtube.png) shows the answer and the link to the original article. The same-store check inside AI Studio remains unverified. [Gemini File Search guide](https://aistudio.google.com/docs/file-search)

## Chunking strategy and what we can measure

We retained Gemini File Search's default chunking with `gemini-embedding-001` as a baseline before tuning. The Markdown conversion preserves headings and source URLs so the source material retains its section structure and attribution. The store API reported **31 active documents**. It exposes document counts and ingest size. The aggregate indexed chunk count is unavailable. Setting a custom chunk size or overlap would change the indexing configuration while leaving that reporting limitation in place. The terminal demo reports retrieved chunks when Gemini returns them for a question. That number applies to the individual query. [Store API fields](https://aistudio.google.com/api-reference/file-search/file-search-stores#Resource:FileSearchStore) · [Chunking configuration](https://aistudio.google.com/docs/file-search#chunking-configuration)

The local snapshot has 31 English Markdown articles and about 50,735 body words. Length ranges from 494 to 4,552 words, with a median of 1,454 words. Twenty-three articles have at least 1,000 words, and the median article has 16 subheadings. Counts omit the file title, source metadata, Markdown link destinations, and HTML tags. The figures measure approximate word counts.

## Baseline observations

| Case | Body words | Expected article cited | Answer review |
| --- | ---: | --- | --- |
| Japan Earthquake refresh | 494 | Yes | Correct unit and playlist refresh behavior. |
| YouTube setup | 1,251 | Yes | Correct asset creation, video URL, save, and screen assignment. |
| Support account access | 798 | Yes | Correct troubleshooting purpose, view-only diagnostics, and approval for changes. The more complete observed answer also mentioned logging. |
| Grafana Cloud versus a public link | 4,552 | Yes on retry | Correct token comparison. Omitted the scheduled screenshot behavior for Grafana Cloud. The first request returned HTTP 504, so that attempt could not be scored. |

The expected source was cited in each case with a completed response. The longest-article case still missed a fact, so we report citation accuracy and answer completeness separately. A controlled comparison would hold the files, questions, and Gemini model constant while varying chunking in a separate store. The current results support keeping the baseline for these cases and leave the effect of a different chunking strategy unmeasured.

## Reproduce

Generate the local Markdown using `python scrape_articles.py` and install `requirements-web.txt`. Run `python evaluate_retrieval.py --profile-only` for counts without credentials. For live evaluation, configure `.env` and run `python evaluate_retrieval.py` or `python evaluate_retrieval.py --case grafana`. The script checks expected article IDs and prints the expected facts for manual review. Model responses can vary between runs.
