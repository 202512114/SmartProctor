"""
In-memory MongoDB test double and Flask test client helpers for SmartProctor unit tests.
Allows testing Flask blueprints offline without a live MongoDB server or port 5000.
"""
import copy
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ["MONGO_URI"] = "mongodb://localhost:27017/smartproctor"
os.environ.setdefault("SECRET_KEY", "test-secret-key")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _matches_filter(doc, query):
    if not query:
        return True
    for key, condition in query.items():
        value = doc.get(key)
        if isinstance(condition, dict):
            if "$in" in condition:
                if value not in condition["$in"]:
                    return False
            if "$regex" in condition:
                pattern = condition["$regex"]
                if value is None or not re.search(pattern, str(value)):
                    return False
        else:
            if value != condition:
                return False
    return True


def _apply_projection(doc, projection):
    copied = copy.deepcopy(doc)
    if not projection:
        return copied
    if projection.get("_id") == 0 and len(projection) == 1:
        copied.pop("_id", None)
        return copied
    includes = {k for k, v in projection.items() if v and k != "_id"}
    if includes:
        result = {}
        if projection.get("_id", 1) != 0 and "_id" in copied:
            result["_id"] = copied["_id"]
        for k in includes:
            if k in copied:
                result[k] = copied[k]
        return result
    for k, v in projection.items():
        if v == 0:
            copied.pop(k, None)
    return copied


class FakeCursor:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, key, direction=1):
        reverse = direction == -1
        self._docs.sort(key=lambda d: str(d.get(key, "")), reverse=reverse)
        return self

    def limit(self, count):
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
    def __init__(self):
        self._docs = []
        self._counter = 0

    def find_one(self, query=None, projection=None, sort=None):
        matches = [d for d in self._docs if _matches_filter(d, query or {})]
        if sort:
            key, direction = sort[0]
            matches.sort(key=lambda d: str(d.get(key, "")), reverse=(direction == -1))
        if not matches:
            return None
        return _apply_projection(matches[0], projection)

    def find(self, query=None, projection=None):
        matches = [
            _apply_projection(d, projection)
            for d in self._docs
            if _matches_filter(d, query or {})
        ]
        return FakeCursor(matches)

    def insert_one(self, doc):
        self._counter += 1
        stored = copy.deepcopy(doc)
        if "_id" not in stored:
            from bson import ObjectId
            stored["_id"] = ObjectId()
        self._docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    def update_one(self, query, update):
        for doc in self._docs:
            if _matches_filter(doc, query):
                if "$set" in update:
                    for k, v in update["$set"].items():
                        doc[k] = copy.deepcopy(v)
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    def delete_one(self, query):
        for idx, doc in enumerate(self._docs):
            if _matches_filter(doc, query):
                del self._docs[idx]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    def delete_many(self, query):
        before = len(self._docs)
        self._docs = [d for d in self._docs if not _matches_filter(d, query)]
        return SimpleNamespace(deleted_count=before - len(self._docs))

    def count_documents(self, query=None):
        return sum(1 for d in self._docs if _matches_filter(d, query or {}))


class FakeDatabase:
    def __init__(self):
        self.users = FakeCollection()
        self.admins = FakeCollection()
        self.students = FakeCollection()
        self.exams = FakeCollection()
        self.questions = FakeCollection()
        self.exam_attempts = FakeCollection()
        self.answers = FakeCollection()
        self.proctoring_logs = FakeCollection()
        self.results = FakeCollection()
        self.notifications = FakeCollection()
        self.activity_logs = FakeCollection()

    def __getitem__(self, name):
        if not hasattr(self, name):
            setattr(self, name, FakeCollection())
        return getattr(self, name)


def create_test_app():
    """Return (flask_app, test_client, fake_db) wired to an isolated in-memory FakeDatabase."""
    import app as backend_app

    fake_db = FakeDatabase()
    backend_app.app.config["TESTING"] = True
    backend_app.app.config["SECRET_KEY"] = "test-secret-key"
    backend_app.app.mongo = SimpleNamespace(db=fake_db)
    return backend_app.app, backend_app.app.test_client(), fake_db


def register_and_login(client, name, email, password, role):
    """Register a user and return (response_json, bearer_headers)."""
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password, "role": role},
    )
    data = resp.get_json()
    headers = {"Authorization": f"Bearer {data['token']}"}
    return data, headers
