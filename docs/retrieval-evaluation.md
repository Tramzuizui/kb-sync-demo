# Retrieval evaluation

The local snapshot has 31 English Markdown articles and about 50,735 body words. Length ranges from 494 to 4,552 words, with a median of 1,454 words. Twenty-three articles have at least 1,000 words, and the median article has 16 subheadings. Counts omit the file title, source metadata, Markdown link destinations, and HTML tags. They are approximate word counts, not token or chunk counts.

## Baseline observations

| Case | Body words | Expected article cited | Answer review |
| --- | ---: | --- | --- |
| Japan Earthquake refresh | 494 | Yes | Correct unit and playlist refresh behavior. |
| YouTube setup | 1,251 | Yes | Correct asset creation, video URL, save, and screen assignment. |
| Support account access | 798 | Yes | Correct troubleshooting purpose, view-only diagnostics, and approval for changes. The more complete observed answer also mentioned logging. |
| Grafana Cloud versus a public link | 4,552 | Yes on retry | Correct token comparison. Omitted the scheduled screenshot behavior for Grafana Cloud. The first request returned HTTP 504, so that attempt could not be scored. |

Default File Search chunking works as a baseline across these article lengths. Correct citation and complete answers are evaluated separately. The Grafana result does not identify the cause of the omission or establish that another chunking configuration would improve it. A comparison would use identical files and questions, the same Gemini model, and a separate store with one alternative chunking configuration.

## Reproduce

Generate the local Markdown using `python scrape_articles.py` and install `requirements-web.txt`. Run `python evaluate_retrieval.py --profile-only` for counts without credentials. For live evaluation, configure `.env` and run `python evaluate_retrieval.py` or `python evaluate_retrieval.py --case grafana`. The script checks expected article IDs and prints the expected facts for manual review. Model responses can vary between runs.
