import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from devtools import reembed_existing_chunks


class ReembedExistingChunksTests(unittest.IsolatedAsyncioTestCase):
    async def test_reembeds_all_pages_and_preserves_chunk_text(self):
        rows = [
            {
                "chunk_id": f"chunk-{index}",
                "source": "test",
                "text": f"Text {index}",
            }
            for index in range(101)
        ]
        query = MagicMock()
        query.order.return_value = query
        query.range.return_value = query
        query.execute.side_effect = [
            SimpleNamespace(data=rows[:100]),
            SimpleNamespace(data=rows[100:]),
        ]
        client = MagicMock()
        client.table.return_value.select.return_value = query

        async def make_vectors(texts):
            return [[0.1] * 384 for _ in texts]

        with (
            patch.object(reembed_existing_chunks.db, "connect", new_callable=AsyncMock),
            patch.object(
                reembed_existing_chunks.db,
                "get_client",
                return_value=client,
            ),
            patch.object(
                reembed_existing_chunks.db,
                "upsert_chunks",
                new_callable=AsyncMock,
            ) as upsert_chunks,
            patch.object(
                reembed_existing_chunks.db,
                "disconnect",
                new_callable=AsyncMock,
            ) as disconnect,
            patch.object(
                reembed_existing_chunks.embedding_service,
                "embed_texts",
                new_callable=AsyncMock,
                side_effect=make_vectors,
            ),
        ):
            processed = await reembed_existing_chunks.reembed_existing_chunks()

        self.assertEqual(processed, 101)
        self.assertEqual(upsert_chunks.await_count, 8)
        self.assertEqual(
            sum(len(call.args[0]) for call in upsert_chunks.await_args_list),
            101,
        )
        self.assertEqual(
            upsert_chunks.await_args_list[0].args[0][0]["text"],
            "Text 0",
        )
        self.assertEqual(
            len(upsert_chunks.await_args_list[-1].args[0][0]["embedding"]),
            384,
        )
        disconnect.assert_awaited_once()
