import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.db_models import LineageEventModel
from app.schemas.enums import LineageEventType
from app.schemas.lineage import LineageEvent

logger = get_logger("syntera.services.lineage")


class LineageService:
    """Manages an append-only directed acyclic graph (DAG) of dataset lineage events."""

    def __init__(self) -> None:
        self._in_memory_log: list[LineageEvent] = []

    def record_event(
        self,
        dataset_id: str,
        event_type: LineageEventType,
        agent_name: str,
        operation: str,
        source_version_id: str | None = None,
        resulting_version_id: str | None = None,
        execution_id: str | None = None,
        parameters: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        db_session: Session | None = None,
    ) -> LineageEvent:
        """Records an immutable lineage event in both application memory and persistent database if session provided."""
        event_id = f"lineage_{uuid.uuid4().hex[:12]}"
        now = datetime.utcnow()

        event = LineageEvent(
            event_id=event_id,
            dataset_id=dataset_id,
            event_type=event_type,
            source_version_id=source_version_id,
            resulting_version_id=resulting_version_id,
            agent_name=agent_name,
            operation=operation,
            timestamp=now,
            execution_id=execution_id,
            parameters=parameters or {},
            metadata=metadata or {},
        )

        # Append-only in-memory storage
        self._in_memory_log.append(event)

        # Persist to DB if session provided
        if db_session:
            db_event = LineageEventModel(
                id=event_id,
                dataset_id=dataset_id,
                event_type=event_type.value,
                source_version_id=source_version_id,
                resulting_version_id=resulting_version_id,
                agent_name=agent_name,
                operation=operation,
                execution_id=execution_id,
                parameters_json=parameters or {},
                metadata_json=metadata or {},
                timestamp=now,
            )
            db_session.add(db_event)
            db_session.commit()

        logger.info(
            f"Recorded lineage event: {event_type.value} by {agent_name}",
            extra={
                "dataset_id": dataset_id,
                "event_id": event_id,
                "agent_name": agent_name,
                "operation": operation,
            },
        )
        return event

    def get_dataset_lineage(self, dataset_id: str, db_session: Session | None = None) -> list[LineageEvent]:
        """Retrieves chronological lineage events for a given dataset."""
        if db_session:
            records = (
                db_session.query(LineageEventModel)
                .filter(LineageEventModel.dataset_id == dataset_id)
                .order_by(LineageEventModel.timestamp.asc())
                .all()
            )
            return [
                LineageEvent(
                    event_id=r.id,
                    dataset_id=r.dataset_id,
                    event_type=LineageEventType(r.event_type),
                    source_version_id=r.source_version_id,
                    resulting_version_id=r.resulting_version_id,
                    agent_name=r.agent_name,
                    operation=r.operation,
                    timestamp=r.timestamp,
                    execution_id=r.execution_id,
                    parameters=r.parameters_json or {},
                    metadata=r.metadata_json or {},
                )
                for r in records
            ]
        return [e for e in self._in_memory_log if e.dataset_id == dataset_id]


# Global singleton instance
lineage_service = LineageService()
