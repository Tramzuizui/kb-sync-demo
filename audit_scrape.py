import re
from collections import Counter
from html import unescape
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

from scrape_articles import ARTICLE_LIMIT, ARTICLE_LIST_URL, OUTPUT_DIR, fetch_article, fetch_json


PAGE_CHROME = "nav, [role='navigation'], .advertisement, [data-ad], script, style"
HEADINGS = "h1, h2, h3, h4, h5, h6"
PARSER = MarkdownIt("commonmark").enable("table")


def normalized_text(element):
    return " ".join(element.get_text().split())


def heading_counts(document):
    return Counter((tag.name, normalized_text(tag)) for tag in document.select(HEADINGS))


def relative_links(document):
    links = Counter()
    for tag in document.select("a[href], img[src]"):
        value = tag.get("href") or tag.get("src") or ""
        # Zendesk injects empty permalink icons into headings. They are page controls.
        if tag.has_attr("data-heading-content") and value.startswith("#") and not tag.get_text(strip=True):
            continue
        target = urlsplit(value)
        if value and not target.scheme and not target.netloc:
            value = unquote(value)
            links[unescape(value) if value.startswith("#") else value] += 1
    return links


def targets(document):
    return {tag["id"] for tag in document.select("[id]")} | {
        tag["name"] for tag in document.select("a[name]")
    }


def audit_article(article, markdown):
    original = BeautifulSoup(article.get("body") or "", "html.parser")
    chrome_text = []
    for node in original.select(PAGE_CHROME):
        if node.parent is not None:
            if node.name not in {"script", "style"}:
                chrome_text.append(normalized_text(node))
            node.decompose()

    rendered = BeautifulSoup(PARSER.render(markdown), "html.parser")
    issues = []
    if not markdown.startswith(f"# {article['title']}\n\nArticle URL: {article['html_url']}\n"):
        issues.append("missing or different title/source header")

    expected_headings = heading_counts(original)
    expected_headings["h1", " ".join(BeautifulSoup(article["title"], "html.parser").get_text().split())] += 1
    for (level, title), count in (expected_headings - heading_counts(rendered)).items():
        issues.append(f"lost heading ({level}, {count}): {title}")

    expected_links = relative_links(original)
    for link, count in (expected_links - relative_links(rendered)).items():
        issues.append(f"lost relative link ({count}): {link}")

    original_fragments = {link[1:] for link in expected_links if link.startswith("#") and len(link) > 1}
    for anchor in sorted((original_fragments & targets(original)) - targets(rendered)):
        issues.append(f"lost working anchor: #{anchor}")

    source_code = Counter(tag.get_text().strip("\n") for tag in original.select("pre"))
    output_code = Counter(tag.get_text().strip("\n") for tag in rendered.select("pre"))
    missing_code = sum((source_code - output_code).values())
    if missing_code:
        issues.append(f"lost or changed code blocks: {missing_code}")

    clean_text = normalized_text(original)
    rendered_text = normalized_text(rendered)
    for text in chrome_text:
        if text and text not in clean_text and text in rendered_text:
            issues.append(f"page chrome carried over: {text[:80]}")
    if rendered.select_one(PAGE_CHROME):
        issues.append("page chrome markup remains in rendered Markdown")

    return issues, sum(expected_headings.values()), sum(expected_links.values()), sum(source_code.values())


def main():
    paths = sorted(OUTPUT_DIR.glob("*.md"))
    if len(paths) < ARTICLE_LIMIT:
        raise SystemExit(f"Expected at least {ARTICLE_LIMIT} Markdown files. Run scrape_articles.py first.")

    first_page = fetch_json(ARTICLE_LIST_URL)
    source_by_id = {article["id"]: article for article in first_page["articles"]}
    counts = Counter()
    for path in paths:
        if not re.fullmatch(r"[0-9]+", path.stem):
            print(f"FAIL {path.name}: expected a numeric Zendesk article ID")
            counts["failed"] += 1
            continue
        article_id = int(path.stem)
        source = source_by_id.get(article_id) or fetch_article(article_id)
        issues, headings, links, code = audit_article(source, path.read_text(encoding="utf-8"))
        counts.update(headings=headings, links=links, code=code)
        if issues:
            counts["failed"] += 1
            print(f"FAIL {path.name} ({source['title']})")
            for issue in issues:
                print(f"  - {issue}")

    print(
        f"Articles: {len(paths)} | Passed: {len(paths) - counts['failed']} | Failed: {counts['failed']} | "
        f"Headings: {counts['headings']} | Relative links: {counts['links']} | Code blocks: {counts['code']}"
    )
    return int(counts["failed"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
