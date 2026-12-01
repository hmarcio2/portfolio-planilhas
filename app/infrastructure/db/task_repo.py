"""Repositórios de Tasks do protocolo Google A2A (`a2a_tasks` · PostgreSQL e In-Memory)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select

from app.domain import A2ATaskState

from .base import new_uuid7
from .models import A2ATaskModel
from .session import DatabaseManager


def _serialize_task(m: A2ATaskModel) -> dict[str, Any]:
    return {
        "id": m.id,
        "project_id": m.project_id,
        "context_id": m.context_id,
        "state": m.state,
        "request_payload": dict(m.request_payload),
        "artifacts": list(m.artifacts),
        "error_id": m.error_id,
        "created_at": m.created_at,
        "updated_at": m.updated_at,
    }


class SqlAlchemyTaskRepository:
    """Adaptador PostgreSQL do `TaskRepositoryPort` (sempre filtrado por `project_id`)."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def create_task(
        self,
        *,
        project_id: UUID,
        context_id: str | None,
        request_payload: dict[str, Any],
        state: A2ATaskState = A2ATaskState.SUBMITTED,
    ) -> dict[str, Any]:
        async with self._db.session() as sess:
            model = A2ATaskModel(
                project_id=project_id,
                context_id=context_id,
                state=state.value if isinstance(state, A2ATaskState) else str(state),
                request_payload=request_payload,
                artifacts=[],
            )
            sess.add(model)
            await sess.commit()
            await sess.refresh(model)
            return _serialize_task(model)

    async def get_task(self, *, project_id: UUID, task_id: UUID) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = select(A2ATaskModel).where(
                A2ATaskModel.id == task_id,
                A2ATaskModel.project_id == project_id,
            )
            model = (await sess.execute(stmt)).scalar_one_or_none()
            return _serialize_task(model) if model is not None else None

    async def update_task(
        self,
        *,
        project_id: UUID,
        task_id: UUID,
        state: A2ATaskState,
        artifacts: list[dict[str, Any]] | None = None,
        error_id: str | None = None,
    ) -> dict[str, Any] | None:
        async with self._db.session() as sess:
            stmt = select(A2ATaskModel).where(
                A2ATaskModel.id == task_id,
                A2ATaskModel.project_id == project_id,
            )
            model = (await sess.execute(stmt)).scalar_one_or_none()
            if model is None:
                return None
            model.state = state.value if isinstance(state, A2ATaskState) else str(state)
            if artifacts is not None:
                model.artifacts = list(artifacts)
            if error_id is not None:
                model.error_id = error_id
            model.updated_at = datetime.now(timezone.utc)
            await sess.commit()
            await sess.refresh(model)
            return _serialize_task(model)


class InMemoryTaskRepository:
    """Adaptador em memória do `TaskRepositoryPort` para testes unitários."""

    def __init__(self) -> None:
        self.items: dict[UUID, dict[str, Any]] = {}

    async def create_task(
        self,
        *,
        project_id: UUID,
        context_id: str | None,
        request_payload: dict[str, Any],
        state: A2ATaskState = A2ATaskState.SUBMITTED,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        tid = new_uuid7()
        rec = {
            "id": tid,
            "project_id": project_id,
            "context_id": context_id,
            "state": state.value if isinstance(state, A2ATaskState) else str(state),
            "request_payload": dict(request_payload),
            "artifacts": [],
            "error_id": None,
            "created_at": now,
            "updated_at": now,
        }
        self.items[tid] = rec
        return dict(rec)

    async def get_task(self, *, project_id: UUID, task_id: UUID) -> dict[str, Any] | None:
        rec = self.items.get(task_id)
        if rec is None or rec["project_id"] != project_id:
            return None
        return dict(rec)

    async def update_task(
        self,
        *,
        project_id: UUID,
        task_id: UUID,
        state: A2ATaskState,
        artifacts: list[dict[str, Any]] | None = None,
        error_id: str | None = None,
    ) -> dict[str, Any] | None:
        rec = self.items.get(task_id)
        if rec is None or rec["project_id"] != project_id:
            return None
        rec["state"] = state.value if isinstance(state, A2ATaskState) else str(state)
        if artifacts is not None:
            rec["artifacts"] = list(artifacts)
        if error_id is not None:
            rec["error_id"] = error_id
        rec["updated_at"] = datetime.now(timezone.utc)
        return dict(rec)
