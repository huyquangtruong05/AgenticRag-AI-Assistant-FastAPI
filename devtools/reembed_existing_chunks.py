"""Rebuild every stored chunk embedding with the configured local model."""

import asyncio
import logging
from typing import Any, Dict, List

from app.config.database import db
from app.services.embedding import embedding_service

logger = logging.getLogger(__name__)
PAGE_SIZE = 100
BATCH_SIZE = 16


async def reembed_existing_chunks() -> int:
    await db.connect()
    try:
        client = db.get_client(admin=True)
        offset = 0
        processed = 0

        while True:
            response = (
                client.table("rag_chunks")
                .select("chunk_id,source,text")
                .order("chunk_id")
                .range(offset, offset + PAGE_SIZE - 1)
                .execute()
            )
            rows: List[Dict[str, Any]] = response.data or []
            if not rows:
                break

            for start in range(0, len(rows), BATCH_SIZE):
                batch = rows[start : start + BATCH_SIZE]
                vectors = await embedding_service.embed_texts(
                    [row["text"] for row in batch]
                )
                chunks = [
                    {**row, "embedding": vector}
                    for row, vector in zip(batch, vectors)
                ]
                await db.upsert_chunks(chunks)
                processed += len(chunks)
                logger.info("Re-embedded %s stored chunks", processed)

            offset += len(rows)
            if len(rows) < PAGE_SIZE:
                break

        return processed
    finally:
        await db.disconnect()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    total = asyncio.run(reembed_existing_chunks())
    print(f"Re-embedded {total} chunks.")
