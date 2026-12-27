"""Pydantic v2 validation schemas for My Arena (strictly owner-only)."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def _validate_iso_date(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    s = str(v).strip()
    if not DATE_RE.match(s):
        raise ValueError("Date must be formatted as YYYY-MM-DD.")
    return s


class ArenaSubjectCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = Field(default="#4f46e5", max_length=24)
    icon: str = Field(default="bi-journal-bookmark", max_length=40)
    sort_order: int = Field(default=0, ge=0, le=10000)

    @field_validator("color")
    @classmethod
    def check_color(cls, v: str) -> str:
        s = (v or "#4f46e5").strip()
        return s if COLOR_RE.match(s) else "#4f46e5"


class ArenaSubjectUpdateSchema(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = Field(default=None, max_length=24)
    icon: str | None = Field(default=None, max_length=40)
    sort_order: int | None = Field(default=None, ge=0, le=10000)
    archived: bool | None = None

    @field_validator("color")
    @classmethod
    def check_color(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s if COLOR_RE.match(s) else "#4f46e5"


class ArenaTopicCreateSchema(BaseModel):
    subject_id: int = Field(ge=1)
    parent_id: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=160)
    status: Literal["not_started", "in_progress", "mastered", "needs_review"] = "not_started"
    confidence: int = Field(default=3, ge=1, le=5)
    est_minutes: int | None = Field(default=None, ge=1, le=14400)
    notes: str = Field(default="", max_length=10000)
    sort_order: int = Field(default=0, ge=0, le=10000)


class ArenaTopicUpdateSchema(BaseModel):
    subject_id: int | None = Field(default=None, ge=1)
    parent_id: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    status: Literal["not_started", "in_progress", "mastered", "needs_review"] | None = None
    confidence: int | None = Field(default=None, ge=1, le=5)
    est_minutes: int | None = Field(default=None, ge=1, le=14400)
    notes: str | None = Field(default=None, max_length=10000)
    sort_order: int | None = Field(default=None, ge=0, le=10000)


class ArenaRoutineCreateSchema(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    recurrence: Literal["daily", "weekdays", "custom"] = "daily"
    days_mask: str = Field(default="0,1,2,3,4,5,6", max_length=32)
    est_minutes: int = Field(default=30, ge=1, le=240)
    priority: int = Field(default=2, ge=1, le=3)
    active: bool = True


class ArenaRoutineUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    recurrence: Literal["daily", "weekdays", "custom"] | None = None
    days_mask: str | None = Field(default=None, max_length=32)
    est_minutes: int | None = Field(default=None, ge=1, le=240)
    priority: int | None = Field(default=None, ge=1, le=3)
    active: bool | None = None


class ArenaTaskCreateSchema(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    date: str | None = Field(default=None, max_length=10)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    due_at: str | None = Field(default=None, max_length=32)
    est_minutes: int | None = Field(default=None, ge=1, le=600)
    priority: int = Field(default=2, ge=1, le=3)
    status: Literal["todo", "doing", "done", "skipped"] = "todo"
    sort_order: int = Field(default=0, ge=0, le=10000)
    notes: str = Field(default="", max_length=5000)
    smart_parse: bool = True

    @field_validator("date")
    @classmethod
    def check_date(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaTaskUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    date: str | None = Field(default=None, max_length=10)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    due_at: str | None = Field(default=None, max_length=32)
    est_minutes: int | None = Field(default=None, ge=0, le=600)
    actual_minutes: int | None = Field(default=None, ge=0, le=1440)
    priority: int | None = Field(default=None, ge=1, le=3)
    status: Literal["todo", "doing", "done", "skipped"] | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=5000)
    clear_subject: bool = False
    clear_topic: bool = False

    @field_validator("date")
    @classmethod
    def check_date(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaTaskReorderSchema(BaseModel):
    ordered_ids: list[int] = Field(min_length=1, max_length=500)


class ArenaCarryOverSchema(BaseModel):
    from_date: str | None = Field(default=None, max_length=10)
    to_date: str | None = Field(default=None, max_length=10)
    task_ids: list[int] | None = Field(default=None, max_length=200)

    @field_validator("from_date", "to_date")
    @classmethod
    def check_dates(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaTimerStartSchema(BaseModel):
    task_id: int | None = Field(default=None, ge=1)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    source: Literal["timer", "pomodoro"] = "timer"
    note: str = Field(default="", max_length=300)


class ArenaTimeLogCreateSchema(BaseModel):
    task_id: int | None = Field(default=None, ge=1)
    subject_id: int | None = Field(default=None, ge=1)
    topic_id: int | None = Field(default=None, ge=1)
    source: Literal["timer", "pomodoro", "manual", "exam"] = "manual"
    minutes: int = Field(ge=1, le=240)
    local_date: str | None = Field(default=None, max_length=10)
    note: str = Field(default="", max_length=300)

    @field_validator("local_date")
    @classmethod
    def check_local_date(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaGoalCreateSchema(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    why: str = Field(default="", max_length=400)
    category: str = Field(default="Exam", max_length=40)
    target_date: str | None = Field(default=None, max_length=10)
    metric_type: Literal["manual", "tests_completed", "questions_solved", "study_hours", "accuracy_pct", "avg_score"] = "manual"
    target_value: float = Field(default=100.0, gt=0.0, le=100000.0)
    current_value: float = Field(default=0.0, ge=0.0, le=100000.0)
    milestones: list[str] = Field(default_factory=list, max_length=25)

    @field_validator("target_date")
    @classmethod
    def check_td(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaGoalUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    why: str | None = Field(default=None, max_length=400)
    category: str | None = Field(default=None, max_length=40)
    target_date: str | None = Field(default=None, max_length=10)
    metric_type: Literal["manual", "tests_completed", "questions_solved", "study_hours", "accuracy_pct", "avg_score"] | None = None
    target_value: float | None = Field(default=None, gt=0.0, le=100000.0)
    current_value: float | None = Field(default=None, ge=0.0, le=100000.0)
    status: Literal["active", "achieved", "parked"] | None = None

    @field_validator("target_date")
    @classmethod
    def check_td(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaMilestoneCreateSchema(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    sort_order: int = Field(default=0, ge=0, le=1000)


class ArenaMilestoneUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)


class ArenaAffirmationCreateSchema(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    pinned: bool = False
    active: bool = True


class ArenaAffirmationUpdateSchema(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=400)
    pinned: bool | None = None
    active: bool | None = None


class ArenaVisionCreateSchema(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    caption: str = Field(default="", max_length=300)
    image_key: str | None = Field(default=None, max_length=120)
    image_url: str | None = Field(default=None, max_length=300)
    sort_order: int = Field(default=0, ge=0, le=1000)


class ArenaVisionUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    caption: str | None = Field(default=None, max_length=300)
    image_key: str | None = Field(default=None, max_length=120)
    image_url: str | None = Field(default=None, max_length=300)
    sort_order: int | None = Field(default=None, ge=0, le=1000)


class ArenaDailyNoteUpsertSchema(BaseModel):
    local_date: str | None = Field(default=None, max_length=10)
    title: str = Field(default="", max_length=160)
    content_md: str = Field(default="", max_length=20000)
    mood: int | None = Field(default=None, ge=1, le=5)
    energy: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list, max_length=20)
    linked_error_ids: list[int] = Field(default_factory=list, max_length=50)
    attachments: list[dict[str, Any]] = Field(default_factory=list, max_length=20)

    @field_validator("local_date")
    @classmethod
    def check_ld(cls, v: str | None) -> str | None:
        return _validate_iso_date(v)


class ArenaSyncOpSchema(BaseModel):
    op_id: str = Field(min_length=1, max_length=64)
    kind: Literal["task_create", "task_patch", "task_delete", "note_upsert", "timelog_create", "affirmation_repeat"]
    target_id: int | None = Field(default=None, ge=1)
    payload: dict[str, Any] = Field(default_factory=dict)


class ArenaSyncBatchSchema(BaseModel):
    ops: list[ArenaSyncOpSchema] = Field(default_factory=list, max_length=200)

