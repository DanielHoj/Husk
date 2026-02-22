from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ulid import ULID

WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(ULID())


@dataclass
class Idea:
    title: str
    body: str = ""
    id: str = field(default_factory=_new_id)
    status: str | None = None
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    @property
    def tags_json(self) -> str:
        return json.dumps(self.tags)

    @classmethod
    def from_row(cls, row: dict) -> Idea:
        tags = json.loads(row.get("tags") or "[]")
        return cls(
            id=row["id"],
            title=row["title"],
            body=row.get("body", ""),
            status=row.get("status"),
            tags=tags,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "status": self.status,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def extract_wiki_links(self) -> list[str]:
        return WIKI_LINK_RE.findall(self.body)
