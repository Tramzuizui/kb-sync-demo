import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from google.genai import types

from main import sync_article


class SyncTests(unittest.TestCase):
    store = "fileSearchStores/test"
    content = b"# New content\n"

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "1.md"
        self.client = Mock()
        self.delete = self.client.file_search_stores.documents.delete

    def article_document(self, content, state=types.DocumentState.STATE_ACTIVE):
        return types.Document(
            name=f"{self.store}/documents/old",
            display_name=self.path.name,
            state=state,
            custom_metadata=[types.CustomMetadata(key="content_sha256", string_value=sha256(content).hexdigest())],
        )

    @patch("main.upload_article")
    def test_new_article_is_uploaded(self, upload):
        self.assertEqual(sync_article(self.client, self.store, self.path, self.content, []), "added")
        upload.assert_called_once_with(
            self.client, self.store, self.path, content_hash=sha256(self.content).hexdigest(),
        )
        self.assertEqual(self.path.read_bytes(), self.content)
        self.delete.assert_not_called()

    @patch("main.upload_article")
    def test_unchanged_article_is_skipped(self, upload):
        previous = [self.article_document(self.content)]
        self.assertEqual(sync_article(self.client, self.store, self.path, self.content, previous), "skipped")
        upload.assert_not_called()
        self.delete.assert_not_called()

    @patch("main.upload_article")
    def test_changed_article_is_indexed_before_deleting_previous_version(self, upload):
        previous = [self.article_document(b"old")]
        upload.side_effect = lambda *args, **kwargs: self.delete.assert_not_called()

        self.assertEqual(sync_article(self.client, self.store, self.path, self.content, previous), "updated")

        upload.assert_called_once()
        self.delete.assert_called_once_with(name=previous[0].name, config={"force": True})

    @patch("main.upload_article", side_effect=RuntimeError("Indexing failed"))
    def test_failed_upload_keeps_previous_version(self, upload):
        previous = [self.article_document(b"old")]
        with self.assertRaisesRegex(RuntimeError, "Indexing failed"):
            sync_article(self.client, self.store, self.path, self.content, previous)
        upload.assert_called_once()
        self.delete.assert_not_called()

    @patch("main.upload_article")
    def test_pending_article_is_not_uploaded_again(self, upload):
        previous = [self.article_document(self.content, types.DocumentState.STATE_PENDING)]
        self.assertEqual(sync_article(self.client, self.store, self.path, self.content, previous), "pending")
        upload.assert_not_called()
        self.delete.assert_not_called()
