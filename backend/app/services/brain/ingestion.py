"""Document ingestion — chunk, embed, dedupe, and index into Novaro Brain."""

from __future__ import annotations

import hashlib
import logging
import re
from datetime import date
from typing import Any, Literal

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.common import utc_now
from app.services.brain.extract import extract_text, guess_source_type
from app.services.brain.knowledge import delete_knowledge, store_knowledge
from app.utils.crud import parse_object_id, serialize_doc

logger = logging.getLogger(__name__)

MAX_FILE_BYTES = 12 * 1024 * 1024
MAX_STORED_TEXT = 400_000

from app.services.context_retrieval.constants import (
    CHUNK_OVERLAP_CHARS,
    CHUNK_TARGET_CHARS,
    MIN_CHUNK_CHARS,
)

CHUNK_SIZE = CHUNK_TARGET_CHARS
CHUNK_OVERLAP = CHUNK_OVERLAP_CHARS


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def chunk_text(text: str, *, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Paragraph- and sentence-aware chunks for sharper retrieval."""
    cleaned = re.sub(r"\r\n?", "\n", text.strip())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    # Prefer paragraph boundaries, then sentence boundaries
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    chunks: list[str] = []
    buf = ""

    def flush_buffer() -> None:
        nonlocal buf
        piece = buf.strip()
        if len(piece) >= MIN_CHUNK_CHARS:
            chunks.append(piece)
        buf = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            if buf:
                flush_buffer()
            # Long paragraph — sentence split, then sliding window fallback
            sentences = re.split(r"(?<=[.!?])\s+", para)
            if len(sentences) <= 1:
                start = 0
                while start < len(para):
                    end = min(start + chunk_size, len(para))
                    piece = para[start:end].strip()
                    if len(piece) >= MIN_CHUNK_CHARS:
                        chunks.append(piece)
                    if end >= len(para):
                        break
                    start = max(end - overlap, start + 1)
                continue
            sent_buf = ""
            for sent in sentences:
                if not sent.strip():
                    continue
                if len(sent_buf) + len(sent) + 1 <= chunk_size:
                    sent_buf = f"{sent_buf} {sent}".strip() if sent_buf else sent.strip()
                else:
                    if sent_buf:
                        chunks.append(sent_buf)
                    sent_buf = sent.strip() if len(sent.strip()) >= MIN_CHUNK_CHARS else sent.strip()
            if sent_buf and len(sent_buf) >= MIN_CHUNK_CHARS:
                chunks.append(sent_buf)
            continue

        if len(buf) + len(para) + 2 <= chunk_size:
            buf = f"{buf}\n\n{para}".strip() if buf else para
        else:
            flush_buffer()
            buf = para
    flush_buffer()

    if not chunks:
        # Fallback: sliding window
        start = 0
        length = len(cleaned)
        while start < length:
            end = min(start + chunk_size, length)
            if end < length:
                break_at = cleaned.rfind(". ", start, end)
                if break_at > start + 200:
                    end = break_at + 1
            piece = cleaned[start:end].strip()
            if len(piece) >= MIN_CHUNK_CHARS:
                chunks.append(piece)
            if end >= length:
                break
            start = max(end - overlap, start + 1)

    return chunks


async def _delete_document_chunks(db: AsyncIOMotorDatabase, document_id: ObjectId) -> int:
    rows = await db.brain_knowledge.find({"documentId": document_id}).to_list(5000)
    for row in rows:
        await delete_knowledge(db, str(row["_id"]))
    return len(rows)


async def ingest_document_bytes(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    filename: str,
    content: bytes,
    mime_type: str = "",
    client_id: str | None = None,
    scope: Literal["global", "client"] = "global",
    source_type: str | None = None,
    document_date: str | None = None,
    tags: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {MAX_FILE_BYTES // (1024 * 1024)}MB limit",
        )
    if not content.strip():
        raise HTTPException(status_code=400, detail="Empty file")

    team_oid = parse_object_id(team_id)
    client_oid = parse_object_id(client_id) if client_id and client_id != "global" else None
    if scope == "client" and not client_oid:
        raise HTTPException(status_code=400, detail="clientId required for client-scoped documents")

    digest = content_hash(content)
    dup_filt: dict[str, Any] = {
        "teamId": team_oid,
        "contentHash": digest,
        "status": {"$ne": "deleted"},
    }
    if client_oid:
        dup_filt["clientId"] = client_oid
    else:
        dup_filt["clientId"] = None

    existing = await db.brain_documents.find_one(dup_filt)
    if existing and not force:
        return {
            "documentId": str(existing["_id"]),
            "chunkCount": existing.get("chunkCount", 0),
            "deduplicated": True,
            "filename": existing.get("filename"),
        }

    text = extract_text(content, filename, mime_type)
    if not text.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from file. Try .txt, .md, .csv, .pdf, or .docx.",
        )

    stored_text = text[:MAX_STORED_TEXT]
    chunks = chunk_text(stored_text)
    if not chunks:
        raise HTTPException(status_code=400, detail="No indexable content after chunking")

    now = utc_now()
    src_type = source_type or guess_source_type(filename)
    doc = {
        "teamId": team_oid,
        "clientId": client_oid,
        "scope": scope,
        "filename": filename,
        "mimeType": mime_type or "",
        "fileSize": len(content),
        "sourceType": src_type,
        "contentHash": digest,
        "textContent": stored_text,
        "status": "processing",
        "chunkCount": 0,
        "documentDate": document_date or date.today().isoformat(),
        "tags": tags or [],
        "excludeFromRag": False,
        "ingestedAt": now,
        "reindexedAt": None,
        "error": "",
    }
    if existing and force:
        await _delete_document_chunks(db, existing["_id"])
        await db.brain_documents.update_one({"_id": existing["_id"]}, {"$set": {**doc, "status": "processing"}})
        document_id = existing["_id"]
    else:
        result = await db.brain_documents.insert_one(doc)
        document_id = result.inserted_id

    title = filename
    date_label = doc["documentDate"]
    chunk_ids: list[str] = []

    try:
        for idx, chunk in enumerate(chunks):
            first_line = chunk.split("\n", 1)[0].strip()[:120]
            question = f"[{title} §{idx + 1}] {first_line}"
            sources = [
                {
                    "type": "document",
                    "documentId": str(document_id),
                    "title": title,
                    "date": date_label,
                    "chunkIndex": idx,
                }
            ]
            kid = await store_knowledge(
                db,
                team_id=team_id,
                client_id=str(client_oid) if client_oid else None,
                question=question,
                answer=chunk,
                kind="document",
                task_type="generic",
                quality="accepted",
                status="approved",
                sources=sources,
                tags=list(tags or []) + [src_type],
                verified=True,
                manual=True,
                document_id=str(document_id),
                chunk_index=idx,
                source_title=title,
                source_date=date_label,
            )
            chunk_ids.append(kid)

        await db.brain_documents.update_one(
            {"_id": document_id},
            {
                "$set": {
                    "status": "indexed",
                    "chunkCount": len(chunk_ids),
                    "reindexedAt": utc_now(),
                }
            },
        )
    except Exception as exc:
        logger.exception("Document indexing failed")
        await db.brain_documents.update_one(
            {"_id": document_id},
            {"$set": {"status": "failed", "error": str(exc)[:300]}},
        )
        raise HTTPException(status_code=500, detail="Indexing failed") from exc

    return {
        "documentId": str(document_id),
        "chunkCount": len(chunk_ids),
        "deduplicated": False,
        "filename": filename,
        "chunkIds": chunk_ids[:5],
    }


async def ingest_pasted_text(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    text: str,
    title: str = "Pasted document",
    client_id: str | None = None,
    scope: Literal["global", "client"] = "global",
    document_date: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    payload = text.encode("utf-8")
    filename = f"{title}.txt" if not title.endswith(".txt") else title
    return await ingest_document_bytes(
        db,
        team_id=team_id,
        filename=filename,
        content=payload,
        mime_type="text/plain",
        client_id=client_id,
        scope=scope,
        source_type="paste",
        document_date=document_date,
        force=force,
    )


async def reindex_document(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    document_id: str,
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    doc = await db.brain_documents.find_one(
        {"_id": parse_object_id(document_id), "teamId": team_oid, "status": {"$ne": "deleted"}}
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    text = doc.get("textContent") or ""
    if not text.strip():
        raise HTTPException(status_code=400, detail="No stored text to re-index")

    await _delete_document_chunks(db, doc["_id"])
    chunks = chunk_text(text)
    chunk_ids: list[str] = []
    title = doc.get("filename", "Document")
    date_label = doc.get("documentDate") or date.today().isoformat()
    client_id = str(doc["clientId"]) if doc.get("clientId") else None

    for idx, chunk in enumerate(chunks):
        first_line = chunk.split("\n", 1)[0].strip()[:120]
        question = f"[{title} §{idx + 1}] {first_line}"
        sources = [
            {
                "type": "document",
                "documentId": document_id,
                "title": title,
                "date": date_label,
                "chunkIndex": idx,
            }
        ]
        kid = await store_knowledge(
            db,
            team_id=team_id,
            client_id=client_id,
            question=question,
            answer=chunk,
            kind="document",
            quality="accepted",
            verified=True,
            manual=True,
            sources=sources,
            document_id=document_id,
            chunk_index=idx,
            source_title=title,
            source_date=date_label,
            exclude_from_auto=doc.get("excludeFromRag", False),
        )
        chunk_ids.append(kid)

    await db.brain_documents.update_one(
        {"_id": doc["_id"]},
        {"$set": {"chunkCount": len(chunk_ids), "reindexedAt": utc_now(), "status": "indexed"}},
    )
    return {"documentId": document_id, "chunkCount": len(chunk_ids)}


async def delete_document(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    document_id: str,
) -> None:
    team_oid = parse_object_id(team_id)
    oid = parse_object_id(document_id)
    doc = await db.brain_documents.find_one({"_id": oid, "teamId": team_oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    await _delete_document_chunks(db, oid)
    await db.brain_documents.update_one(
        {"_id": oid},
        {"$set": {"status": "deleted", "chunkCount": 0}},
    )


async def update_document_scope(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    document_id: str,
    scope: Literal["global", "client"] | None = None,
    client_id: str | None = None,
    exclude_from_rag: bool | None = None,
) -> dict[str, Any]:
    team_oid = parse_object_id(team_id)
    oid = parse_object_id(document_id)
    doc = await db.brain_documents.find_one({"_id": oid, "teamId": team_oid, "status": {"$ne": "deleted"}})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    update: dict[str, Any] = {}
    if scope is not None:
        update["scope"] = scope
    if client_id is not None:
        update["clientId"] = parse_object_id(client_id) if client_id and client_id != "global" else None
    if exclude_from_rag is not None:
        update["excludeFromRag"] = exclude_from_rag
        await db.brain_knowledge.update_many(
            {"documentId": oid},
            {"$set": {"excludeFromAuto": exclude_from_rag}},
        )
    if update:
        await db.brain_documents.update_one({"_id": oid}, {"$set": update})
    refreshed = await db.brain_documents.find_one({"_id": oid})
    return serialize_document(refreshed)


async def list_documents(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    client_id: str | None = None,
) -> list[dict[str, Any]]:
    team_oid = parse_object_id(team_id)
    filt: dict[str, Any] = {"teamId": team_oid, "status": {"$ne": "deleted"}}
    if client_id == "global":
        filt["clientId"] = None
    elif client_id:
        filt["clientId"] = parse_object_id(client_id)
    cursor = db.brain_documents.find(filt).sort("ingestedAt", -1).limit(100)
    docs = await cursor.to_list(100)
    return [serialize_document(d) for d in docs]


def serialize_document(doc: dict) -> dict[str, Any]:
    out = serialize_doc(doc) or {}
    out["id"] = out.get("_id")
    for key in ("ingestedAt", "reindexedAt"):
        if out.get(key):
            out[key] = str(out[key])
    return out
