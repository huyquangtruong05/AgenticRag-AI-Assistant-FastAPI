import unittest
from unittest.mock import patch

from app.services.embedding import EmbeddingService


class EmbeddingServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_document_embeddings_use_passage_prefix(self):
        service = EmbeddingService()
        with patch.object(service, "_encode", return_value=[[0.0] * 384]) as encode:
            result = await service.embed_texts(["A document"])

        self.assertEqual(len(result[0]), 384)
        encode.assert_called_once_with(["passage: A document"])

    async def test_query_embedding_uses_query_prefix(self):
        service = EmbeddingService()
        with patch.object(service, "_encode", return_value=[[0.0] * 384]) as encode:
            result = await service.embed_query("A question")

        self.assertEqual(len(result), 384)
        encode.assert_called_once_with(["query: A question"])
