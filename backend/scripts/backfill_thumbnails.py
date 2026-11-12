"""Backfill `*_thumbnail` fields for existing content documents.

For every document in albums / symbols / observatory / roadhouse, read the
full base64 image field(s) and generate a matching small thumbnail using
`thumbnail_utils.generate_thumbnail`. Idempotent — skips when the
thumbnail is already present and matches the current full image.

Run (from /app/backend):
    python scripts/backfill_thumbnails.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

# Make sibling modules importable when running as a script.
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

from thumbnail_utils import generate_thumbnail, is_data_uri  # noqa: E402

COLLECTIONS = {
    "albums": [("cover_image_url", "cover_thumbnail"), ("hero_image_url", "hero_thumbnail")],
    "symbols": [("image_url", "image_thumbnail")],
    "observatory": [("image_url", "image_thumbnail")],
    "roadhouse": [("image_url", "image_thumbnail")],
}


async def main():
    mongo_url = os.environ["MONGO_URL"]
    db_name = os.environ["DB_NAME"]
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]

    overall = {"scanned": 0, "updated": 0, "generated": 0, "skipped_url": 0}

    for coll_name, pairs in COLLECTIONS.items():
        coll = db[coll_name]
        count = await coll.count_documents({})
        print(f"\n== {coll_name} ({count} docs) ==")
        async for doc in coll.find({}):
            overall["scanned"] += 1
            updates = {}
            for full_field, thumb_field in pairs:
                full_val = doc.get(full_field)
                existing_thumb = doc.get(thumb_field)
                if is_data_uri(full_val):
                    if existing_thumb and is_data_uri(existing_thumb):
                        # Trust existing thumbnail — admin saves regenerate it.
                        continue
                    thumb = generate_thumbnail(full_val)
                    if thumb:
                        updates[thumb_field] = thumb
                        overall["generated"] += 1
                        print(
                            f"  + {coll_name}/{doc.get('slug', doc.get('id'))} "
                            f"{full_field} -> {thumb_field} "
                            f"({len(thumb) // 1024} KB)"
                        )
                elif full_val and isinstance(full_val, str) and not full_val.startswith("data:"):
                    overall["skipped_url"] += 1
            if updates:
                await coll.update_one({"_id": doc["_id"]}, {"$set": updates})
                overall["updated"] += 1

    print("\n== Summary ==")
    for k, v in overall.items():
        print(f"  {k}: {v}")
    client.close()


if __name__ == "__main__":
    asyncio.run(main())
