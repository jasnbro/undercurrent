"""An approved plan, as stored. Never edited; restoring one makes a new revision."""

from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints, model_validator

from .plan import Plan
from .proposal import RevisionNumber
from .types import Model

# users.id from shared/undercurrent-identity.
UserId = Annotated[str, StringConstraints(min_length=1, max_length=32)]


class Revision(Model):
    revision_id: UUID
    budget_id: UUID
    owner_id: UserId
    number: RevisionNumber
    approved_at: AwareDatetime
    approved_by: UserId
    restored_from: RevisionNumber | None = Field(default=None, description="Set when this restores an older one.")
    plan: Plan

    @model_validator(mode="after")
    def _restores_an_earlier_one(self) -> Self:
        if self.restored_from is not None and self.restored_from >= self.number:
            raise ValueError("restored_from must be an earlier revision")
        return self
