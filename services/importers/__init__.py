"""Importer registry for ExamForge."""

from __future__ import annotations

from services.importers.base import BaseImporter, QuestionDict
from services.importers.pdf_importer import PdfImporter

IMPORTERS: dict[str, type[BaseImporter]] = {
    "pdf": PdfImporter,
}


def get_importer(source_type: str, **kwargs) -> BaseImporter:
    """Return an importer instance for the requested source type."""
    key = (source_type or "").strip().lower()
    if key not in IMPORTERS:
        supported = ", ".join(sorted(IMPORTERS.keys()))
        raise ValueError(f"Unsupported import source '{source_type}'. Supported in Phase 1: {supported}.")
    return IMPORTERS[key](**kwargs)


__all__ = ["BaseImporter", "QuestionDict", "PdfImporter", "get_importer"]

