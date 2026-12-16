import re
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator


class Row(BaseModel):
    priority: Literal["P1", "P2", "P3", "P4"]
    incident: str
    ci: str = ""
    status: str
    next_action: str = ""
    assignee: str = ""
    state: Literal["open", "resolved"] = "open"
    root_cause: str = ""
    fix: str = ""

    @field_validator("incident")
    @classmethod
    def check_incident(cls, v):
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3,4}\d{5,10}", v):
            raise ValueError("Incident number should look like INC0012345")
        return v

    @model_validator(mode="after")
    def check_rest(self):
        if not self.ci.strip():
            raise ValueError("Configuration item (service name) is required")
        if not self.assignee.strip():
            raise ValueError("Assigned To is required")
        if self.state == "resolved" and not (self.root_cause.strip() and self.fix.strip()):
            raise ValueError("Root cause and fix are required when resolving")
        return self


class ShiftIn(BaseModel):
    rows: list[Row]

    @model_validator(mode="after")
    def no_duplicates(self):
        nums = [r.incident for r in self.rows]
        if len(nums) != len(set(nums)):
            raise ValueError("Same incident number appears twice in this shift")
        return self
