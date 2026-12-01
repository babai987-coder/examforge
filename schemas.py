"""Pydantic request validation schemas for ExamForge REST API."""

from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class QuestionInput(BaseModel):
    number: int = Field(ge=1, le=999, default=1)
    question_type: Literal[
        "single_correct",
        "multiple_correct",
        "numerical",
        "true_false",
        "assertion_reason",
        "match_following",
        "passage",
        "fill_blank",
    ] = "single_correct"
    text: str = Field(default="", max_length=20000)
    options: dict[str, str] = Field(default_factory=dict)
    correct_option: str | None = Field(default=None, max_length=60)
    explanation: str = Field(default="", max_length=20000)
    subject: str = Field(default="General", max_length=100)
    topic: str = Field(default="General", max_length=100)
    difficulty: str | None = Field(default=None, max_length=20)
    passage: str | None = Field(default=None, max_length=20000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    image_path: str | None = Field(default=None, max_length=255)
    page_image_path: str | None = Field(default=None, max_length=255)
    is_snapshot: bool = False

    @model_validator(mode="after")
    def validate_mcq_options(self) -> "QuestionInput":
        if self.question_type in {"single_correct", "multiple_correct"} and not self.is_snapshot:
            present = sum(1 for k in ("A", "B", "C", "D") if str(self.options.get(k, "")).strip())
            if present < 2:
                raise ValueError(f"Question {self.number} must have at least 2 options (unless Snapshot Mode).")
        return self


class PublishExamSchema(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    type: Literal["1h", "2h", "3h"] = "1h"
    duration_min: int | None = Field(default=None, ge=1, le=600)
    marks_correct: float = Field(default=4.0, ge=0.0, le=100.0)
    marks_negative: float = Field(default=0.0, ge=0.0, le=100.0)
    shuffle_questions: bool = False
    shuffle_options: bool = False
    source: Literal["pdf", "markdown"] = "pdf"
    pdf_filename: str | None = Field(default=None, max_length=255)
    questions: list[QuestionInput] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_unique_numbers(self) -> "PublishExamSchema":
        seen: set[int] = set()
        for q in self.questions:
            if q.number in seen:
                raise ValueError(f"Duplicate question number Q{q.number}. Question numbers must be unique.")
            seen.add(q.number)
        return self


class UpdateExamSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    marks_correct: float | None = Field(default=None, ge=0.0, le=100.0)
    marks_negative: float | None = Field(default=None, ge=0.0, le=100.0)
    shuffle_questions: bool | None = None
    shuffle_options: bool | None = None


class ResponseItemSchema(BaseModel):
    question_id: int = Field(ge=1)
    chosen_option: str | None = Field(default=None, max_length=60)
    marked: bool = False
    status: Literal["not_visited", "not_answered", "answered", "marked", "answered_marked"] = "not_visited"
    time_spent_sec: int = Field(default=0, ge=0, le=86400)
    rev: int = Field(default=0, ge=0)


class AutosaveSchema(BaseModel):
    remaining_sec: int | None = Field(default=None, ge=0, le=86400)
    time_spent_sec: int | None = Field(default=None, ge=0, le=86400)
    tab_switches: int | None = Field(default=None, ge=0, le=10000)
    responses: list[ResponseItemSchema] = Field(default_factory=list, max_length=500)


class CropRegionSchema(BaseModel):
    page_image_path: str = Field(min_length=1, max_length=255)
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(gt=0.0, le=1.0)
    h: float = Field(gt=0.0, le=1.0)


class UpdateQuestionSchema(BaseModel):
    starred: bool | None = None
    correct_option: str | None = Field(default=None, max_length=60)
    explanation: str | None = Field(default=None, max_length=20000)
    subject: str | None = Field(default=None, max_length=100)
    topic: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=10000)

    @field_validator("correct_option")
    @classmethod
    def clean_correct(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s if s else None


class UpdateErrorSchema(BaseModel):
    reason_tag: str | None = Field(default=None, max_length=50)
    status: Literal["Unresolved", "Revised", "Mastered"] | None = None
    note: str | None = Field(default=None, max_length=10000)


class RegisterSchema(BaseModel):
    username: str = Field(min_length=2, max_length=60)
    password: str = Field(min_length=8, max_length=128)
    invite_code: str = Field(min_length=1, max_length=64)
    timezone: str | None = Field(default="UTC", max_length=64)


class LoginSchema(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=128)
    timezone: str | None = Field(default=None, max_length=64)


class ChangePasswordSchema(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


_AK_VAL_RE = re.compile(r"^(?:[A-Da-d](?:,[A-Da-d])*|-?\d+(?:\.\d+)?)$")


class AnswerKeyGridSchema(BaseModel):
    answers: dict[str, str] = Field(min_length=1, max_length=999)

    @field_validator("answers")
    @classmethod
    def validate_answers(cls, v: dict[str, str]) -> dict[str, str]:
        cleaned: dict[str, str] = {}
        for k, val in v.items():
            try:
                q_num = int(k)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Question key '{k}' must be an integer between 1 and 999.") from exc
            if not (1 <= q_num <= 999):
                raise ValueError(f"Question number {q_num} must be between 1 and 999.")
            s = str(val or "").strip()
            if s:
                if len(s) > 60 or not _AK_VAL_RE.match(s):
                    raise ValueError(f"Invalid answer '{s}' for Q{q_num}. Use A-D, comma-separated options, or a number.")
                cleaned[str(q_num)] = s.upper() if s[0].isalpha() else s
        if not cleaned:
            raise ValueError("Provide at least one valid answer.")
        return cleaned


class SettingsUpdateSchema(BaseModel):
    theme: Literal["system", "light", "dark"] | None = None
    accent: Literal["indigo", "emerald", "purple", "amber"] | None = None
    timezone: str | None = Field(default=None, max_length=64)
    marks_correct: str | float | None = None
    marks_negative: str | float | None = None
    timer_sound: Literal["true", "false"] | bool | None = None
    shuffle_questions: Literal["true", "false"] | bool | None = None
    shuffle_options: Literal["true", "false"] | bool | None = None
    daily_goal_questions: str | int | None = None
    pomodoro_work_min: str | int | None = None
    pomodoro_break_min: str | int | None = None


class ImportBackupSchema(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict)
    exams: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    attempts: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    errors: list[dict[str, Any]] = Field(default_factory=list, max_length=10000)


class RetryErrorsSchema(BaseModel):
    error_ids: list[int] = Field(default_factory=list, max_length=500)
    exam_type: Literal["all", "1h", "2h", "3h"] = "all"


class ReparsePageSchema(BaseModel):
    job_id: str = Field(min_length=1, max_length=100)
    page_number: int = Field(ge=1, le=1000)
    mode: Literal["1col", "2col", "ocr"] = "1col"


class ReparseImportSchema(BaseModel):
    job_id: str = Field(min_length=1, max_length=100)


class HostingUpdateSchema(BaseModel):
    provider: str | None = Field(default=None, max_length=40)
    expiry_date: str | None = Field(default=None, max_length=20)
    extend_url: str | None = Field(default=None, max_length=500)
    extend_days: int | str | None = None
    lead_days: int | str | None = None


class HostingExtendedSchema(BaseModel):
    expiry_date: str | None = Field(default=None, max_length=20)
