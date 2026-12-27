"""Pydantic request validation schemas for ExamForge REST API."""

from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

from services.grading import OPEN_QUESTION_TYPES, TYPED_QUESTION_TYPES, parse_answer_key_expression

OPTION_LETTERS = tuple("ABCDEFGHIJ")
CHOICE_QUESTION_TYPES = frozenset(
    {
        "single_correct",
        "multiple_correct",
        "assertion_reason",
        "match_following",
        "passage",
        "true_false",
    }
)
_OPT_KEY_RE = re.compile(r"^[A-J]$")


def validate_choice_options(
    options: dict[str, Any],
    is_snapshot: bool = False,
    question_number: int | None = None,
    allow_low_confidence: bool = False,
) -> dict[str, str]:
    """Validate choice options: keys ^[A-J]$, contiguous from A, count 2..10, non-empty unless snapshot or kept low-confidence."""
    if not isinstance(options, dict):
        raise ValueError("Options must be an object mapping option letters A-J to text.")
    prefix = f"Question {question_number} " if question_number is not None else "Question "
    cleaned: dict[str, str] = {}
    for k, v in options.items():
        key = str(k).strip()
        if not _OPT_KEY_RE.match(key):
            raise ValueError(f"{prefix}has invalid option key '{k}'. Option keys must match ^[A-J]$.")
        if key in cleaned:
            raise ValueError(f"{prefix}has duplicate option key '{key}'.")
        cleaned[key] = str(v or "").strip()

    if (is_snapshot or allow_low_confidence) and len(cleaned) == 0:
        return {}

    keys = sorted(cleaned.keys(), key=OPTION_LETTERS.index)
    if allow_low_confidence:
        if len(keys) > 10:
            raise ValueError(f"{prefix}cannot have more than 10 options (got {len(keys)}).")
        return {k: cleaned[k] for k in keys}

    if len(keys) < 2 or len(keys) > 10:
        raise ValueError(f"{prefix}must have between 2 and 10 options (got {len(keys)}).")

    expected = list(OPTION_LETTERS[: len(keys)])
    if keys != expected:
        raise ValueError(
            f"{prefix}options must be contiguous starting from A (expected {', '.join(expected)}, got {', '.join(keys)})."
        )

    if not is_snapshot:
        empty_keys = [k for k in keys if not cleaned[k]]
        if empty_keys:
            raise ValueError(
                f"{prefix}has empty text for option(s) {', '.join(empty_keys)}."
            )

    return {k: cleaned[k] for k in keys}


def validate_answer_for_question(
    raw: str | None,
    question_type: str,
    options: dict[str, Any],
    had_numeric_labels: bool = False,
    question_number: int | None = None,
    allow_low_confidence: bool = False,
) -> str | None:
    """Validate and normalize answer key against the question's own option set."""
    if raw is None or not str(raw).strip():
        return None
    s = str(raw).strip()
    prefix = f"Q{question_number} " if question_number is not None else ""
    if question_type in CHOICE_QUESTION_TYPES:
        if len(s) > 60:
            raise ValueError(f"{prefix}choice answer key must be 60 characters or fewer.")
        valid_keys = set(OPTION_LETTERS) if allow_low_confidence else (set(options.keys()) if options else set(OPTION_LETTERS[:4]))
        if question_type == "multiple_correct":
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if not parts:
                return None
            mapped: list[str] = []
            for p in parts:
                if p.isdigit() and 1 <= int(p) <= 10:
                    if not had_numeric_labels:
                        raise ValueError(
                            f"{prefix}answer '{p}' is numeric, but this question uses letter options ({', '.join(sorted(valid_keys))})."
                        )
                    letter = OPTION_LETTERS[int(p) - 1]
                else:
                    letter = p.upper()
                if letter not in valid_keys:
                    raise ValueError(
                        f"{prefix}answer '{letter}' is not in the question's options ({', '.join(sorted(valid_keys))})."
                    )
                mapped.append(letter)
            unique_sorted = sorted(set(mapped), key=OPTION_LETTERS.index)
            return ",".join(unique_sorted)

        if s.isdigit() and 1 <= int(s) <= 10:
            if not had_numeric_labels:
                raise ValueError(
                    f"{prefix}answer '{s}' is numeric, but this question uses letter options ({', '.join(sorted(valid_keys))})."
                )
            letter = OPTION_LETTERS[int(s) - 1]
        else:
            letter = s.upper()
        if letter not in valid_keys:
            raise ValueError(
                f"{prefix}answer '{letter}' is not in the question's options ({', '.join(sorted(valid_keys))})."
            )
        return letter

    if question_type in TYPED_QUESTION_TYPES:
        if len(s) > 2000:
            raise ValueError(f"{prefix}typed answer key is too long (max 2000 characters).")
        parsed = parse_answer_key_expression(s, question_type=question_type)
        for blank_alts in parsed["accepted_answers"]:
            for alt in blank_alts:
                if len(alt) > 500:
                    raise ValueError(f"{prefix}accepted answer alternative exceeds 500 characters.")
        return parsed["correct_option"]

    return s


def validate_marks_by_type(raw: dict[str, Any] | None) -> dict[str, dict[str, float]]:
    """Validate optional per-type marking overrides: {qtype: {correct: float, negative: float}}."""
    if not raw:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("marks_by_type must be an object mapping question type to marks.")
    allowed_types = CHOICE_QUESTION_TYPES | {"tita", "fill_blank", "numerical"} | OPEN_QUESTION_TYPES
    out: dict[str, dict[str, float]] = {}
    for qtype, cfg in raw.items():
        qt = "tita" if str(qtype).strip() == "numerical" else str(qtype).strip()
        if qt not in allowed_types:
            raise ValueError(f"Unsupported question type '{qtype}' in marks_by_type.")
        if not isinstance(cfg, dict):
            raise ValueError(f"marks_by_type['{qtype}'] must be an object.")
        cleaned_cfg: dict[str, float] = {}
        for k in ("correct", "negative"):
            if cfg.get(k) is not None and str(cfg.get(k)).strip() != "":
                try:
                    val = float(cfg[k])
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Invalid {k} marks for type '{qtype}'.") from exc
                if val < 0 or val > 100:
                    raise ValueError(f"{k} marks for type '{qtype}' must be between 0 and 100.")
                cleaned_cfg[k] = round(val, 4)
        if cleaned_cfg:
            out[qt] = cleaned_cfg
    return out


class RubricItemSchema(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    marks: float = Field(default=1.0, ge=0.0, le=100.0)
    keywords: list[str] = Field(default_factory=list, max_length=30)


class FigureItemSchema(BaseModel):
    asset_key: str = Field(min_length=1, max_length=128)
    alt: str = Field(default="", max_length=500)
    caption: str = Field(default="", max_length=1000)
    scope: Literal["stem", "option", "explanation", "group", "model_answer"] = "stem"
    option_key: str | None = Field(default=None, max_length=10)


class QuestionGroupInput(BaseModel):
    group_id: str = Field(min_length=1, max_length=64)
    title: str = Field(default="", max_length=200)
    content: str = Field(default="", max_length=30000)
    content_format: Literal["plain", "md"] = "md"
    figures: list[FigureItemSchema] = Field(default_factory=list, max_length=30)


class QuestionInput(BaseModel):
    number: int = Field(ge=1, le=999, default=1)
    source_number: int | None = Field(default=None, ge=1, le=999)
    question_type: Literal[
        "single_correct",
        "multiple_correct",
        "tita",
        "numerical",
        "true_false",
        "assertion_reason",
        "match_following",
        "passage",
        "fill_blank",
        "short_answer",
        "long_answer",
    ] = "single_correct"
    text: str = Field(default="", max_length=20000)
    options: dict[str, str] = Field(default_factory=dict)
    option_label_style: Literal["alpha", "numeric"] = "alpha"
    correct_option: str | None = Field(default=None, max_length=2000)
    answer_source: Literal["manual", "pdf_unverified", "verified"] = "manual"
    answer_kind: Literal["number", "text", "tuple", "set", "matrix"] | None = None
    accepted_answers: list[list[str]] = Field(default_factory=list)
    abs_tol: float = Field(default=0.0, ge=0.0, le=1e6)
    rel_tol: float = Field(default=0.0, ge=0.0, le=1.0)
    blank_count: int = Field(default=1, ge=1, le=20)
    marks_correct: float | None = Field(default=None, ge=0.0, le=100.0)
    marks_negative: float | None = Field(default=None, ge=0.0, le=100.0)
    explanation: str | None = Field(default="", max_length=20000)
    takeaway: str | None = Field(default=None, max_length=300)
    subject: str = Field(default="General", max_length=100)
    topic: str = Field(default="General", max_length=100)
    topic_path: str | None = Field(default=None, max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=30)
    year: int | None = Field(default=None, ge=1900, le=2100)
    source: str | None = Field(default=None, max_length=200)
    content_format: Literal["plain", "md"] = "plain"
    model_answer: str | None = Field(default="", max_length=30000)
    rubric: list[RubricItemSchema] = Field(default_factory=list, max_length=50)
    word_min: int | None = Field(default=None, ge=0, le=20000)
    word_max: int | None = Field(default=None, ge=1, le=50000)
    figures: list[FigureItemSchema] = Field(default_factory=list, max_length=30)
    group_id: str | None = Field(default=None, max_length=64)
    difficulty: str | None = Field(default=None, max_length=20)
    passage: str | None = Field(default=None, max_length=20000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    low_confidence: bool | None = None
    parse_warnings: list[str] = Field(default_factory=list, max_length=30)
    image_path: str | None = Field(default=None, max_length=255)
    page_image_path: str | None = Field(default=None, max_length=255)
    is_snapshot: bool = False

    @model_validator(mode="after")
    def validate_mcq_options(self) -> "QuestionInput":
        if self.question_type == "numerical":
            self.question_type = "tita"
            if self.answer_kind is None:
                self.answer_kind = "number"

        if self.question_type in CHOICE_QUESTION_TYPES:
            self.options = validate_choice_options(
                self.options,
                is_snapshot=self.is_snapshot,
                question_number=self.number,
                allow_low_confidence=bool(self.low_confidence),
            )
            self.answer_kind = self.answer_kind or "text"
            self.accepted_answers = []
            self.blank_count = 1
        else:
            self.options = {}

        if self.accepted_answers:
            cleaned_acc: list[list[str]] = []
            for grp in self.accepted_answers:
                if not isinstance(grp, list):
                    raise ValueError(f"Q{self.number} accepted_answers must be a list of lists.")
                alts = [str(a).strip() for a in grp if str(a or "").strip()]
                for a in alts:
                    if len(a) > 500:
                        raise ValueError(f"Q{self.number} accepted answer alternative exceeds 500 characters.")
                if alts:
                    cleaned_acc.append(alts)
            self.accepted_answers = cleaned_acc

        if self.correct_option is not None and str(self.correct_option).strip():
            opts_for_val = self.options if self.options else ({k: "" for k in OPTION_LETTERS[:4]} if self.is_snapshot else {})
            self.correct_option = validate_answer_for_question(
                self.correct_option,
                self.question_type,
                opts_for_val,
                had_numeric_labels=(self.option_label_style == "numeric"),
                question_number=self.number,
                allow_low_confidence=bool(self.low_confidence),
            )
            if self.question_type in TYPED_QUESTION_TYPES and self.correct_option:
                parsed = parse_answer_key_expression(
                    self.correct_option,
                    question_type=self.question_type,
                    hint_answer_kind=self.answer_kind,
                )
                if not self.accepted_answers:
                    self.accepted_answers = parsed["accepted_answers"]
                if self.abs_tol == 0.0 and parsed["abs_tol"] > 0.0:
                    self.abs_tol = parsed["abs_tol"]
                if self.blank_count == 1 and parsed["blank_count"] > 1:
                    self.blank_count = parsed["blank_count"]
                if self.answer_kind is None:
                    self.answer_kind = parsed["answer_kind"]
        else:
            self.correct_option = None

        if self.question_type in OPEN_QUESTION_TYPES:
            self.options = {}
            self.accepted_answers = []
            self.correct_option = None
            if self.answer_kind is None:
                self.answer_kind = "text"
            if self.marks_correct is None and self.rubric:
                rubric_sum = round(sum(float(item.marks or 0.0) for item in self.rubric), 4)
                if rubric_sum > 0:
                    self.marks_correct = min(100.0, rubric_sum)
            return self

        if self.question_type in TYPED_QUESTION_TYPES:
            if self.accepted_answers:
                self.blank_count = max(self.blank_count, len(self.accepted_answers))
                if not self.correct_option:
                    canonical = " ;; ".join(" | ".join(alts) for alts in self.accepted_answers)
                    if self.abs_tol > 0:
                        canonical = f"{canonical} ±{self.abs_tol:g}"
                    self.correct_option = canonical
            if self.answer_kind is None:
                self.answer_kind = "text"
        return self


class PublishExamSchema(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    type: Literal["1h", "2h", "3h"] = "1h"
    duration_min: int | None = Field(default=None, ge=1, le=600)
    marks_correct: float = Field(default=4.0, ge=0.0, le=100.0)
    marks_negative: float = Field(default=0.0, ge=0.0, le=100.0)
    marks_by_type: dict[str, dict[str, Any]] = Field(default_factory=dict)
    submit_unlock_minutes: int | None = Field(default=None, ge=0, le=600)
    shuffle_questions: bool = False
    shuffle_options: bool = False
    source: Literal["pdf", "markdown", "json"] = "pdf"
    pdf_filename: str | None = Field(default=None, max_length=255)
    key_meta: dict[str, Any] = Field(default_factory=dict)
    groups: list[QuestionGroupInput] = Field(default_factory=list, max_length=200)
    questions: list[QuestionInput] = Field(min_length=1, max_length=500)

    @field_validator("marks_by_type")
    @classmethod
    def check_marks_by_type(cls, v: dict[str, dict[str, Any]]) -> dict[str, dict[str, float]]:
        return validate_marks_by_type(v)

    @model_validator(mode="after")
    def validate_unique_numbers(self) -> "PublishExamSchema":
        seen: set[int] = set()
        for q in self.questions:
            if q.number in seen:
                raise ValueError(f"Duplicate question number Q{q.number}. Question numbers must be unique.")
            seen.add(q.number)
        dur_map = {"1h": 60, "2h": 120, "3h": 180}
        eff_dur = self.duration_min or dur_map.get(self.type, 60)
        if self.submit_unlock_minutes is not None and self.submit_unlock_minutes > eff_dur:
            raise ValueError(
                f"submit_unlock_minutes ({self.submit_unlock_minutes}) cannot exceed exam duration ({eff_dur} min)."
            )
        return self


class UpdateExamSchema(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    marks_correct: float | None = Field(default=None, ge=0.0, le=100.0)
    marks_negative: float | None = Field(default=None, ge=0.0, le=100.0)
    marks_by_type: dict[str, dict[str, Any]] | None = None
    submit_unlock_minutes: int | None = Field(default=None, ge=0, le=600)
    shuffle_questions: bool | None = None
    shuffle_options: bool | None = None

    @field_validator("marks_by_type")
    @classmethod
    def check_marks_by_type(cls, v: dict[str, dict[str, Any]] | None) -> dict[str, dict[str, float]] | None:
        if v is None:
            return None
        return validate_marks_by_type(v)


class ResponseItemSchema(BaseModel):
    question_id: int = Field(ge=1)
    chosen_option: str | None = Field(default=None, max_length=10000)
    answer_text: str | None = Field(default=None, max_length=20000)
    answer_attachments: list[dict[str, Any]] | None = Field(default=None, max_length=5)
    marked: bool = False
    status: Literal["not_visited", "not_answered", "answered", "marked", "answered_marked"] = "not_visited"
    time_spent_sec: int = Field(default=0, ge=0, le=86400)
    rev: int = Field(default=0, ge=0)


class SelfReviewSchema(BaseModel):
    self_scores: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    review_status: Literal["pending", "done"] = "done"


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
    question_type: Literal[
        "single_correct",
        "multiple_correct",
        "tita",
        "numerical",
        "true_false",
        "assertion_reason",
        "match_following",
        "passage",
        "fill_blank",
        "short_answer",
        "long_answer",
    ] | None = None
    options: dict[str, str] | None = None
    option_label_style: Literal["alpha", "numeric"] | None = None
    correct_option: str | None = Field(default=None, max_length=2000)
    answer_kind: Literal["number", "text", "tuple", "set", "matrix"] | None = None
    accepted_answers: list[list[str]] | None = None
    abs_tol: float | None = Field(default=None, ge=0.0, le=1e6)
    rel_tol: float | None = Field(default=None, ge=0.0, le=1.0)
    blank_count: int | None = Field(default=None, ge=1, le=20)
    marks_correct: float | None = Field(default=None, ge=0.0, le=100.0)
    marks_negative: float | None = Field(default=None, ge=0.0, le=100.0)
    clear_marks_override: bool = False
    explanation: str | None = Field(default=None, max_length=20000)
    subject: str | None = Field(default=None, max_length=100)
    topic: str | None = Field(default=None, max_length=100)
    topic_path: str | None = Field(default=None, max_length=300)
    tags: list[str] | None = Field(default=None, max_length=30)
    year: int | None = Field(default=None, ge=1900, le=2100)
    source: str | None = Field(default=None, max_length=200)
    content_format: Literal["plain", "md"] | None = None
    model_answer: str | None = Field(default=None, max_length=30000)
    rubric: list[RubricItemSchema] | None = Field(default=None, max_length=50)
    word_min: int | None = Field(default=None, ge=0, le=20000)
    word_max: int | None = Field(default=None, ge=1, le=50000)
    figures: list[FigureItemSchema] | None = Field(default=None, max_length=30)
    group_id: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=10000)
    takeaway: str | None = Field(default=None, max_length=300)
    low_confidence: bool | None = None
    parse_warnings: list[str] | None = Field(default=None, max_length=30)
    source_number: int | None = Field(default=None, ge=1, le=999)
    answer_source: Literal["manual", "pdf_unverified", "verified"] | None = None

    @field_validator("correct_option")
    @classmethod
    def clean_correct(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s if s else None


class OverrideResponseSchema(BaseModel):
    override_correct: bool | None = None


class AcceptAlternativeSchema(BaseModel):
    blank_index: int = Field(default=0, ge=0, le=19)
    answer: str = Field(min_length=1, max_length=500)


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


_CHOICE_MULTI_RE = re.compile(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])+$")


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
                if len(s) > 2000:
                    raise ValueError(f"Answer for Q{q_num} is too long.")
                if len(s) == 1 and s.upper() in OPTION_LETTERS:
                    cleaned[str(q_num)] = s.upper()
                elif _CHOICE_MULTI_RE.match(s):
                    parts = [p.strip().upper() for p in s.split(",") if p.strip()]
                    cleaned[str(q_num)] = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                else:
                    cleaned[str(q_num)] = s
        if not cleaned:
            raise ValueError("Provide at least one valid answer.")
        return cleaned


class SettingsUpdateSchema(BaseModel):
    theme: Literal["system", "light", "dark"] | None = None
    accent: Literal["indigo", "emerald", "purple", "amber"] | None = None
    timezone: str | None = Field(default=None, max_length=64)
    marks_correct: str | float | None = None
    marks_negative: str | float | None = None
    marks_by_type: dict[str, Any] | str | None = None
    timer_sound: Literal["true", "false"] | bool | None = None
    shuffle_questions: Literal["true", "false"] | bool | None = None
    shuffle_options: Literal["true", "false"] | bool | None = None
    partial_blanks: Literal["true", "false"] | bool | None = None
    daily_goal_questions: str | int | None = None
    pomodoro_work_min: str | int | None = None
    pomodoro_break_min: str | int | None = None
    default_submit_unlock_minutes: str | int | None = None


class ImportBackupSchema(BaseModel):
    manifest: dict[str, Any] = Field(default_factory=dict)
    settings: dict[str, Any] = Field(default_factory=dict)
    exams: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    attempts: list[dict[str, Any]] = Field(default_factory=list, max_length=2000)
    errors: list[dict[str, Any]] = Field(default_factory=list, max_length=10000)
    notes: list[dict[str, Any]] = Field(default_factory=list, max_length=10000)
    assets: list[dict[str, Any]] = Field(default_factory=list, max_length=20000)
    takeaways: list[dict[str, Any]] = Field(default_factory=list, max_length=10000)
    day_notes: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)
    exam_targets: list[dict[str, Any]] = Field(default_factory=list, max_length=200)


class ExamTargetCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    exam_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    target_metric: Literal["percent", "score"] = "percent"
    target_value: float = Field(ge=0.0, le=10000.0)
    daily_questions_goal: int = Field(default=30, ge=0, le=500)
    daily_hours_goal: float = Field(default=2.0, ge=0.0, le=24.0)
    pinned: bool = False
    active: bool = True

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        s = str(v or "").strip()
        if not s:
            raise ValueError("Exam name cannot be empty.")
        return s[:120]


class ExamTargetUpdateSchema(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    exam_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    target_metric: Literal["percent", "score"] | None = None
    target_value: float | None = Field(default=None, ge=0.0, le=10000.0)
    daily_questions_goal: int | None = Field(default=None, ge=0, le=500)
    daily_hours_goal: float | None = Field(default=None, ge=0.0, le=24.0)
    pinned: bool | None = None
    active: bool | None = None


class DayNoteUpdateSchema(BaseModel):
    body_md: str = Field(default="", max_length=20000)
    rev: int | None = Field(default=None, ge=0)
    title: str | None = Field(default=None, max_length=160)
    mood: int | None = Field(default=None, ge=1, le=5)
    energy: int | None = Field(default=None, ge=1, le=5)


class TakeawayUpdateSchema(BaseModel):
    text: str | None = Field(default=None, max_length=300)
    excluded: bool | None = None
    pinned: bool | None = None


class TakeawayReviewedSchema(BaseModel):
    rating: Literal["got_it", "hard", "again"] = "got_it"


class RetryErrorsSchema(BaseModel):
    error_ids: list[int] = Field(default_factory=list, max_length=500)
    question_ids: list[int] = Field(default_factory=list, max_length=500)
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


class AckAssetsSchema(BaseModel):
    asset_keys: list[str] = Field(default_factory=list, max_length=5000)


class AlignKeySchema(BaseModel):
    strategy: Literal["BY_NUMBER", "POSITIONAL"] | None = None
    global_shift: int = Field(default=0, ge=-500, le=500)
    range_shifts: list[dict[str, int]] = Field(default_factory=list, max_length=50)
    overrides: dict[str, str | None] = Field(default_factory=dict, max_length=999)
    raw_entries: list[dict[str, Any]] | None = Field(default=None, max_length=1000)
    preview: bool = False
    mark_verified: bool = True


class AdminPinUnlockSchema(BaseModel):
    pin: str = Field(default="", max_length=64)


class AdminPinSetSchema(BaseModel):
    new_pin: str = Field(default="", max_length=64)
    account_password: str = Field(default="", max_length=200)


class AdminPinChangeSchema(BaseModel):
    current_pin: str = Field(default="", max_length=64)
    new_pin: str = Field(default="", max_length=64)


class RevokeSessionsSchema(BaseModel):
    session_id: int | None = Field(default=None, ge=1)
    all: bool = False


class UserRoleSchema(BaseModel):
    is_admin: bool
