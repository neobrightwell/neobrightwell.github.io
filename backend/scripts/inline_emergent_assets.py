"""One-time migration: walk every document in every content collection and
replace any URL pointing at Emergent's asset CDN with an inline base64 data
URI. Result: the database has zero external dependencies on Emergent, and
any subsequent JSON backup is truly portable to any host.

Safe to re-run — already-inlined data URIs are skipped.

Usage:
    cd /app/backend && python scripts/inline_emergent_assets.py
"""
from __future__ import annotations

import asyncio
import base64
import mimetypes
import os
import sys

import httpx
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

# Load env from the parent backend directory
HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, os.pardir, ".env"))

EMERGENT_HOSTS = (
    "customer-assets.emergentagent.com",
    "assets.emergent.sh",
)
CONTENT_COLLECTIONS = [
    "albums",
    "library",
    "symbols",
    "roadhouse",
    "observatory",
    "page_content",
]


def looks_like_emergent_url(v) -> bool:
    return isinstance(v, str) and any(host in v for host in EMERGENT_HOSTS) and v.startswith("http")


async def fetch_as_data_uri(client: httpx.AsyncClient, url: str) -> str | None:
    try:
        r = await client.get(url, follow_redirects=True, timeout=30)
        r.raise_for_status()
    except Exception as exc:
        print(f"  ! could not fetch {url}: {exc}")
        return None
    mime = r.headers.get("content-type", "").split(";")[0].strip()
    if not mime or mime == "application/octet-stream":
        guessed, _ = mimetypes.guess_type(url)
        mime = guessed or "image/jpeg"
    b64 = base64.b64encode(r.content).decode()
    return f"data:{mime};base64,{b64}"


async def transform(value, client, stats):
    """Recursively walk a JSON-ish value; rewrite any Emergent URL to a data URI."""
    if looks_like_emergent_url(value):
        stats["found"] += 1
        data_uri = await fetch_as_data_uri(client, value)
        if data_uri:
            stats["replaced"] += 1
            print(f"  ✓ inlined {value[:80]}… ({len(data_uri) // 1024} KB)")
            return data_uri
        stats["failed"] += 1
        return value  # leave original URL on failure so nothing gets silently lost
    if isinstance(value, list):
        return [await transform(v, client, stats) for v in value]
    if isinstance(value, dict):
        return {k: await transform(v, client, stats) for k, v in value.items()}
    return value


async def main() -> int:
    mongo_url = os.environ.get("MONGO_URL")
    db_name = os.environ.get("DB_NAME")
    if not mongo_url or not db_name:
        print("MONGO_URL / DB_NAME not set", file=sys.stderr)
        return 1

    client_mongo = AsyncIOMotorClient(mongo_url)
    db = client_mongo[db_name]
    stats = {"found": 0, "replaced": 0, "failed": 0, "docs_updated": 0}

    async with httpx.AsyncClient() as http_client:
        for coll_name in CONTENT_COLLECTIONS:
            docs = await db[coll_name].find({}, {"_id": 0}).to_list(10000)
            print(f"\n== {coll_name}: scanning {len(docs)} document(s) ==")
            for doc in docs:
                before = {k: v for k, v in doc.items()}
                new_doc = await transform(doc, http_client, stats)
                # Was anything changed?
                if new_doc != before:
                    # Use `id` as the key when present, else fall back to `slug`
                    keyfield = "id" if "id" in new_doc else "slug"
                    await db[coll_name].replace_one({keyfield: new_doc[keyfield]}, new_doc)
                    stats["docs_updated"] += 1

    print("\n===== Summary =====")
    print(f"  Emergent URLs found:    {stats['found']}")
    print(f"  Successfully inlined:   {stats['replaced']}")
    print(f"  Failed to fetch:        {stats['failed']}")
    print(f"  Documents updated:      {stats['docs_updated']}")
    client_mongo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
