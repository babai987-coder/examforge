"""SQLAlchemy database models, multi-user isolation, and SQLite WAL mode setup."""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timedelta, timezone
import bcrypt
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index, event, text
from sqlalchemy.engine import Engine

db = SQLAlchemy()


def utcnow() -> datetime:
    """Return current UTC datetime (naive for SQLite/Postgres compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def compute_asset_key(user_id: int, rel_path: str) -> str:
    """Return deterministic 32-char asset key scoped to user_id and relative upload path."""
    raw = f"{int(user_id)}:{str(rel_path).replace(chr(92), '/')}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):
    """Enable SQLite journal mode (WAL default, DELETE for NFS hosts), foreign keys, and busy_timeout."""
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        try:
            mode = os.getenv("SQLITE_JOURNAL_MODE", "WAL").strip().upper()
            if mode not in {"WAL", "DELETE", "TRUNCATE", "PERSIST", "MEMORY", "OFF"}:
                mode = "WAL"
            sync_mode = "FULL" if mode == "DELETE" else "NORMAL"
            cursor = dbapi_connection.cursor()
            cursor.execute(f"PRAGMA journal_mode={mode};")
            cursor.execute(f"PRAGMA synchronous={sync_mode};")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=10000;")
            cursor.close()
        except Exception:
            pass


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    storage_bytes = db.Column(db.Integer, nullable=False, default=0)
    onboarding_done = db.Column(db.Boolean, nullable=False, default=False)
    must_change_password = db.Column(db.Boolean, nullable=False, default=False)
    timezone = db.Column(db.String(64), nullable=False, default="UTC")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True, index=True)
    last_seen_at = db.Column(db.DateTime, nullable=True, index=True)

    @property
    def is_active(self) -> bool:  # Flask-Login required property
        return bool(self.active)

    def set_password(self, password: str) -> None:
        self.password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    def check_password(self, password: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode("utf-8"), self.password_hash.encode("utf-8"))
        except Exception:
            return False

    def to_dict(self, storage_limit_bytes: int = 200 * 1024 * 1024) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "is_admin": bool(self.is_admin),
            "is_active": bool(self.active),
            "storage_bytes": int(self.storage_bytes or 0),
            "storage_limit_bytes": storage_limit_bytes,
            "onboarding_done": bool(self.onboarding_done),
            "must_change_password": bool(self.must_change_password),
            "timezone": self.timezone or "UTC",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
        }


class Exam(db.Model):
    __tablename__ = "exams"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    type = db.Column(db.String(10), nullable=False, default="1h", index=True)
    duration_min = db.Column(db.Integer, nullable=False, default=60)
    marks_correct = db.Column(db.Float, nullable=False, default=4.0)
    marks_negative = db.Column(db.Float, nullable=False, default=0.0)
    submit_unlock_minutes = db.Column(db.Integer, nullable=False, default=10)
    marks_by_type_json = db.Column(db.Text, nullable=False, default="{}")
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    shuffle_options = db.Column(db.Boolean, nullable=False, default=False)
    source = db.Column(db.String(20), nullable=False, default="pdf")
    pdf_filename = db.Column(db.String(255), nullable=True)
    key_meta_json = db.Column(db.Text, nullable=False, default="{}")
    is_demo = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    questions = db.relationship(
        "Question", backref="exam", cascade="all, delete-orphan", order_by="Question.number", lazy=True
    )
    question_groups = db.relationship(
        "QuestionGroup", backref="exam", cascade="all, delete-orphan", order_by="QuestionGroup.id", lazy="selectin"
    )
    attempts = db.relationship(
        "Attempt", backref="exam", cascade="all, delete-orphan", order_by="Attempt.started_at.desc()", lazy=True
    )

    @property
    def marks_by_type(self) -> dict[str, dict[str, float]]:
        try:
            parsed = json.loads(self.marks_by_type_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}

    @marks_by_type.setter
    def marks_by_type(self, value: dict | None) -> None:
        self.marks_by_type_json = json.dumps(value or {}, ensure_ascii=False)

    @property
    def key_meta(self) -> dict:
        try:
            parsed = json.loads(self.key_meta_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}

    @key_meta.setter
    def key_meta(self, value: dict | None) -> None:
        self.key_meta_json = json.dumps(value or {}, ensure_ascii=False)

    def to_dict(self, include_questions: bool = False) -> dict:
        from services.grading import resolve_question_marks

        active_qs = [q for q in self.questions if q.deleted_at is None]
        non_retry_submitted = [a for a in self.attempts if a.status == "submitted" and not a.is_retry]
        best_score = max((a.score for a in non_retry_submitted), default=None)
        in_progress = next((a for a in self.attempts if a.status == "in_progress" and not a.is_retry), None)
        max_sc = round(sum(resolve_question_marks(q, self)[0] for q in active_qs), 2)
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "type": self.type,
            "duration_min": self.duration_min,
            "marks_correct": self.marks_correct,
            "marks_negative": self.marks_negative,
            "submit_unlock_minutes": int(self.submit_unlock_minutes if self.submit_unlock_minutes is not None else 10),
            "marks_by_type": self.marks_by_type,
            "shuffle_questions": self.shuffle_questions,
            "shuffle_options": self.shuffle_options,
            "source": self.source,
            "pdf_filename": self.pdf_filename,
            "is_demo": bool(self.is_demo),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "question_count": len(active_qs),
            "attempt_count": len(non_retry_submitted),
            "best_score": best_score,
            "max_score": max_sc,
            "in_progress_attempt_id": in_progress.id if in_progress else None,
            "has_answer_key": any(
                bool(
                    q.correct_option
                    or q.accepted_answers
                    or (q.question_type in ("short_answer", "long_answer") and (q.model_answer or q.rubric))
                )
                for q in active_qs
            ),
            "key_meta": self.key_meta,
        }
        if include_questions:
            data["questions"] = [q.to_dict() for q in active_qs]
            data["groups"] = [g.to_dict() for g in (self.question_groups or [])]
        return data


class QuestionGroup(db.Model):
    __tablename__ = "question_groups"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "group_key", name="uq_question_groups_exam_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
    group_key = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(200), nullable=True)
    content = db.Column(db.Text, nullable=False, default="")
    content_format = db.Column(db.String(10), nullable=False, default="md")
    figures_json = db.Column(db.Text, nullable=False, default="[]")

    @property
    def figures(self) -> list[dict]:
        try:
            parsed = json.loads(self.figures_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @figures.setter
    def figures(self, value: list[dict] | None) -> None:
        self.figures_json = json.dumps(value or [], ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "group_id": self.group_key,
            "group_key": self.group_key,
            "title": self.title or "",
            "content": self.content or "",
            "content_format": self.content_format or "md",
            "figures": self.figures,
        }


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
    number = db.Column(db.Integer, nullable=False, index=True)
    source_number = db.Column(db.Integer, nullable=True)
    question_type = db.Column(db.String(30), nullable=False, default="single_correct")
    text = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255), nullable=True)
    page_image_path = db.Column(db.String(255), nullable=True)
    is_snapshot = db.Column(db.Boolean, nullable=False, default=False)
    options_json = db.Column(db.Text, nullable=False, default="{}")
    option_label_style = db.Column(db.String(20), nullable=False, default="alpha")
    correct_option = db.Column(db.Text, nullable=True)
    answer_source = db.Column(db.String(40), nullable=False, default="manual")
    answer_kind = db.Column(db.String(20), nullable=False, default="text")
    accepted_answers_json = db.Column(db.Text, nullable=False, default="[]")
    abs_tol = db.Column(db.Float, nullable=False, default=0.0)
    rel_tol = db.Column(db.Float, nullable=False, default=0.0)
    blank_count = db.Column(db.Integer, nullable=False, default=1)
    marks_correct = db.Column(db.Float, nullable=True)
    marks_negative = db.Column(db.Float, nullable=True)
    audit_log_json = db.Column(db.Text, nullable=False, default="[]")
    explanation = db.Column(db.Text, nullable=True)
    subject = db.Column(db.String(100), nullable=False, default="General", index=True)
    topic = db.Column(db.String(100), nullable=False, default="General")
    topic_path = db.Column(db.String(300), nullable=True, index=True)
    tags_json = db.Column(db.Text, nullable=False, default="[]")
    year = db.Column(db.Integer, nullable=True, index=True)
    source = db.Column(db.String(200), nullable=True)
    content_format = db.Column(db.String(10), nullable=False, default="plain")
    model_answer = db.Column(db.Text, nullable=True)
    rubric_json = db.Column(db.Text, nullable=False, default="[]")
    word_min = db.Column(db.Integer, nullable=True)
    word_max = db.Column(db.Integer, nullable=True)
    figures_json = db.Column(db.Text, nullable=False, default="[]")
    group_id = db.Column(db.String(64), nullable=True, index=True)
    difficulty = db.Column(db.String(20), nullable=True, index=True)
    passage = db.Column(db.Text, nullable=True)
    confidence = db.Column(db.Float, nullable=False, default=1.0)
    low_confidence = db.Column(db.Boolean, nullable=False, default=False)
    parse_warnings_json = db.Column(db.Text, nullable=False, default="[]")
    starred = db.Column(db.Boolean, nullable=False, default=False)
    starred_at = db.Column(db.DateTime, nullable=True, index=True)
    takeaway = db.Column(db.Text, nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    note_rel = db.relationship("Note", backref="question", uselist=False, cascade="all, delete-orphan", lazy="selectin")
    responses = db.relationship("Response", backref="question", cascade="all, delete-orphan", lazy=True)
    error_entries = db.relationship("ErrorEntry", backref="question", cascade="all, delete-orphan", lazy=True)
    assets = db.relationship("Asset", backref="question", cascade="all, delete-orphan", lazy="selectin")

    @property
    def options(self) -> dict[str, str]:
        try:
            parsed = json.loads(self.options_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}

    @options.setter
    def options(self, value: dict[str, str]) -> None:
        self.options_json = json.dumps(value or {}, ensure_ascii=False)

    @property
    def accepted_answers(self) -> list[list[str]]:
        try:
            parsed = json.loads(self.accepted_answers_json or "[]")
            if isinstance(parsed, list):
                return [
                    [str(item) for item in grp if str(item).strip()]
                    for grp in parsed
                    if isinstance(grp, list)
                ]
            return []
        except (ValueError, TypeError):
            return []

    @accepted_answers.setter
    def accepted_answers(self, value: list[list[str]] | None) -> None:
        self.accepted_answers_json = json.dumps(value or [], ensure_ascii=False)

    @property
    def audit_log(self) -> list[dict]:
        try:
            parsed = json.loads(self.audit_log_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @audit_log.setter
    def audit_log(self, value: list[dict] | None) -> None:
        self.audit_log_json = json.dumps(value or [], ensure_ascii=False)

    @property
    def parse_warnings(self) -> list[str]:
        try:
            parsed = json.loads(self.parse_warnings_json or "[]")
            if isinstance(parsed, list):
                return [str(w) for w in parsed if str(w).strip()]
            return []
        except (ValueError, TypeError):
            return []

    @parse_warnings.setter
    def parse_warnings(self, value: list[str] | None) -> None:
        cleaned = [str(w).strip() for w in (value or []) if str(w).strip()]
        self.parse_warnings_json = json.dumps(cleaned, ensure_ascii=False)

    @property
    def tags(self) -> list[str]:
        try:
            parsed = json.loads(self.tags_json or "[]")
            if isinstance(parsed, list):
                return [str(t).strip() for t in parsed if str(t).strip()]
            return []
        except (ValueError, TypeError):
            return []

    @tags.setter
    def tags(self, value: list[str] | None) -> None:
        cleaned = [str(t).strip() for t in (value or []) if str(t).strip()]
        self.tags_json = json.dumps(cleaned, ensure_ascii=False)

    @property
    def rubric(self) -> list[dict]:
        try:
            parsed = json.loads(self.rubric_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @rubric.setter
    def rubric(self, value: list[dict] | None) -> None:
        self.rubric_json = json.dumps(value or [], ensure_ascii=False)

    @property
    def figures(self) -> list[dict]:
        try:
            parsed = json.loads(self.figures_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @figures.setter
    def figures(self, value: list[dict] | None) -> None:
        self.figures_json = json.dumps(value or [], ensure_ascii=False)

    @property
    def option_count(self) -> int:
        return len(self.options)

    def to_dict(self, include_answer: bool = True) -> dict:
        note_txt = ""
        if self.note_rel and self.note_rel.deleted_at is None:
            note_txt = self.note_rel.text
        opts = self.options
        img_asset = None
        page_asset = None
        if self.image_path or self.page_image_path or self.assets:
            asset_by_rel = {a.rel_path: a for a in (self.assets or []) if a.rel_path}
            asset_by_kind = {a.kind: a for a in (self.assets or [])}
            img_asset = (asset_by_rel.get(self.image_path) if self.image_path else None) or asset_by_kind.get("diagram")
            page_asset = (asset_by_rel.get(self.page_image_path) if self.page_image_path else None) or asset_by_kind.get("page")
            uid = self.exam.user_id if self.exam else None
            if uid and self.image_path and img_asset is None:
                img_key = compute_asset_key(uid, self.image_path)
                img_asset = Asset.query.filter_by(user_id=uid, asset_key=img_key).first()
            if uid and self.page_image_path and page_asset is None:
                pg_key = compute_asset_key(uid, self.page_image_path)
                page_asset = Asset.query.filter_by(user_id=uid, asset_key=pg_key).first()
        uid = self.exam.user_id if self.exam else None
        img_key = img_asset.asset_key if img_asset else (compute_asset_key(uid, self.image_path) if uid and self.image_path else None)
        pg_key = page_asset.asset_key if page_asset else (compute_asset_key(uid, self.page_image_path) if uid and self.page_image_path else None)
        opt_letters = "ABCDEFGHIJ"
        qtype = self.question_type or "single_correct"
        is_choice = qtype in {"single_correct", "multiple_correct", "assertion_reason", "match_following", "passage", "true_false"}
        raw_key = str(self.correct_option or "").strip()
        key_letters = [p.strip().upper() for p in raw_key.split(",") if p.strip().upper() in opt_letters] if (is_choice and raw_key) else []
        visible_letters = {k for k, v in opts.items() if str(v or "").strip()}
        key_may_not_be_scoreable = bool(is_choice and key_letters and any(k not in visible_letters for k in key_letters))
        present_keys = [k for k in opt_letters if str(opts.get(k, "")).strip()]
        has_gap = len(present_keys) < 2 or present_keys != list(opt_letters[: len(present_keys)])
        min_render_options = len(opts)
        if is_choice and (has_gap or key_may_not_be_scoreable):
            max_idx = max([3] + [opt_letters.index(k) for k in present_keys] + [opt_letters.index(k) for k in key_letters])
            min_render_options = max_idx + 1

        data = {
            "id": self.id,
            "exam_id": self.exam_id,
            "number": self.number,
            "source_number": self.source_number,
            "question_type": qtype,
            "text": self.text,
            "image_path": self.image_path,
            "image_asset_key": img_key,
            "image_storage": img_asset.storage if img_asset else ("server" if self.image_path else None),
            "image_sha256": img_asset.sha256 if img_asset else None,
            "page_image_path": self.page_image_path,
            "page_asset_key": pg_key,
            "page_storage": page_asset.storage if page_asset else ("server" if self.page_image_path else None),
            "page_sha256": page_asset.sha256 if page_asset else None,
            "is_snapshot": bool(self.is_snapshot),
            "options": opts,
            "option_count": len(opts),
            "min_render_options": min_render_options,
            "option_label_style": self.option_label_style or "alpha",
            "answer_kind": self.answer_kind or "text",
            "answer_source": self.answer_source or "manual",
            "key_may_not_be_scoreable": key_may_not_be_scoreable,
            "blank_count": max(1, int(self.blank_count or 1)),
            "marks_correct": self.marks_correct,
            "marks_negative": self.marks_negative,
            "subject": self.subject,
            "topic": self.topic,
            "topic_path": self.topic_path,
            "tags": self.tags,
            "year": self.year,
            "source": self.source,
            "content_format": self.content_format or "plain",
            "word_min": self.word_min,
            "word_max": self.word_max,
            "figures": self.figures,
            "group_id": self.group_id,
            "difficulty": self.difficulty,
            "passage": self.passage,
            "confidence": round(float(self.confidence or 0.0), 2),
            "low_confidence": bool(self.low_confidence),
            "parse_warnings": self.parse_warnings,
            "starred": bool(self.starred),
            "starred_at": self.starred_at.isoformat() if self.starred_at else None,
            "takeaway": self.takeaway,
            "note": note_txt,
        }
        if include_answer:
            is_open = qtype in ("short_answer", "long_answer")
            has_q_key = bool(
                self.correct_option
                or self.accepted_answers
                or (is_open and (self.model_answer or self.rubric))
            )
            data["correct_option"] = self.correct_option
            data["accepted_answers"] = self.accepted_answers
            data["abs_tol"] = float(self.abs_tol or 0.0)
            data["rel_tol"] = float(self.rel_tol or 0.0)
            data["explanation"] = self.explanation or ""
            data["model_answer"] = self.model_answer or ""
            data["rubric"] = self.rubric
            data["audit_log"] = self.audit_log
            data["key_warning"] = (
                "no key"
                if not has_q_key
                else ("key may not be scoreable" if key_may_not_be_scoreable else None)
            )
        return data


class Attempt(db.Model):
    __tablename__ = "attempts"
    __table_args__ = (
        Index(
            "uq_one_in_progress_non_retry",
            "user_id",
            "exam_id",
            unique=True,
            sqlite_where=text("status = 'in_progress' AND is_retry = 0"),
            postgresql_where=text("status = 'in_progress' AND is_retry = false"),
        ),
        Index("ix_attempts_user_local_date", "user_id", "local_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ends_at = db.Column(db.DateTime, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True, index=True)
    local_date = db.Column(db.Date, nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    score = db.Column(db.Float, nullable=False, default=0.0)
    max_score = db.Column(db.Float, nullable=False, default=0.0)
    time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
    remaining_sec = db.Column(db.Integer, nullable=False, default=0)
    tab_switches = db.Column(db.Integer, nullable=False, default=0)
    is_retry = db.Column(db.Boolean, nullable=False, default=False)

    responses = db.relationship("Response", backref="attempt", cascade="all, delete-orphan", lazy=True)

    def authoritative_remaining_sec(self, now: datetime | None = None) -> int:
        if self.status == "submitted":
            return 0
        now_dt = now or utcnow()
        if self.ends_at is not None:
            delta = (self.ends_at - now_dt).total_seconds()
            return max(0, int(delta))
        return max(0, int(self.remaining_sec or 0))

    def effective_submit_unlock_minutes(self) -> int:
        if self.is_retry:
            return 0
        raw = 10
        dur = 60
        if self.exam is not None:
            if self.exam.submit_unlock_minutes is not None:
                raw = int(self.exam.submit_unlock_minutes)
            dur = int(self.exam.duration_min or 60)
        if raw <= 0:
            return 0
        return min(raw, dur // 2)

    def submit_unlock_at(self) -> datetime | None:
        if self.is_retry or self.ends_at is None:
            return None
        window = self.effective_submit_unlock_minutes()
        if window <= 0:
            return None
        return self.ends_at - timedelta(minutes=window)

    def submit_lock_status(self, now: datetime | None = None) -> tuple[bool, int, datetime | None]:
        unlock_at = self.submit_unlock_at()
        if self.is_retry or self.status == "submitted" or self.ends_at is None or unlock_at is None:
            return False, 0, unlock_at
        now_dt = now or utcnow()
        if now_dt < unlock_at and now_dt < self.ends_at:
            unlocks_in = max(1, math.ceil((unlock_at - now_dt).total_seconds()))
            return True, unlocks_in, unlock_at
        return False, 0, unlock_at

    def to_dict(self) -> dict:
        now_dt = utcnow()
        attempted_count = sum(
            1
            for r in self.responses
            if r.chosen_option or (r.answer_text and r.answer_text.strip()) or r.answer_attachments
        )
        skipped_count = max(0, len(self.responses) - attempted_count)
        correct_count = sum(1 for r in self.responses if r.is_correct is True)
        wrong_count = sum(
            1
            for r in self.responses
            if (r.chosen_option or (r.answer_text and r.answer_text.strip())) and r.is_correct is False
        )
        unscored_count = sum(
            1
            for r in self.responses
            if (r.chosen_option or (r.answer_text and r.answer_text.strip()) or r.answer_attachments)
            and r.is_correct is None
            and r.review_status != "done"
        )
        pending_review_count = sum(1 for r in self.responses if r.review_status == "pending")
        no_key_count = sum(
            1
            for r in self.responses
            if r.question
            and r.question.deleted_at is None
            and not (
                r.question.correct_option
                or r.question.accepted_answers
                or (
                    r.question.question_type in ("short_answer", "long_answer")
                    and (r.question.model_answer or r.question.rubric)
                )
            )
            and r.override_correct is None
        )
        has_answer_key = any(
            bool(
                r.question
                and (
                    r.question.correct_option
                    or r.question.accepted_answers
                    or (
                        r.question.question_type in ("short_answer", "long_answer")
                        and (r.question.model_answer or r.question.rubric)
                    )
                )
            )
            for r in self.responses
        )
        submit_locked, unlocks_in_sec, unlock_at = self.submit_lock_status(now=now_dt)
        return {
            "id": self.id,
            "user_id": self.user_id,
            "exam_id": self.exam_id,
            "exam_title": self.exam.title if self.exam else "",
            "exam_type": self.exam.type if self.exam else "1h",
            "submit_unlock_minutes": self.effective_submit_unlock_minutes(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
            "submit_unlock_at": unlock_at.isoformat() if unlock_at else None,
            "submit_locked": submit_locked,
            "unlocks_in_sec": unlocks_in_sec,
            "server_now": now_dt.isoformat(),
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "local_date": self.local_date.isoformat() if self.local_date else None,
            "status": self.status,
            "score": round(float(self.score or 0.0), 2),
            "max_score": round(float(self.max_score or 0.0), 2),
            "time_spent_sec": self.time_spent_sec,
            "remaining_sec": self.authoritative_remaining_sec(now=now_dt),
            "tab_switches": self.tab_switches,
            "is_retry": self.is_retry,
            "attempted_count": attempted_count,
            "correct_count": correct_count,
            "wrong_count": wrong_count,
            "skipped_count": skipped_count,
            "unscored_count": unscored_count,
            "pending_review_count": pending_review_count,
            "no_key_count": no_key_count,
            "has_answer_key": has_answer_key,
            "total_questions": len(self.responses),
        }


class Response(db.Model):
    __tablename__ = "responses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("attempts.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    chosen_option = db.Column(db.Text, nullable=True)
    answer_text = db.Column(db.Text, nullable=True)
    self_scores_json = db.Column(db.Text, nullable=False, default="[]")
    review_status = db.Column(db.String(20), nullable=False, default="na")
    marks_awarded = db.Column(db.Float, nullable=True)
    answer_attachments_json = db.Column(db.Text, nullable=False, default="[]")
    status = db.Column(db.String(30), nullable=False, default="not_visited")
    marked = db.Column(db.Boolean, nullable=False, default=False)
    time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
    is_correct = db.Column(db.Boolean, nullable=True)
    override_correct = db.Column(db.Boolean, nullable=True)
    rev = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    @property
    def self_scores(self) -> list:
        try:
            parsed = json.loads(self.self_scores_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @self_scores.setter
    def self_scores(self, value: list | None) -> None:
        self.self_scores_json = json.dumps(value or [], ensure_ascii=False)

    @property
    def answer_attachments(self) -> list[dict]:
        try:
            parsed = json.loads(self.answer_attachments_json or "[]")
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @answer_attachments.setter
    def answer_attachments(self, value: list[dict] | None) -> None:
        self.answer_attachments_json = json.dumps(value or [], ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "attempt_id": self.attempt_id,
            "question_id": self.question_id,
            "chosen_option": self.chosen_option,
            "answer_text": self.answer_text,
            "self_scores": self.self_scores,
            "review_status": self.review_status or "na",
            "marks_awarded": self.marks_awarded,
            "answer_attachments": self.answer_attachments,
            "status": self.status,
            "marked": bool(self.marked),
            "time_spent_sec": self.time_spent_sec,
            "is_correct": self.is_correct,
            "override_correct": self.override_correct,
            "rev": int(self.rev or 0),
        }


class ErrorEntry(db.Model):
    __tablename__ = "error_entries"
    __table_args__ = (db.UniqueConstraint("user_id", "question_id", name="uq_error_user_question"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("attempts.id"), nullable=False, index=True)
    last_attempt_id = db.Column(db.Integer, nullable=True, index=True)
    miss_count = db.Column(db.Integer, nullable=False, default=1)
    first_missed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    exam_type = db.Column(db.String(10), nullable=False, default="1h", index=True)
    reason_tag = db.Column(db.String(50), nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="Unresolved", index=True)
    note = db.Column(db.Text, nullable=False, default="")
    next_review_at = db.Column(db.DateTime, nullable=True, index=True)
    times_retried = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    attempt = db.relationship("Attempt", foreign_keys=[attempt_id], lazy=True)

    def to_dict(self, resp: Response | None = None, group: QuestionGroup | None = None) -> dict:
        q = self.question
        return {
            "id": self.id,
            "question_id": self.question_id,
            "attempt_id": self.last_attempt_id or self.attempt_id,
            "last_attempt_id": self.last_attempt_id or self.attempt_id,
            "miss_count": int(self.miss_count or 1),
            "first_missed_at": self.first_missed_at.isoformat() if self.first_missed_at else None,
            "exam_id": q.exam_id if q else None,
            "exam_title": q.exam.title if q and q.exam else "",
            "exam_type": self.exam_type,
            "reason_tag": self.reason_tag or "",
            "status": self.status,
            "note": self.note or (q.note_rel.text if q and q.note_rel and q.note_rel.deleted_at is None else ""),
            "next_review_at": self.next_review_at.isoformat() if self.next_review_at else None,
            "times_retried": self.times_retried,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "chosen_option": resp.chosen_option if resp else None,
            "answer_text": resp.answer_text if resp else None,
            "response_status": resp.status if resp else None,
            "response_id": resp.id if resp else None,
            "override_correct": resp.override_correct if resp else None,
            "is_correct": resp.is_correct if resp else None,
            "is_starred": bool(q.starred) if q else False,
            "is_wrong_attempt": True,
            "time_spent_sec": resp.time_spent_sec if resp else 0,
            "group": group.to_dict() if group else None,
            "question": q.to_dict(include_answer=True) if q else None,
        }


class Takeaway(db.Model):
    __tablename__ = "takeaways"
    __table_args__ = (
        db.UniqueConstraint("user_id", "question_id", name="uq_takeaway_user_question"),
        Index("ix_takeaways_user_due", "user_id", "due_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    text = db.Column(db.Text, nullable=False, default="")
    source = db.Column(db.String(16), nullable=False, default="auto")
    excluded = db.Column(db.Boolean, nullable=False, default=False)
    pinned = db.Column(db.Boolean, nullable=False, default=False)
    got_it_count = db.Column(db.Integer, nullable=False, default=0)
    last_reviewed_at = db.Column(db.DateTime, nullable=True)
    due_at = db.Column(db.DateTime, nullable=True, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "question_id": self.question_id,
            "text": self.text or "",
            "source": self.source or "auto",
            "excluded": bool(self.excluded),
            "pinned": bool(self.pinned),
            "got_it_count": int(self.got_it_count or 0),
            "last_reviewed_at": self.last_reviewed_at.isoformat() if self.last_reviewed_at else None,
            "due_at": self.due_at.isoformat() if self.due_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Note(db.Model):
    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), unique=True, nullable=False)
    text = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at = db.Column(db.DateTime, nullable=True)


class Setting(db.Model):
    __tablename__ = "settings"
    __table_args__ = (db.UniqueConstraint("user_id", "key", name="uq_user_setting_key"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    key = db.Column(db.String(100), nullable=False, index=True)
    value = db.Column(db.Text, nullable=False, default="")

    @classmethod
    def get_all_dict(cls, user_id: int | None) -> dict[str, str]:
        return {row.key: row.value for row in cls.query.filter_by(user_id=user_id).all()}

    @classmethod
    def set_many(cls, user_id: int | None, updates: dict) -> None:
        for k, v in updates.items():
            row = cls.query.filter_by(user_id=user_id, key=str(k)).first()
            val_str = json.dumps(v) if isinstance(v, (bool, dict, list)) else str(v)
            if row:
                row.value = val_str
            else:
                db.session.add(cls(user_id=user_id, key=str(k), value=val_str))
        db.session.commit()


class ParseJob(db.Model):
    __tablename__ = "parse_jobs"

    id = db.Column(db.String(32), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    sha256 = db.Column(db.String(64), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="queued", index=True)
    pages_done = db.Column(db.Integer, nullable=False, default=0)
    total_pages = db.Column(db.Integer, nullable=False, default=0)
    cache_hit = db.Column(db.Boolean, nullable=False, default=False)
    error = db.Column(db.Text, nullable=True)
    result_path = db.Column(db.String(500), nullable=True)
    report_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AuthRateLimit(db.Model):
    """DB-backed rate limiting & lockout for login and registration."""
    __tablename__ = "auth_rate_limits"

    id = db.Column(db.Integer, primary_key=True)
    bucket_key = db.Column(db.String(200), unique=True, nullable=False, index=True)
    attempts_json = db.Column(db.Text, nullable=False, default="[]")
    failures = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Asset(db.Model):
    """Tracks exam/question image assets and whether they reside on server or user's device (IndexedDB)."""

    __tablename__ = "assets"
    __table_args__ = (db.UniqueConstraint("user_id", "asset_key", name="uq_asset_user_key"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=True, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=True, index=True)
    job_id = db.Column(db.String(64), nullable=True, index=True)
    kind = db.Column(db.String(20), nullable=False, default="diagram")  # diagram | page
    asset_key = db.Column(db.String(64), nullable=False, index=True)
    sha256 = db.Column(db.String(64), nullable=True)
    mime_type = db.Column(db.String(64), nullable=False, default="image/webp")
    byte_size = db.Column(db.Integer, nullable=False, default=0)
    rel_path = db.Column(db.String(255), nullable=True)
    storage = db.Column(db.String(20), nullable=False, default="server", index=True)  # server | device
    acked_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "exam_id": self.exam_id,
            "question_id": self.question_id,
            "job_id": self.job_id,
            "kind": self.kind,
            "asset_key": self.asset_key,
            "sha256": self.sha256,
            "mime_type": self.mime_type,
            "byte_size": int(self.byte_size or 0),
            "rel_path": self.rel_path,
            "url": f"/uploads/{self.rel_path}" if self.rel_path and self.storage == "server" else None,
            "storage": self.storage,
            "acked_at": self.acked_at.isoformat() if self.acked_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AdminPinAttempt(db.Model):
    """Per-user and per-IP hashed attempt ledger for Admin PIN brute-force protection."""

    __tablename__ = "admin_pin_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    ip_hash = db.Column(db.String(64), nullable=False, index=True)
    ok = db.Column(db.Boolean, nullable=False, default=False)
    at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class AdminUnlock(db.Model):
    """Active single-session SHA-256 token hash for unlocked Admin access."""

    __tablename__ = "admin_unlocks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_used_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)


class AdminAudit(db.Model):
    """Security audit trail for Admin PIN events and Admin user reads/mutations."""

    __tablename__ = "admin_audit"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    target_user_id = db.Column(db.Integer, nullable=True, index=True)
    target_username = db.Column(db.String(80), nullable=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    ip_hash = db.Column(db.String(64), nullable=False, default="")
    ok = db.Column(db.Boolean, nullable=False, default=True)
    at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id], lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else "cli",
            "target_user_id": self.target_user_id,
            "target_username": self.target_username,
            "action": self.action,
            "ip_hash_prefix": (self.ip_hash or "")[:12],
            "ok": bool(self.ok),
            "at": self.at.isoformat() if self.at else None,
        }


class UserSession(db.Model):
    """Server-side tracked user session linked to signed Flask cookie ef_sid."""

    __tablename__ = "user_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    sid_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    last_seen_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    ended_at = db.Column(db.DateTime, nullable=True, index=True)
    ended_reason = db.Column(db.String(40), nullable=True)
    device_label = db.Column(db.String(60), nullable=False, default="Unknown device")

    def to_dict(self, current_sid_hash: str | None = None, now: datetime | None = None) -> dict:
        ts = now or utcnow()
        max_deadline = self.created_at + timedelta(days=30) if self.created_at else None
        is_expired = bool(max_deadline and ts >= max_deadline)
        is_active = self.ended_at is None and not is_expired
        return {
            "id": self.id,
            "user_id": self.user_id,
            "device_label": self.device_label or "Unknown device",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "ended_reason": self.ended_reason,
            "is_active": is_active,
            "revoked": self.ended_reason in {"revoked", "password_reset", "user_disabled"},
            "is_current": bool(current_sid_hash and is_active and self.sid_hash == current_sid_hash),
        }


class LoginEvent(db.Model):
    """Attempted login audit ledger (success + failure, salted ip_hash, never raw IPs or passwords)."""

    __tablename__ = "login_events"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    username_tried = db.Column(db.String(80), nullable=False, index=True)
    ok = db.Column(db.Boolean, nullable=False, default=False)
    at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    ip_hash = db.Column(db.String(64), nullable=False, default="")
    device_label = db.Column(db.String(60), nullable=False, default="Unknown device")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username_tried": self.username_tried,
            "ok": bool(self.ok),
            "at": self.at.isoformat() if self.at else None,
            "ip_hash_prefix": (self.ip_hash or "")[:12],
            "device_label": self.device_label or "Unknown device",
        }


# ---------------------------------------------------------------------------
# My Arena Models (Strictly Owner-Only — NEVER Exposed in Admin APIs/Exports)
# ---------------------------------------------------------------------------


class ArenaSubject(db.Model):
    __tablename__ = "arena_subjects"
    __table_args__ = (Index("ix_arena_subjects_user_arch", "user_id", "archived"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    color = db.Column(db.String(24), nullable=False, default="#4f46e5")
    icon = db.Column(db.String(40), nullable=False, default="bi-journal-bookmark")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    topics = db.relationship("ArenaTopic", backref="subject", cascade="all, delete-orphan", lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "color": self.color,
            "icon": self.icon,
            "sort_order": int(self.sort_order or 0),
            "archived": bool(self.archived),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ArenaTopic(db.Model):
    __tablename__ = "arena_topics"
    __table_args__ = (Index("ix_arena_topics_user_subj", "user_id", "subject_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("arena_subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id = db.Column(db.Integer, nullable=True, index=True)
    name = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="not_started")
    confidence = db.Column(db.Integer, nullable=False, default=3)
    est_minutes = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "status": self.status,
            "confidence": int(self.confidence or 3),
            "est_minutes": self.est_minutes,
            "notes": self.notes or "",
            "sort_order": int(self.sort_order or 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ArenaRoutine(db.Model):
    __tablename__ = "arena_routines"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True)
    recurrence = db.Column(db.String(24), nullable=False, default="daily")
    days_mask = db.Column(db.String(32), nullable=False, default="0,1,2,3,4,5,6")
    est_minutes = db.Column(db.Integer, nullable=False, default=30)
    priority = db.Column(db.Integer, nullable=False, default=2)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "subject_id": self.subject_id,
            "topic_id": self.topic_id,
            "recurrence": self.recurrence,
            "days_mask": self.days_mask,
            "est_minutes": int(self.est_minutes or 30),
            "priority": int(self.priority or 2),
            "active": bool(self.active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ArenaTask(db.Model):
    __tablename__ = "arena_tasks"
    __table_args__ = (
        db.UniqueConstraint("routine_id", "date", name="uq_arena_tasks_routine_date"),
        Index("ix_arena_tasks_user_date", "user_id", "date", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    routine_id = db.Column(db.Integer, db.ForeignKey("arena_routines.id", ondelete="SET NULL"), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(240), nullable=False)
    date = db.Column(db.String(10), nullable=False)
    due_at = db.Column(db.String(32), nullable=True)
    est_minutes = db.Column(db.Integer, nullable=True)
    actual_minutes = db.Column(db.Integer, nullable=False, default=0)
    priority = db.Column(db.Integer, nullable=False, default=2)
    status = db.Column(db.String(20), nullable=False, default="todo")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    done_at = db.Column(db.DateTime, nullable=True)
    carry_over_count = db.Column(db.Integer, nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "routine_id": self.routine_id,
            "subject_id": self.subject_id,
            "topic_id": self.topic_id,
            "title": self.title,
            "date": self.date,
            "due_at": self.due_at,
            "est_minutes": self.est_minutes,
            "actual_minutes": int(self.actual_minutes or 0),
            "priority": int(self.priority or 2),
            "status": self.status,
            "sort_order": int(self.sort_order or 0),
            "done_at": self.done_at.isoformat() if self.done_at else None,
            "carry_over_count": int(self.carry_over_count or 0),
            "notes": self.notes or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ArenaTimeLog(db.Model):
    __tablename__ = "arena_time_logs"
    __table_args__ = (Index("ix_arena_timelogs_user_date", "user_id", "local_date"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    task_id = db.Column(db.Integer, db.ForeignKey("arena_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True)
    source = db.Column(db.String(24), nullable=False, default="manual")
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)
    duration_sec = db.Column(db.Integer, nullable=False, default=0)
    active = db.Column(db.Boolean, nullable=False, default=False, index=True)
    note = db.Column(db.String(300), nullable=False, default="")
    local_date = db.Column(db.String(10), nullable=False, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "task_id": self.task_id,
            "subject_id": self.subject_id,
            "topic_id": self.topic_id,
            "source": self.source,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_sec": int(self.duration_sec or 0),
            "active": bool(self.active),
            "note": self.note or "",
            "local_date": self.local_date,
        }


class ArenaGoal(db.Model):
    __tablename__ = "arena_goals"
    __table_args__ = (Index("ix_arena_goals_user_status", "user_id", "status"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    why = db.Column(db.String(400), nullable=False, default="")
    category = db.Column(db.String(40), nullable=False, default="Exam")
    target_date = db.Column(db.String(10), nullable=True)
    metric_type = db.Column(db.String(40), nullable=False, default="manual")
    target_value = db.Column(db.Float, nullable=False, default=100.0)
    current_value = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(24), nullable=False, default="active")
    achieved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    milestones = db.relationship("ArenaMilestone", backref="goal", cascade="all, delete-orphan", order_by="ArenaMilestone.sort_order, ArenaMilestone.id", lazy="selectin")

    def to_dict(self) -> dict:
        ms = [m.to_dict() for m in (self.milestones or [])]
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "why": self.why or "",
            "category": self.category,
            "target_date": self.target_date,
            "metric_type": self.metric_type,
            "target_value": float(self.target_value or 100.0),
            "current_value": float(self.current_value or 0.0),
            "status": self.status,
            "achieved_at": self.achieved_at.isoformat() if self.achieved_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "milestones": ms,
        }


class ArenaMilestone(db.Model):
    __tablename__ = "arena_milestones"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("arena_goals.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    done = db.Column(db.Boolean, nullable=False, default=False)
    done_at = db.Column(db.DateTime, nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "goal_id": self.goal_id,
            "title": self.title,
            "done": bool(self.done),
            "done_at": self.done_at.isoformat() if self.done_at else None,
            "sort_order": int(self.sort_order or 0),
        }


class ArenaAffirmation(db.Model):
    __tablename__ = "arena_affirmations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    text = db.Column(db.String(400), nullable=False)
    pinned = db.Column(db.Boolean, nullable=False, default=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    repeat_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "text": self.text,
            "pinned": bool(self.pinned),
            "active": bool(self.active),
            "repeat_count": int(self.repeat_count or 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ArenaAffirmationLog(db.Model):
    __tablename__ = "arena_affirmation_logs"
    __table_args__ = (
        db.UniqueConstraint("user_id", "affirmation_id", "local_date", name="uq_arena_afflog_user_aff_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    affirmation_id = db.Column(db.Integer, db.ForeignKey("arena_affirmations.id", ondelete="CASCADE"), nullable=False, index=True)
    local_date = db.Column(db.String(10), nullable=False, index=True)
    count = db.Column(db.Integer, nullable=False, default=1)
    logged_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "affirmation_id": self.affirmation_id,
            "local_date": self.local_date,
            "count": int(self.count or 1),
            "logged_at": self.logged_at.isoformat() if self.logged_at else None,
        }


class ArenaVisionItem(db.Model):
    __tablename__ = "arena_vision_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    caption = db.Column(db.String(300), nullable=False, default="")
    image_key = db.Column(db.String(120), nullable=True)
    image_url = db.Column(db.String(300), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "caption": self.caption or "",
            "image_key": self.image_key,
            "image_url": self.image_url,
            "sort_order": int(self.sort_order or 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ArenaDailyNote(db.Model):
    __tablename__ = "arena_daily_notes"
    __table_args__ = (Index("ix_arena_daily_notes_user_date", "user_id", "local_date"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    local_date = db.Column(db.String(10), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False, default="")
    content_md = db.Column(db.Text, nullable=False, default="")
    mood = db.Column(db.Integer, nullable=True)
    energy = db.Column(db.Integer, nullable=True)
    tags_json = db.Column(db.Text, nullable=False, default="[]")
    linked_error_ids_json = db.Column(db.Text, nullable=False, default="[]")
    attachments_json = db.Column(db.Text, nullable=False, default="[]")
    rev = db.Column(db.Integer, nullable=False, default=0)
    is_day_note = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    @property
    def tags(self) -> list[str]:
        try:
            v = json.loads(self.tags_json or "[]")
            return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) else []
        except Exception:
            return []

    @tags.setter
    def tags(self, val: list[str] | None) -> None:
        self.tags_json = json.dumps([str(x).strip()[:40] for x in (val or []) if str(x).strip()][:20])

    @property
    def linked_error_ids(self) -> list[int]:
        try:
            v = json.loads(self.linked_error_ids_json or "[]")
            return [int(x) for x in v] if isinstance(v, list) else []
        except Exception:
            return []

    @linked_error_ids.setter
    def linked_error_ids(self, val: list[int] | None) -> None:
        self.linked_error_ids_json = json.dumps([int(x) for x in (val or [])][:50])

    @property
    def attachments(self) -> list[dict]:
        try:
            v = json.loads(self.attachments_json or "[]")
            return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []
        except Exception:
            return []

    @attachments.setter
    def attachments(self, val: list[dict] | None) -> None:
        self.attachments_json = json.dumps((val or [])[:20])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "local_date": self.local_date,
            "title": self.title or "",
            "content_md": self.content_md or "",
            "mood": self.mood,
            "energy": self.energy,
            "tags": self.tags,
            "linked_error_ids": self.linked_error_ids,
            "attachments": self.attachments,
            "rev": int(self.rev or 0),
            "is_day_note": bool(self.is_day_note),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ArenaAchievement(db.Model):
    __tablename__ = "arena_achievements"
    __table_args__ = (db.UniqueConstraint("user_id", "code", name="uq_arena_ach_user_code"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    code = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(240), nullable=False, default="")
    earned_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "code": self.code,
            "title": self.title,
            "description": self.description or "",
            "earned_at": self.earned_at.isoformat() if self.earned_at else None,
        }


class ExamTarget(db.Model):
    __tablename__ = "exam_targets"
    __table_args__ = (
        Index("ix_exam_targets_user_active_pinned", "user_id", "active", "pinned", "exam_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    exam_date = db.Column(db.Date, nullable=False)
    target_metric = db.Column(db.String(16), nullable=False, default="percent")
    target_value = db.Column(db.Float, nullable=False, default=80.0)
    daily_questions_goal = db.Column(db.Integer, nullable=False, default=30)
    daily_hours_goal = db.Column(db.Float, nullable=False, default=2.0)
    pinned = db.Column(db.Boolean, nullable=False, default=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "exam_date": self.exam_date.isoformat() if self.exam_date else None,
            "target_metric": self.target_metric or "percent",
            "target_value": float(self.target_value or 0.0),
            "daily_questions_goal": int(self.daily_questions_goal or 0),
            "daily_hours_goal": float(self.daily_hours_goal or 0.0),
            "pinned": bool(self.pinned),
            "active": bool(self.active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
