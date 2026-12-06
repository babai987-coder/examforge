"""Abstract base importer and normalized QuestionDict format."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, TypedDict


class QuestionDict(TypedDict, total=False):
    number: int
    question_type: str
    text: str
    options: dict[str, str]
    correct_option: str | None
    explanation: str
    subject: str
    topic: str
    topic_path: str | None
    tags: list[str]
    year: int | None
    source: str | None
    content_format: str
    model_answer: str | None
    rubric: list[dict]
    word_min: int | None
    word_max: int | None
    figures: list[dict]
    group_id: str | None
    difficulty: str | None
    passage: str | None
    passage_id: str | None
    confidence: float
    image_path: str | None
    page_image_path: str | None
    page_thumb_path: str | None
    is_snapshot: bool
    page_number: int
    low_confidence: bool
    warnings: list[str]


class BaseImporter(ABC):
    """Common interface for all question-source importers."""

    source_type: str = "base"

    @abstractmethod
    def parse(self, source: Any) -> list[QuestionDict]:
        """Parse a source into normalized QuestionDicts."""
        raise NotImplementedError
