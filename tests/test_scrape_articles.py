import unittest
from unittest.mock import patch

import scrape_articles as scraper


class ScraperTests(unittest.TestCase):
    def test_markdown_preserves_article_structure_and_removes_page_chrome(self):
        source = """
        <nav><a href="/menu">Menu</a></nav>
        <div class="advertisement">Advertisement</div>
        <h2 id="RestoreItems">Restore Items</h2>
        <p><a href="#RestoreItems">Jump</a> or <a href="../guides">read more</a>.</p>
        <pre><code>print('hello')</code></pre>
        """

        markdown = scraper.convert_body(source)

        self.assertIn("## Restore Items", markdown)
        self.assertIn('<a id="RestoreItems"></a>', markdown)
        self.assertIn("[Jump](#RestoreItems)", markdown)
        self.assertIn("[read more](../guides)", markdown)
        self.assertIn("```\nprint('hello')\n```", markdown)
        self.assertNotIn("Menu", markdown)
        self.assertNotIn("Advertisement", markdown)

    def test_double_encoded_fragment_keeps_its_destination(self):
        source = '<a href="#Provisioning&amp;amp;WiFi">WiFi</a><h2 id="Provisioning&amp;WiFi">WiFi setup</h2>'

        markdown = scraper.convert_body(source)

        self.assertIn("[WiFi](#Provisioning&amp;WiFi)", markdown)
        self.assertIn('<a id="Provisioning&amp;WiFi"></a>', markdown)

    def test_collects_across_pages_and_includes_the_demo_article(self):
        def article(article_id, body="<p>Example</p>"):
            return {"id": article_id, "title": "Guide", "html_url": f"https://example.com/{article_id}", "body": body}

        pages = [
            {"articles": [article(1), article(2, None)], "next_page": "next"},
            {"articles": [article(1), article(3)], "next_page": None},
        ]
        with (
            patch.object(scraper, "ARTICLE_LIMIT", 2),
            patch.object(scraper, "fetch_json", side_effect=pages),
            patch.object(scraper, "fetch_article", return_value=article(scraper.YOUTUBE_ARTICLE_ID)),
        ):
            articles = scraper.collect_articles()

        self.assertEqual(list(articles), [1, 3, scraper.YOUTUBE_ARTICLE_ID])
        self.assertIn("Article URL: https://example.com/3", articles[3])
