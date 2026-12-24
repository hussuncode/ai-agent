import csv
import io
from pathlib import Path

from pydantic import BaseModel, Field

from agent.tools.tool import Tool

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MAX_FILE_BYTES = 1_000_000
MAX_PREVIEW_CHARS = 4000
BLOCKED_DIRS = {".git", ".venv", "node_modules", "__pycache__"}


class SummarizeFileArgs(BaseModel):
    path: str = Field(
        description=(
            "Relative path to a text or CSV file inside this project folder, "
            "e.g. 'package.json', 'server/main.py', or 'data/sales.csv'"
        )
    )
    max_preview_lines: int = Field(
        default=15,
        ge=1,
        le=50,
        description="Maximum number of sample lines or rows to include in the summary",
    )


def _resolve_safe_path(raw_path: str) -> Path:
    cleaned = raw_path.strip()
    if not cleaned:
        raise ValueError("Please provide a file path.")

    candidate = (PROJECT_ROOT / cleaned).resolve()
    if not candidate.is_relative_to(PROJECT_ROOT):
        raise ValueError("Access denied: path must stay inside the project folder.")

    rel_parts = candidate.relative_to(PROJECT_ROOT).parts
    if any(part in BLOCKED_DIRS or part.startswith(".env") for part in rel_parts):
        raise ValueError("Access denied: cannot read environment or dependency directories.")

    if not candidate.exists():
        raise FileNotFoundError(f"File not found: {cleaned}")
    if not candidate.is_file():
        raise ValueError(f"Path is not a file: {cleaned}")

    size = candidate.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(
            f"File is too large ({size:,} bytes; max {MAX_FILE_BYTES:,} bytes)."
        )

    return candidate


def _summarize_csv(rel_path: str, text: str, delimiter: str, max_rows: int) -> str:
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        return f"CSV file '{rel_path}' is empty."

    headers = rows[0]
    data_rows = rows[1:]
    lines = [
        f"CSV Summary for '{rel_path}':",
        f"- Columns ({len(headers)}): {', '.join(headers)}",
        f"- Data rows: {len(data_rows)}",
    ]

    if data_rows:
        lines.append("- Column stats:")
        for idx, name in enumerate(headers):
            values = [row[idx].strip() for row in data_rows if idx < len(row) and row[idx].strip()]
            numeric: list[float] = []
            for val in values:
                try:
                    numeric.append(float(val))
                except ValueError:
                    numeric = []
                    break

            missing = len(data_rows) - len(values)
            if numeric:
                mean = sum(numeric) / len(numeric)
                lines.append(
                    f"  - {name}: numeric, count={len(numeric)}, missing={missing}, "
                    f"min={min(numeric):g}, max={max(numeric):g}, avg={mean:.2f}"
                )
            else:
                unique_samples = list(dict.fromkeys(values))[:4]
                preview = ", ".join(unique_samples) if unique_samples else "none"
                lines.append(
                    f"  - {name}: text, non-empty={len(values)}, missing={missing}, "
                    f"samples=[{preview}]"
                )

        sample_count = min(max_rows, len(data_rows))
        lines.append(f"- First {sample_count} row(s):")
        for row in data_rows[:sample_count]:
            lines.append("  " + " | ".join(row))

    return "\n".join(lines)


def _summarize_text(rel_path: str, text: str, size: int, max_lines: int) -> str:
    all_lines = text.splitlines()
    non_empty = sum(1 for line in all_lines if line.strip())
    words = len(text.split())

    lines = [
        f"Text Summary for '{rel_path}':",
        f"- Size: {size:,} bytes | Lines: {len(all_lines)} ({non_empty} non-empty) | Words: {words:,}",
    ]

    headings = [line.strip() for line in all_lines if line.lstrip().startswith("#")]
    if headings:
        lines.append("- Headings: " + " | ".join(headings[:10]))

    preview_lines = all_lines[:max_lines]
    preview_text = "\n".join(preview_lines)
    if len(preview_text) > MAX_PREVIEW_CHARS:
        preview_text = preview_text[:MAX_PREVIEW_CHARS] + "\n... (truncated)"

    lines.append(f"- Preview (first {len(preview_lines)} of {len(all_lines)} lines):")
    lines.append(preview_text if preview_text else "(empty file)")

    if len(all_lines) > max_lines:
        lines.append(f"... ({len(all_lines) - max_lines} more line(s) omitted)")

    return "\n".join(lines)


def summarize_file(args: SummarizeFileArgs) -> str:
    """Read a text or CSV file inside the project and return a structured summary."""
    try:
        file_path = _resolve_safe_path(args.path)
        raw = file_path.read_bytes()
    except (OSError, ValueError) as error:
        return f"Could not read file: {error}"

    if b"\x00" in raw:
        return f"Cannot summarize '{args.path}': binary files are not supported."

    text = raw.decode("utf-8", errors="replace")
    rel_path = str(file_path.relative_to(PROJECT_ROOT)).replace("\\", "/")
    suffix = file_path.suffix.lower()

    if suffix == ".csv":
        return _summarize_csv(rel_path, text, ",", args.max_preview_lines)
    if suffix == ".tsv":
        return _summarize_csv(rel_path, text, "\t", args.max_preview_lines)
    return _summarize_text(rel_path, text, len(raw), args.max_preview_lines)


file_summary_tool = Tool(
    name="summarize_file",
    description=(
        "Read a text or CSV file inside the project folder and return statistics, "
        "column summaries (for CSV), and a preview so you can summarize it"
    ),
    args=SummarizeFileArgs,
    execute=summarize_file,
)
