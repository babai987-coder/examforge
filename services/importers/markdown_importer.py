"""Structured Markdown / TXT / ZIP / JSON / IPYNB STEM Importer & Exporters."""

from __future__ import annotations

import json
import re
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any

from models import Asset, compute_asset_key, db
from services.importers.core import (
    CHOICE_QTYPES,
    FIG_LINK_RE,
    build_validation_report,
    parse_v1_structured_lines,
)
from services.takeaways import extract_author_takeaway
from services.job_manager import compute_sha256
from services.key_alignment import build_alignment_preview

MAX_MARKDOWN_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_ZIP_UNCOMPRESSED_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_ZIP_ENTRIES = 150
_ALLOWED_ZIP_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}

_MD_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


class MarkdownImporter:
    """Wrapper importer keeping BaseImporter contract cleanly."""

    source_type = "markdown"

    def parse(self, source: str, max_pages: int = 200):
        return parse_markdown(source)["questions"]


def parse_markdown(
    raw_text: str,
    *,
    filename: str = "markdown_import.md",
    extra_assets: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Parse structured STEM / Format V1 / V1.1 / V1.2 Markdown via shared core parser."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Please paste or upload Markdown questions first.")
    raw_bytes = raw_text.encode("utf-8")
    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
        raise ValueError("Markdown input exceeds 2 MB limit.")

    lines = raw_text.splitlines()
    recs = [
        {
            "text": ln,
            "line_no": idx + 1,
            "page": 1,
            "x0": 0.0,
            "y0": float(idx * 14),
            "x1": 500.0,
            "y1": float(idx * 14 + 12),
        }
        for idx, ln in enumerate(lines)
    ]

    questions, meta = parse_v1_structured_lines(recs, source="markdown")
    if not questions:
        raise ValueError(
            "No questions detected. Start each question with Q1., Q2. or 1., and options with A) B) C) D)."
        )

    for q in questions:
        q.pop("passage_id", None)
        if not q.get("page_number"):
            q["page_number"] = 1

    entries = meta.get("key_entries") or []
    alignment = build_alignment_preview(questions, entries, key_embedded_in_pdf=bool(entries))
    if alignment and alignment.get("confidence") == "exact" and not alignment.get("bad_letter_positions"):
        alignment["needs_alignment"] = False
    report = build_validation_report(questions)

    return {
        "source": "markdown",
        "filename": filename,
        "page_count": 1,
        "page_images": [],
        "page_thumbs": [],
        "exam_meta": meta.get("exam_meta"),
        "groups": meta.get("groups") or [],
        "validation_banner": meta.get("validation_banner"),
        "has_answer_key": bool(meta.get("has_answer_key")),
        "key_entries": entries,
        "key_alignment": alignment,
        "questions": questions,
        "validation_report": report,
        "diagnostics": meta.get("diagnostics") or [],
        "warnings": list(meta.get("v1_errors") or [])[:12],
        "assets": extra_assets or [],
    }


def _rewrite_figure_refs(text: str, path_to_asset: dict[str, dict[str, Any]]) -> str:
    """Replace local markdown image refs (e.g. ![alt](images/plot.png)) with ![alt](fig:asset_key)."""
    if not text or not path_to_asset:
        return text

    def _sub(match: re.Match[str]) -> str:
        alt = match.group(1) or ""
        raw_href = (match.group(2) or "").strip()
        cap = match.group(3)
        if raw_href.startswith(("fig:", "asset:", "data:")):
            return match.group(0)
        norm_href = PurePosixPath(raw_href.lstrip("./")).as_posix()
        asset_info = path_to_asset.get(norm_href) or path_to_asset.get(PurePosixPath(norm_href).name)
        if not asset_info:
            return match.group(0)
        cap_part = f' "{cap}"' if cap is not None else ""
        return f"![{alt}](fig:{asset_info['asset_key']}{cap_part})"

    return FIG_LINK_RE.sub(_sub, text)


def parse_markdown_zip(
    raw_bytes: bytes,
    *,
    upload_dir: str | Path,
    user_id: int,
    job_id: str,
    filename: str = "bundle.zip",
) -> dict[str, Any]:
    """Extract Markdown + local image assets from ZIP securely, resolving filenames to Asset keys."""
    if len(raw_bytes) > 25 * 1024 * 1024:
        raise ValueError("ZIP file exceeds 25 MB limit.")
    try:
        zf = zipfile.ZipFile(BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded file is not a valid ZIP archive.") from exc

    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ValueError(f"ZIP contains too many entries (max {MAX_ZIP_ENTRIES}).")

    total_uncompressed = 0
    md_candidates: list[tuple[int, str, str]] = []
    img_entries: list[zipfile.ZipInfo] = []

    for info in infos:
        if info.is_dir():
            continue
        name = info.filename.replace("\\", "/")
        if "__MACOSX/" in name or name.startswith("."):
            continue
        posix = PurePosixPath(name)
        if posix.is_absolute() or ".." in posix.parts:
            raise ValueError(f"Unsafe path in ZIP archive: {name}")
        # Reject POSIX symlinks (external_attr mode 0o120000)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError("ZIP archive cannot contain symbolic links.")
        total_uncompressed += max(0, int(info.file_size))
        if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
            raise ValueError("ZIP uncompressed content exceeds 20 MB safety cap.")
        suf = posix.suffix.lower()
        if suf in {".md", ".txt", ".markdown"}:
            txt = zf.read(info).decode("utf-8", errors="replace")
            md_candidates.append((len(txt), posix.as_posix(), txt))
        elif suf in _ALLOWED_ZIP_IMG_EXTS:
            img_entries.append(info)

    if not md_candidates:
        raise ValueError("ZIP archive must include at least one .md or .txt file.")

    # Choose primary markdown document (prefer index.md/questions.md or largest)
    md_candidates.sort(
        key=lambda item: (
            0 if PurePosixPath(item[1]).name.lower() in {"questions.md", "exam.md", "index.md", "readme.md"} else 1,
            -item[0],
        )
    )
    _sz, md_rel_name, md_text = md_candidates[0]

    upload_root = Path(upload_dir).resolve()
    dest_dir = (upload_root / str(user_id) / job_id).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    path_to_asset: dict[str, dict[str, Any]] = {}
    created_assets: list[dict[str, Any]] = []
    for idx, info in enumerate(img_entries[:100]):
        img_bytes = zf.read(info)
        if len(img_bytes) > 5 * 1024 * 1024:
            continue
        posix = PurePosixPath(info.filename.replace("\\", "/"))
        safe_fname = f"zip_{idx}_{re.sub(r'[^A-Za-z0-9._-]+', '_', posix.name)}"
        out_path = (dest_dir / safe_fname).resolve()
        out_path.write_bytes(img_bytes)
        rel = out_path.relative_to(upload_root).as_posix()
        akey = compute_asset_key(user_id, rel)
        sha = compute_sha256(out_path)
        mime = _MD_MIME.get(posix.suffix.lower(), "image/png")
        asset = Asset.query.filter_by(user_id=user_id, asset_key=akey).first()
        if asset is None:
            asset = Asset(
                user_id=user_id,
                job_id=job_id,
                kind="diagram",
                asset_key=akey,
                sha256=sha,
                mime_type=mime,
                byte_size=len(img_bytes),
                rel_path=rel,
                storage="server",
            )
            db.session.add(asset)
        adict = {
            "asset_key": akey,
            "sha256": sha,
            "mime_type": mime,
            "byte_size": len(img_bytes),
            "rel_path": rel,
            "storage": "server",
            "url": f"/uploads/{rel}",
        }
        path_to_asset[posix.as_posix()] = adict
        path_to_asset[posix.name] = adict
        created_assets.append(adict)

    if created_assets:
        db.session.commit()

    rewritten_md = _rewrite_figure_refs(md_text, path_to_asset)
    return parse_markdown(rewritten_md, filename=filename or md_rel_name, extra_assets=created_assets)


def parse_json_exam(raw_text: str, *, filename: str = "exam.json") -> dict[str, Any]:
    """Import ExamForge lossless V1.2 JSON schema safely."""
    raw_bytes = raw_text.encode("utf-8")
    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
        raise ValueError("JSON import exceeds 2 MB limit.")
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON file: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object.")
    raw_qs = data.get("questions")
    if not isinstance(raw_qs, list) or not raw_qs:
        raise ValueError("JSON must include a non-empty 'questions' array.")

    exam_info = data.get("exam") if isinstance(data.get("exam"), dict) else data
    exam_meta = {
        "title": str(exam_info.get("title") or filename.rsplit(".", 1)[0])[:200],
        "type": exam_info.get("type") if exam_info.get("type") in {"1h", "2h", "3h"} else "1h",
        "marks_correct": float(exam_info.get("marks_correct") or 4.0),
        "marks_negative": float(exam_info.get("marks_negative") or 0.0),
        "submit_unlock_minutes": exam_info.get("submit_unlock_minutes"),
    }
    groups = data.get("groups") if isinstance(data.get("groups"), list) else []

    normalized_qs: list[dict[str, Any]] = []
    for idx, qd in enumerate(raw_qs, start=1):
        if not isinstance(qd, dict):
            continue
        qnum = int(qd.get("number") or idx)
        qtype = str(qd.get("question_type") or "single_correct")
        normalized_qs.append(
            {
                "number": qnum,
                "source_number": int(qd.get("source_number") or qnum),
                "position": idx,
                "question_type": qtype,
                "text": str(qd.get("text") or ""),
                "options": qd.get("options") if isinstance(qd.get("options"), dict) else {},
                "option_label_style": qd.get("option_label_style") or "alpha",
                "correct_option": qd.get("correct_option"),
                "answer_source": qd.get("answer_source") or "verified",
                "answer_kind": qd.get("answer_kind") or "text",
                "accepted_answers": qd.get("accepted_answers") or [],
                "abs_tol": float(qd.get("abs_tol") or 0.0),
                "rel_tol": float(qd.get("rel_tol") or 0.0),
                "blank_count": max(1, int(qd.get("blank_count") or 1)),
                "marks_correct": qd.get("marks_correct"),
                "marks_negative": qd.get("marks_negative"),
                "explanation": str(qd.get("explanation") or ""),
                "takeaway": (str(qd.get("takeaway") or "").strip()[:300] or extract_author_takeaway(str(qd.get("explanation") or "")) or None),
                "subject": str(qd.get("subject") or "General")[:100],
                "topic": str(qd.get("topic") or "General")[:100],
                "topic_path": qd.get("topic_path"),
                "tags": qd.get("tags") if isinstance(qd.get("tags"), list) else [],
                "year": qd.get("year"),
                "source": qd.get("source"),
                "content_format": "plain" if qd.get("content_format") == "plain" else "md",
                "model_answer": qd.get("model_answer"),
                "rubric": qd.get("rubric") if isinstance(qd.get("rubric"), list) else [],
                "word_min": qd.get("word_min"),
                "word_max": qd.get("word_max"),
                "figures": qd.get("figures") if isinstance(qd.get("figures"), list) else [],
                "group_id": qd.get("group_id"),
                "difficulty": qd.get("difficulty"),
                "passage": qd.get("passage"),
                "confidence": 1.0,
                "image_path": qd.get("image_path"),
                "page_image_path": qd.get("page_image_path"),
                "page_thumb_path": None,
                "is_snapshot": bool(qd.get("is_snapshot", False)),
                "page_number": 1,
                "low_confidence": False,
                "warnings": [],
                "parse_warnings": [],
            }
        )

    report = build_validation_report(normalized_qs)
    return {
        "source": "markdown",
        "filename": filename,
        "page_count": 1,
        "page_images": [],
        "page_thumbs": [],
        "exam_meta": exam_meta,
        "groups": groups,
        "validation_banner": "Format V1.2 JSON verified",
        "has_answer_key": any(bool(q.get("correct_option") or q.get("accepted_answers") or q.get("model_answer")) for q in normalized_qs),
        "key_entries": [],
        "key_alignment": None,
        "questions": normalized_qs,
        "validation_report": report,
        "diagnostics": [],
        "warnings": [],
        "assets": [],
    }


def parse_ipynb_notebook(raw_text: str, *, filename: str = "notebook.ipynb") -> dict[str, Any]:
    """Convert Jupyter .ipynb cells (markdown + code + text outputs) safely into Markdown questions without execution."""
    if len(raw_text.encode("utf-8")) > MAX_MARKDOWN_BYTES:
        raise ValueError("Notebook exceeds 2 MB limit.")
    try:
        nb = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid .ipynb file: {exc}") from exc

    cells = nb.get("cells") if isinstance(nb, dict) else None
    if not isinstance(cells, list) or not cells:
        raise ValueError("Notebook contains no cells.")

    md_parts: list[str] = []
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        ctype = cell.get("cell_type")
        src = cell.get("source")
        body = "".join(src) if isinstance(src, list) else str(src or "")
        if not body.strip():
            continue
        if ctype == "markdown":
            md_parts.append(body.strip())
        elif ctype == "code":
            md_parts.append(f"```python\n{body.rstrip()}\n```")
            outputs = cell.get("outputs") or []
            txt_outs: list[str] = []
            for out in outputs[:3]:
                if not isinstance(out, dict):
                    continue
                if "text" in out:
                    t = "".join(out["text"]) if isinstance(out["text"], list) else str(out["text"])
                    if t.strip():
                        txt_outs.append(t.strip()[:400])
                elif isinstance(out.get("data"), dict) and "text/plain" in out["data"]:
                    t_raw = out["data"]["text/plain"]
                    t = "".join(t_raw) if isinstance(t_raw, list) else str(t_raw)
                    if t.strip():
                        txt_outs.append(t.strip()[:400])
            if txt_outs:
                md_parts.append("Output:\n```text\n" + "\n".join(txt_outs) + "\n```")

    combined = "\n\n".join(md_parts)
    try:
        return parse_markdown(combined, filename=filename)
    except ValueError:
        # Fallback: treat each markdown+following code block pair as a short_answer question cleanly
        synth_lines = [f"# {filename.rsplit('.', 1)[0]}", "", f"Q1. [Type: short_answer] Review the notebook snippet:\n\n{combined}"]
        return parse_markdown("\n".join(synth_lines), filename=filename)


def export_exam_as_json(exam: Any) -> dict[str, Any]:
    """Export published Exam cleanly in lossless versioned V1.2 JSON schema."""
    return {
        "schema_version": "1.2",
        "format": "examforge_v1_2",
        "exam": {
            "title": exam.title,
            "type": exam.type,
            "duration_min": exam.duration_min,
            "marks_correct": exam.marks_correct,
            "marks_negative": exam.marks_negative,
            "submit_unlock_minutes": exam.submit_unlock_minutes,
            "shuffle_questions": bool(exam.shuffle_questions),
            "shuffle_options": bool(exam.shuffle_options),
        },
        "groups": [g.to_dict() for g in (exam.question_groups or [])],
        "questions": [q.to_dict(include_answer=True) for q in sorted(exam.questions, key=lambda x: x.number) if q.deleted_at is None],
    }


def export_exam_as_markdown(exam: Any) -> str:
    """Export published Exam cleanly into Format V1.2 Markdown supporting full round-trip."""
    lines: list[str] = [
        "FORMAT: V1.2",
        f"EXAM TITLE: {exam.title}",
        f"EXAM TYPE: {exam.type}",
        f"MARKS PER CORRECT: {exam.marks_correct}",
        f"NEGATIVE MARKING: {exam.marks_negative}",
        "",
    ]
    groups_by_id = {g.group_key: g for g in (exam.question_groups or [])}
    emitted_groups: set[str] = set()
    active_subj = None
    active_topic_path = None
    ans_lines: list[str] = []
    sol_lines: list[str] = []

    active_qs = [q for q in sorted(exam.questions, key=lambda x: x.number) if q.deleted_at is None]
    for q in active_qs:
        subj = q.subject or "General"
        tpath = q.topic_path
        if subj != active_subj:
            lines.append(f"## {subj}")
            lines.append("")
            active_subj = subj
            active_topic_path = None
        if tpath and tpath != active_topic_path and "/" in tpath:
            sub_part = tpath.split("/", 1)[1].strip()
            if sub_part:
                lines.append(f"### {sub_part}")
                lines.append("")
            active_topic_path = tpath

        if q.group_id and q.group_id in groups_by_id and q.group_id not in emitted_groups:
            grp = groups_by_id[q.group_id]
            title_attr = f' title="{grp.title}"' if grp.title else ""
            lines.append(f":::group{title_attr}")
            lines.append(grp.content or "")
            lines.append(":::")
            lines.append("")
            emitted_groups.add(q.group_id)

        tags_meta: list[str] = []
        if q.question_type and q.question_type != "single_correct":
            tags_meta.append(f"type={q.question_type}")
        if q.marks_correct is not None:
            tags_meta.append(f"marks={q.marks_correct:g}")
        if q.marks_negative is not None:
            tags_meta.append(f"negative={q.marks_negative:g}")
        if q.difficulty:
            tags_meta.append(f"difficulty={q.difficulty}")
        if q.answer_kind and q.answer_kind != "text":
            tags_meta.append(f"answer_kind={q.answer_kind}")
        if q.tags:
            tags_meta.append('tags="' + ",".join(q.tags) + '"')
        if q.year:
            tags_meta.append(f"year={q.year}")
        if q.source:
            tags_meta.append(f'source="{q.source}"')
        if q.word_min is not None:
            tags_meta.append(f"word_min={q.word_min}")
        if q.word_max is not None:
            tags_meta.append(f"word_max={q.word_max}")
        if q.content_format == "plain":
            tags_meta.append("format=plain")

        attr_suffix = (" {" + " ".join(tags_meta) + "}") if tags_meta else ""
        stem_lines = (q.text or "").splitlines() or [""]
        lines.append(f"Q{q.number}. {stem_lines[0]}{attr_suffix}".rstrip())
        for sl in stem_lines[1:]:
            lines.append(sl)

        if q.question_type in CHOICE_QTYPES and q.options:
            for k in sorted(q.options.keys()):
                lines.append(f"{k}) {q.options[k]}")

        if q.model_answer:
            lines.append(f"Model answer: {q.model_answer}")
        if q.rubric:
            lines.append("Rubric:")
            for pt in q.rubric:
                kw_str = (" [keywords: " + ", ".join(pt.get("keywords") or []) + "]") if pt.get("keywords") else ""
                lines.append(f"- {pt.get('text', '')} ({pt.get('marks', 1):g}m){kw_str}")
        lines.append("")

        if q.correct_option:
            ans_lines.append(f"{q.number}. {q.correct_option}")
        if q.explanation or getattr(q, "takeaway", None):
            ans_tok = q.correct_option or "-"
            exp_body = q.explanation or ""
            sol_lines.append(f"S{q.number}. Answer: {ans_tok}. {exp_body}".rstrip())
            if getattr(q, "takeaway", None) and (q.takeaway not in exp_body):
                sol_lines.append(f"Takeaway: {q.takeaway}")

    if ans_lines:
        lines.append("=== ANSWER KEY ===")
        lines.extend(ans_lines)
        lines.append("")
    if sol_lines:
        lines.append("=== SOLUTIONS ===")
        lines.extend(sol_lines)
        lines.append("")
    return "\n".join(lines).strip() + "\n"
