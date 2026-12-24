import json
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote
from urllib.request import urlopen

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter


ARTICLES_API_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles"
ARTICLE_LIST_URL = f"{ARTICLES_API_URL}.json?per_page=30"
YOUTUBE_ARTICLE_ID = 360051014713
ARTICLE_LIMIT = 30
OUTPUT_DIR = Path(__file__).with_name("articles")


def fetch_json(url):
    with urlopen(url, timeout=15) as response:
        return json.load(response)


class ArticleMarkdownConverter(MarkdownConverter):
    def process_tag(self, node, parent_tags=None):
        markdown = super().process_tag(node, parent_tags)
        anchor_id = node.get("id") or (node.get("name") if node.name == "a" else None)
        if anchor_id in self.options["fragment_targets"]:
            return f'\n\n<a id="{escape(anchor_id, quote=True)}"></a>\n\n{markdown}'
        return markdown


def convert_body(html):
    soup = BeautifulSoup(html, "html.parser")
    for element in soup.select("script, style, nav, [role='navigation'], .advertisement, [data-ad]"):
        element.decompose()

    # Keep the original destination of links that jump within an article.
    fragment_targets = {unescape(unquote(link["href"][1:])) for link in soup.select('a[href^="#"]')}
    converter = ArticleMarkdownConverter(heading_style="ATX", fragment_targets=fragment_targets)
    return converter.convert_soup(soup).strip()


def article_markdown(article):
    body = convert_body(article.get("body") or "")
    if not body:
        return None
    return f"# {article['title']}\n\nArticle URL: {article['html_url']}\n\n{body}\n"


def fetch_article(article_id):
    return fetch_json(f"{ARTICLES_API_URL}/{article_id}.json")["article"]


def collect_articles():
    articles = {}
    next_page = ARTICLE_LIST_URL

    while next_page and len(articles) < ARTICLE_LIMIT:
        page = fetch_json(next_page)

        for article in page["articles"]:
            article_id = article["id"]
            if article_id in articles or not article.get("body"):
                continue
            markdown = article_markdown(article)
            if markdown:
                articles[article_id] = markdown
            if len(articles) == ARTICLE_LIMIT:
                break

        next_page = page.get("next_page")

    if len(articles) < ARTICLE_LIMIT:
        raise SystemExit(f"Expected at least {ARTICLE_LIMIT} articles.")

    if YOUTUBE_ARTICLE_ID not in articles:
        markdown = article_markdown(fetch_article(YOUTUBE_ARTICLE_ID))
        if not markdown:
            raise SystemExit("The YouTube article has no content to save.")
        articles[YOUTUBE_ARTICLE_ID] = markdown

    return articles


def main():
    articles = collect_articles()
    OUTPUT_DIR.mkdir(exist_ok=True)
    for index, (article_id, markdown) in enumerate(articles.items(), start=1):
        (OUTPUT_DIR / f"{article_id}.md").write_bytes(markdown.encode("utf-8"))
        print(f"[{index}/{len(articles)}] {article_id}.md")
    print(f"Saved {len(articles)} articles to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
