from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.persistence.models import LineageRecordModel
from app.services.errors import AppendOnlyViolationError
from app.persistence.repositories._validation import require_non_empty


class LineageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def append_event(
        self,
        *,
        workflow_run_id,
        event_name: str,
        operation_name: str,
        operation_version: str,
        input_refs: list | None = None,
        output_refs: list | None = None,
        metadata: dict | None = None,
        event_version: int = 1,
    ) -> LineageRecordModel:
        sequence = (
            self.session.query(func.max(LineageRecordModel.sequence_number))
            .filter(LineageRecordModel.workflow_run_id == workflow_run_id)
            .scalar()
        )
        record = LineageRecordModel(
            workflow_run_id=workflow_run_id,
            sequence_number=(sequence or 0) + 1,
            event_name=require_non_empty(event_name, field_name="event_name"),
            operation_name=require_non_empty(operation_name, field_name="operation_name"),
            operation_version=require_non_empty(operation_version, field_name="operation_version"),
            input_refs=input_refs or [],
            output_refs=output_refs or [],
            event_metadata=metadata or {},
            event_version=event_version,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def list_for_workflow(self, workflow_run_id) -> list[LineageRecordModel]:
        return (
            self.session.query(LineageRecordModel)
            .filter(LineageRecordModel.workflow_run_id == workflow_run_id)
            .order_by(LineageRecordModel.sequence_number.asc())
            .all()
        )

    def update_event(self, *_args, **_kwargs) -> None:
        raise AppendOnlyViolationError("lineage_repository_is_append_only")

    def delete_event(self, *_args, **_kwargs) -> None:
        raise AppendOnlyViolationError("lineage_repository_is_append_only")
