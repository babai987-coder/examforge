"""SQLAlchemy database models, multi-user isolation, and SQLite WAL mode setup."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
import bcrypt
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index, event, text
from sqlalchemy.engine import Engine

db = SQLAlchemy()


def utcnow() -> datetime:
    """Return current UTC datetime (naive for SQLite/Postgres compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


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
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    shuffle_options = db.Column(db.Boolean, nullable=False, default=False)
    source = db.Column(db.String(20), nullable=False, default="pdf")
    pdf_filename = db.Column(db.String(255), nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    questions = db.relationship(
        "Question", backref="exam", cascade="all, delete-orphan", order_by="Question.number", lazy=True
    )
    attempts = db.relationship(
        "Attempt", backref="exam", cascade="all, delete-orphan", order_by="Attempt.started_at.desc()", lazy=True
    )

    def to_dict(self, include_questions: bool = False) -> dict:
        active_qs = [q for q in self.questions if q.deleted_at is None]
        non_retry_submitted = [a for a in self.attempts if a.status == "submitted" and not a.is_retry]
        best_score = max((a.score for a in non_retry_submitted), default=None)
        in_progress = next((a for a in self.attempts if a.status == "in_progress" and not a.is_retry), None)
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "type": self.type,
            "duration_min": self.duration_min,
            "marks_correct": self.marks_correct,
            "marks_negative": self.marks_negative,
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
            "max_score": round(len(active_qs) * self.marks_correct, 2),
            "in_progress_attempt_id": in_progress.id if in_progress else None,
            "has_answer_key": any(bool(q.correct_option) for q in active_qs),
        }
        if include_questions:
            data["questions"] = [q.to_dict() for q in active_qs]
        return data


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
    number = db.Column(db.Integer, nullable=False, index=True)
    question_type = db.Column(db.String(30), nullable=False, default="single_correct")
    text = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255), nullable=True)
    page_image_path = db.Column(db.String(255), nullable=True)
    is_snapshot = db.Column(db.Boolean, nullable=False, default=False)
    options_json = db.Column(db.Text, nullable=False, default="{}")
    correct_option = db.Column(db.String(60), nullable=True)
    explanation = db.Column(db.Text, nullable=True)
    subject = db.Column(db.String(100), nullable=False, default="General", index=True)
    topic = db.Column(db.String(100), nullable=False, default="General")
    difficulty = db.Column(db.String(20), nullable=True, index=True)
    passage = db.Column(db.Text, nullable=True)
    confidence = db.Column(db.Float, nullable=False, default=1.0)
    starred = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    note_rel = db.relationship("Note", backref="question", uselist=False, cascade="all, delete-orphan", lazy=True)
    responses = db.relationship("Response", backref="question", cascade="all, delete-orphan", lazy=True)
    error_entries = db.relationship("ErrorEntry", backref="question", cascade="all, delete-orphan", lazy=True)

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

    def to_dict(self, include_answer: bool = True) -> dict:
        note_txt = ""
        if self.note_rel and self.note_rel.deleted_at is None:
            note_txt = self.note_rel.text
        data = {
            "id": self.id,
            "exam_id": self.exam_id,
            "number": self.number,
            "question_type": self.question_type or "single_correct",
            "text": self.text,
            "image_path": self.image_path,
            "page_image_path": self.page_image_path,
            "is_snapshot": bool(self.is_snapshot),
            "options": self.options,
            "subject": self.subject,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "passage": self.passage,
            "confidence": round(float(self.confidence or 0.0), 2),
            "starred": bool(self.starred),
            "note": note_txt,
        }
        if include_answer:
            data["correct_option"] = self.correct_option
            data["explanation"] = self.explanation or ""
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
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ends_at = db.Column(db.DateTime, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    score = db.Column(db.Float, nullable=False, default=0.0)
    max_score = db.Column(db.Float, nullable=False, default=0.0)
    time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
    remaining_sec = db.Column(db.Integer, nullable=False, default=0)
    tab_switches = db.Column(db.Integer, nullable=False, default=0)
    is_retry = db.Column(db.Boolean, nullable=False, default=False)

    responses = db.relationship("Response", backref="attempt", cascade="all, delete-orphan", lazy=True)

    def authoritative_remaining_sec(self) -> int:
        if self.status == "submitted":
            return 0
        if self.ends_at is not None:
            delta = (self.ends_at - utcnow()).total_seconds()
            return max(0, int(delta))
        return max(0, int(self.remaining_sec or 0))

    def to_dict(self) -> dict:
        attempted_count = sum(1 for r in self.responses if r.chosen_option)
        skipped_count = max(0, len(self.responses) - attempted_count)
        correct_count = sum(1 for r in self.responses if r.is_correct is True)
        wrong_count = sum(1 for r in self.responses if r.chosen_option and r.is_correct is False)
        unscored_count = sum(1 for r in self.responses if r.chosen_option and r.is_correct is None)
        has_answer_key = any(bool(r.question and r.question.correct_option) for r in self.responses)
        return {
            "id": self.id,
            "user_id": self.user_id,
            "exam_id": self.exam_id,
            "exam_title": self.exam.title if self.exam else "",
            "exam_type": self.exam.type if self.exam else "1h",
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
            "server_now": utcnow().isoformat(),
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "status": self.status,
            "score": round(float(self.score or 0.0), 2),
            "max_score": round(float(self.max_score or 0.0), 2),
            "time_spent_sec": self.time_spent_sec,
            "remaining_sec": self.authoritative_remaining_sec(),
            "tab_switches": self.tab_switches,
            "is_retry": self.is_retry,
            "attempted_count": attempted_count,
            "correct_count": correct_count,
            "wrong_count": wrong_count,
            "skipped_count": skipped_count,
            "unscored_count": unscored_count,
            "has_answer_key": has_answer_key,
            "total_questions": len(self.responses),
        }


class Response(db.Model):
    __tablename__ = "responses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("attempts.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    chosen_option = db.Column(db.String(60), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="not_visited")
    marked = db.Column(db.Boolean, nullable=False, default=False)
    time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
    is_correct = db.Column(db.Boolean, nullable=True)
    rev = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "attempt_id": self.attempt_id,
            "question_id": self.question_id,
            "chosen_option": self.chosen_option,
            "status": self.status,
            "marked": bool(self.marked),
            "time_spent_sec": self.time_spent_sec,
            "is_correct": self.is_correct,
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

    def to_dict(self, resp: Response | None = None) -> dict:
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
            "time_spent_sec": resp.time_spent_sec if resp else 0,
            "question": q.to_dict(include_answer=True) if q else None,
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
