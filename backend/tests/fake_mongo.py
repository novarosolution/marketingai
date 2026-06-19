"""In-memory MongoDB fake for flow integration tests."""

from __future__ import annotations

from typing import Any

from bson import ObjectId


class InsertResult:
    def __init__(self, inserted_id: ObjectId):
        self.inserted_id = inserted_id


class UpdateResult:
    def __init__(self, modified_count: int = 1):
        self.modified_count = modified_count
        self.matched_count = modified_count


class FakeCursor:
    def __init__(self, docs: list[dict]):
        self._docs = docs
        self._sort: list[tuple[str, int]] | None = None
        self._limit: int | None = None

    def sort(self, key, direction=None):
        if isinstance(key, list):
            self._sort = key
        else:
            self._sort = [(key, direction or 1)]
        return self

    def limit(self, n: int):
        self._limit = n
        return self

    async def to_list(self, length: int | None = None):
        docs = list(self._docs)
        if self._sort:
            for field, direction in reversed(self._sort):
                docs.sort(key=lambda d: d.get(field) or "", reverse=direction < 0)
        cap = self._limit or length or len(docs)
        return docs[:cap]

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration from None


class FakeCollection:
    def __init__(self):
        self.docs: dict[str, dict] = {}

    def _oid(self, doc_id) -> str:
        return str(doc_id)

    async def insert_one(self, doc: dict) -> InsertResult:
        oid = doc.get("_id") or ObjectId()
        stored = {**doc, "_id": oid}
        self.docs[str(oid)] = stored
        return InsertResult(oid)

    async def insert_many(self, docs: list[dict]):
        for doc in docs:
            await self.insert_one(doc)

    async def find_one(self, query: dict) -> dict | None:
        for doc in self.docs.values():
            if self._matches(doc, query):
                return doc
        return None

    def find(self, query: dict | None = None):
        query = query or {}
        matched = [d for d in self.docs.values() if self._matches(d, query)]
        return FakeCursor(matched)

    async def update_one(self, query: dict, update: dict) -> UpdateResult:
        doc = await self.find_one(query)
        if not doc:
            return UpdateResult(0)
        if "$set" in update:
            doc.update(update["$set"])
        if "$inc" in update:
            for k, v in update["$inc"].items():
                doc[k] = doc.get(k, 0) + v
        if "$addToSet" in update:
            for k, v in update["$addToSet"].items():
                if isinstance(v, dict) and "$each" in v:
                    existing = doc.setdefault(k, [])
                    for item in v["$each"]:
                        if item not in existing:
                            existing.append(item)
                elif v not in doc.setdefault(k, []):
                    doc[k].append(v)
        return UpdateResult(1)

    async def update_many(self, query: dict, update: dict) -> UpdateResult:
        count = 0
        for doc in list(self.docs.values()):
            if self._matches(doc, query):
                await self.update_one({"_id": doc["_id"]}, update)
                count += 1
        return UpdateResult(count)

    async def find_one_and_update(self, query: dict, update: dict, return_document=False):
        doc = await self.find_one(query)
        if not doc:
            return None
        await self.update_one(query, update)
        return await self.find_one({"_id": doc["_id"]})

    async def count_documents(self, query: dict) -> int:
        return len([d for d in self.docs.values() if self._matches(d, query)])

    async def delete_one(self, query: dict) -> UpdateResult:
        doc = await self.find_one(query)
        if doc:
            del self.docs[str(doc["_id"])]
            return UpdateResult(1)
        return UpdateResult(0)

    async def delete_many(self, query: dict) -> UpdateResult:
        to_del = [str(d["_id"]) for d in self.docs.values() if self._matches(d, query)]
        for k in to_del:
            del self.docs[k]
        return UpdateResult(len(to_del))

    def _matches(self, doc: dict, query: dict) -> bool:
        for key, val in query.items():
            if key == "$or":
                if not any(self._matches(doc, clause) for clause in val):
                    return False
                continue
            if key == "_id":
                if isinstance(val, dict) and "$in" in val:
                    if doc.get("_id") not in val["$in"]:
                        return False
                elif doc.get("_id") != val and str(doc.get("_id")) != str(val):
                    return False
                continue
            if isinstance(val, dict):
                if "$in" in val:
                    if doc.get(key) not in val["$in"]:
                        return False
                elif "$ne" in val:
                    if doc.get(key) == val["$ne"]:
                        return False
                elif "$lte" in val:
                    if not (doc.get(key) is not None and doc.get(key) <= val["$lte"]):
                        return False
                continue
            if doc.get(key) != val:
                return False
        return True


class FakeDB:
    """Minimal Motor-like database for flow tests."""

    def __init__(self):
        self.contacts = FakeCollection()
        self.activities = FakeCollection()
        self.deals = FakeCollection()
        self.pipelines = FakeCollection()
        self.workflows = FakeCollection()
        self.workflow_enrollments = FakeCollection()
        self.lead_scoring_config = FakeCollection()
        self.invoices = FakeCollection()
        self.clients = FakeCollection()
        self.users = FakeCollection()
        self.campaigns = FakeCollection()
        self.strategies = FakeCollection()
        self.content = FakeCollection()
        self.social_posts = FakeCollection()
        self.social_accounts = FakeCollection()
        self.brand_kits = FakeCollection()
        self.custom_dashboards = FakeCollection()
        self.tasks = FakeCollection()
        self.flow_logs = FakeCollection()
        self.referrals = FakeCollection()
        self.notifications = FakeCollection()
        self.insights = FakeCollection()
        self.briefings = FakeCollection()
        self.ai_proposals = FakeCollection()
        self.scheduled_reports = FakeCollection()
        self.segments = FakeCollection()
        self.forms = FakeCollection()

    def __getattr__(self, name: str):
        col = FakeCollection()
        setattr(self, name, col)
        return col
