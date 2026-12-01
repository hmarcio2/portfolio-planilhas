"""Repositórios de Conversas REST e Relatórios Auditáveis (`conversations`)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select

from .base import new_uuid7
from .models import ConversationModel
from .session import DatabaseManager


class SqlAlchemyConversationRepository:
    """Adaptador PostgreSQL do `ConversationRepositoryPort` (sempre filtrado por `project_id`)."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def get_conversation(self, *, project_id: UUID, conversation_id: UUID) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = select(ConversationModel).where(
                ConversationModel.id == conversation_id,
                ConversationModel.project_id == project_id,
            )
            model = (await sess.execute(stmt)).scalar_one_or_none()
            if model is None:
                return None
            return {
                "id": model.id,
                "project_id": model.project_id,
                "messages": list(model.messages),
                "report_entries": list(model.report_entries),
                "created_at": model.created_at,
                "updated_at": model.updated_at,
            }

    async def append_turn(
        self,
        *,
        project_id: UUID,
        conversation_id: UUID | None,
        messages: list[dict[str, Any]],
        report_entry: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self._db.session() as sess:
            model: ConversationModel | None = None
            if conversation_id is not None:
                stmt = select(ConversationModel).where(
                    ConversationModel.id == conversation_id,
                    ConversationModel.project_id == project_id,
                )
                model = (await sess.execute(stmt)).scalar_one_or_none()
            if model is None:
                model = ConversationModel(
                    id=conversation_id or new_uuid7(),
                    project_id=project_id,
                    messages=list(messages),
                    report_entries=[report_entry] if report_entry else [],
                )
                sess.add(model)
            else:
                model.messages = [*list(model.messages), *messages]
                if report_entry is not None:
                    model.report_entries = [*list(model.report_entries), report_entry]
                model.updated_at = datetime.now(timezone.utc)
            await sess.commit()
            await sess.refresh(model)
            return {
                "id": model.id,
                "project_id": model.project_id,
                "messages": list(model.messages),
                "report_entries": list(model.report_entries),
                "created_at": model.created_at,
                "updated_at": model.updated_at,
            }


class InMemoryConversationRepository:
    """Adaptador em memória do `ConversationRepositoryPort` para testes rápidos."""

    def __init__(self) -> None:
        self.items: dict[UUID, dict[str, Any]] = {}

    async def get_conversation(self, *, project_id: UUID, conversation_id: UUID) -> dict[str, Any] | None:
        rec = self.items.get(conversation_id)
        if rec is None or rec["project_id"] != project_id:
            return None
        return {
            **rec,
            "messages": list(rec["messages"]),
            "report_entries": list(rec["report_entries"]),
        }

    async def append_turn(
        self,
        *,
        project_id: UUID,
        conversation_id: UUID | None,
        messages: list[dict[str, Any]],
        report_entry: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        existing = self.items.get(conversation_id) if conversation_id is not None else None
        if existing is None or existing["project_id"] != project_id:
            cid = conversation_id or new_uuid7()
            rec = {
                "id": cid,
                "project_id": project_id,
                "messages": list(messages),
                "report_entries": [report_entry] if report_entry else [],
                "created_at": now,
                "updated_at": now,
            }
            self.items[cid] = rec
            return {**rec, "messages": list(rec["messages"]), "report_entries": list(rec["report_entries"])}
        existing["messages"].extend(messages)
        if report_entry is not None:
            existing["report_entries"].append(report_entry)
        existing["updated_at"] = now
        return {**existing, "messages": list(existing["messages"]), "report_entries": list(existing["report_entries"])}
