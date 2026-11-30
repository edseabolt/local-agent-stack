#!/usr/bin/env python3
"""Generate benchmarks/benchmarks.svg, a snapshot of the current fleet.

For each known model the script picks its latest aggregated report in
benchmarks/ (by the run date in the filename, whatever oMLX version it
came from), renders a self-contained SVG with decode and prefill panels
at pp1024, and can print table cells (mean ± sd / median / min–max) with
--table for use in the benchmark documentation.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median

REPO_ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = REPO_ROOT / "benchmarks"

# Display name -> filename prefix of the report .md files. Only models
# with at least one aggregated report appear in the chart.
MODELS: list[tuple[str, str]] = [
    ("GLM-5.3-Flash", "GLM-5.3-Flash"),
    ("Ornith-1.5-35B-A3B", "Ornith-1.5-35B-A3B"),
    ("Qwen3.8-27B", "Qwen3.8-27B"),
    ("Qwen3.8-Flash-Next", "Qwen3.8-Flash-Next"),
    ("MiniMax-M3.1-Flash", "MiniMax-M3.1-Flash"),
    ("Inkling-2-Small", "Inkling-2-Small"),
]

PP_LEVELS: list[str] = ["1024", "4096", "32768", "131072"]
METRICS: list[str] = ["prefill", "decode", "ttft"]

# One cell of the aggregated table: "486.0 ± 1.9 (CV 0.4%) [483.8–487.2]".
CELL_RE = re.compile(r"([\d.]+) ± ([\d.]+)(?:.*?\[([\d.]+)–([\d.]+)\])?")
ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|")
BATCH_ROW_RE = re.compile(r"^\|\s*(\d+)x\b")
RUN_HEADER_RE = re.compile(r"^### .+-run\d+\.json")
RUN_DATE_RE = re.compile(r"-(\d{8})-\d{6}$")
QUANT_RE = re.compile(r"-(oQ\d+)")
VERSION_RE = re.compile(r"oMLX v(\d+(?:\.\d+)+)")

BAR_COLOR = "#2563eb"

# Context levels charted per panel: (legend label, data pp key, bar color).
CONTEXT_LEVELS: list[tuple[str, str, str]] = [
    ("pp1024", "1024", "#8a8f98"),
    ("pp131072", "131072", "#2563eb"),
]


@dataclass
class ModelReport:
    """One model's latest benchmark report and its parsed cells."""

    prefix: str
    label: str
    path: Path
    data: dict[str, float]


def _cell(row: str, index: int) -> tuple[float, float, float, float] | None:
    """Parse one table cell into (mean, sd, min, max); min/max default to mean.

    Args:
        row: Pipe-delimited markdown table row.
        index: Zero-based cell index after the leading pipe.

    Returns:
        The parsed numbers, or None when the cell is missing or unparsable.
    """
    cells = [c.strip() for c in row.split("|")]
    if index + 1 >= len(cells):
        return None
    text = cells[index + 1]
    match = CELL_RE.match(text)
    if match:
        mean, sd = float(match.group(1)), float(match.group(2))
        lo = float(match.group(3)) if match.group(3) else mean
        hi = float(match.group(4)) if match.group(4) else mean
        return mean, sd, lo, hi
    try:
        value = float(text)
    except ValueError:
        return None
    return value, 0.0, value, value


def parse_report(path: Path) -> dict[str, float]:
    """Parse one aggregated benchmark report.

    Args:
        path: Path to a report .md produced by the benchmark skill.

    Returns:
        Keys "pp:metric" (mean), "pp:metric:sd", "pp:metric:min",
        "pp:metric:max" for prefill/decode/ttft, and "batchN" plus
        "batchN:sd" for the batching table.

    Raises:
        FileNotFoundError: If the report file does not exist.
        ValueError: If the single-request or batching table is missing.
    """
    if not path.exists():
        raise FileNotFoundError(f"report not found: {path}")
    data: dict[str, float] = {}
    in_per_run = False
    for row in path.read_text(encoding="utf-8").splitlines():
        if row.startswith("## Per-run"):
            in_per_run = True
        if in_per_run:
            continue
        if ROW_RE.match(row) and not BATCH_ROW_RE.match(row):
            for offset, metric in enumerate(METRICS):
                cell = _cell(row, offset + 2)
                if cell:
                    _store(data, row.split("|")[1].strip(), metric, cell)
        elif BATCH_ROW_RE.match(row):
            width = BATCH_ROW_RE.match(row).group(1)  # type: ignore[union-attr]
            cell = _cell(row, 2)
            if cell:
                data[f"batch{width}"] = cell[0]
                data[f"batch{width}:sd"] = cell[1]
                data[f"batch{width}:min"] = cell[2]
                data[f"batch{width}:max"] = cell[3]
    if "1024:prefill" not in data or "batch1" not in data:
        raise ValueError(f"unparsable report: {path}")
    return data


def _store(data: dict[str, float], pp: str, metric: str,
           cell: tuple[float, float, float, float]) -> None:
    """Store one parsed cell under its pp:metric keys.

    Args:
        data: Accumulating parse results.
        pp: Prompt-length row label.
        metric: One of prefill/decode/ttft.
        cell: (mean, sd, min, max) tuple.
    """
    data[f"{pp}:{metric}"] = cell[0]
    data[f"{pp}:{metric}:sd"] = cell[1]
    data[f"{pp}:{metric}:min"] = cell[2]
    data[f"{pp}:{metric}:max"] = cell[3]


def parse_median(path: Path, pp: str, metric: str) -> float:
    """Middle of the three per-run values for one pp/metric cell.

    Args:
        path: Report .md containing "## Per-run tables (n=3)".
        pp: Prompt-length row label, e.g. "1024".
        metric: Column name: prefill, decode, or ttft.

    Returns:
        The median (middle of 3) per-run value.

    Raises:
        ValueError: If fewer than three per-run values are found.
    """
    column = METRICS.index(metric) + 2
    per_pp = _per_pp_values(path, pp, column)
    if len(per_pp) < 3:
        raise ValueError(f"fewer than 3 per-run values in {path}")
    return float(median(per_pp))


def _per_pp_values(path: Path, pp: str, column: int) -> list[float]:
    """Collect one column's values at one pp across all per-run tables.

    Args:
        path: Report .md with per-run tables.
        pp: Prompt-length row label.
        column: Zero-based cell index of the metric column.

    Returns:
        Up to three values, one per run.
    """
    values: list[float] = []
    in_run = False
    for row in path.read_text(encoding="utf-8").splitlines():
        if RUN_HEADER_RE.match(row):
            in_run = True
        elif row.startswith("## "):
            in_run = False
        elif in_run and row.startswith(f"| {pp} "):
            cell = _cell(row, column)
            if cell:
                values.append(cell[0])
    return values


def find_latest_report(prefix: str) -> Path:
    """Locate a model's newest aggregated report in benchmarks/.

    Args:
        prefix: Model filename prefix.

    Returns:
        Path to the aggregated report with the newest run date in its
        filename. Per-run raw files (containing "-run") are excluded.

    Raises:
        FileNotFoundError: If no aggregated report matches the prefix.
    """
    reports = [p for p in BENCH_DIR.glob(f"{prefix}*.md") if "-run" not in p.stem]
    if not reports:
        raise FileNotFoundError(f"no aggregated report for {prefix} in {BENCH_DIR}")

    def run_date(path: Path) -> str:
        match = RUN_DATE_RE.search(path.stem)
        return match.group(1) if match else ""

    return max(reports, key=lambda p: (run_date(p), p.stem))


def _report_label(display_name: str, path: Path) -> str:
    """Build the axis label: model, quant, and the run's version and date.

    Args:
        display_name: Human-readable model name.
        path: The aggregated report the numbers come from.

    Returns:
        "Name oQn (oMLX vX.Y.Z, YYYY-MM-DD)"; unknown parts are omitted.
    """
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:5])
    version_match = VERSION_RE.search(head)
    date_match = RUN_DATE_RE.search(path.stem)
    quant_match = QUANT_RE.search(path.stem)
    name = display_name
    if quant_match:
        name = f"{name} {quant_match.group(1)}"
    parts: list[str] = []
    if version_match:
        parts.append(f"oMLX v{version_match.group(1)}")
    if date_match:
        d = date_match.group(1)
        parts.append(f"{d[:4]}-{d[4:6]}-{d[6:]}")
    suffix = f" ({', '.join(parts)})" if parts else ""
    return f"{name}{suffix}"


def collect() -> dict[str, ModelReport]:
    """Parse every model's latest report.

    Returns:
        Model snapshots keyed by filename prefix.

    Raises:
        FileNotFoundError: If any known model has no aggregated report.
    """
    snapshots: dict[str, ModelReport] = {}
    for display_name, prefix in MODELS:
        path = find_latest_report(prefix)
        snapshots[prefix] = ModelReport(
            prefix=prefix,
            label=_report_label(display_name, path),
            path=path,
            data=parse_report(path),
        )
    return snapshots


def _bar(svg: list[str], y: float, value: float, max_value: float,
         x_label: int, color: str) -> None:
    """Append one bar and its value label to the SVG fragment list.

    Args:
        svg: Accumulating SVG lines.
        y: Top of the bar.
        value: Data value; bar width scales against max_value.
        max_value: Panel maximum used for scaling.
        x_label: X position where the bar starts.
        color: Bar fill color.
    """
    width = value / (max_value * 1.15) * 480
    svg.append(
        f'  <rect x="{x_label}" y="{y:.1f}" width="{width:.1f}" '
        f'height="18" fill="{color}"/>'
    )
    svg.append(
        f'  <text x="{x_label + width + 6:.1f}" y="{y + 13:.1f}" '
        f'font-size="11" fill="#1f2328">{value:.1f}</text>'
    )


def _legend(svg: list[str], entries: list[tuple[str, str]], x0: float) -> None:
    """Append a color-key legend row to the SVG fragment list.

    Args:
        svg: Accumulating SVG lines.
        entries: (label, color) pairs, laid out left to right.
        x0: X position of the first swatch.
    """
    x = x0
    for label, color in entries:
        svg.append(
            f'  <rect x="{x:.0f}" y="14" width="14" height="14" '
            f'fill="{color}"/>'
        )
        svg.append(
            f'  <text x="{x + 18:.0f}" y="25" font-size="11" '
            f'fill="#1f2328">{label}</text>'
        )
        x += 18 + len(label) * 6.5 + 24


def _panel(svg: list[str], title: str, metric: str,
           snapshots: dict[str, ModelReport], y0: float) -> float:
    """Render one panel of context-paired bars and return its bottom y.

    Args:
        svg: Accumulating SVG lines.
        title: Panel heading.
        metric: Metric key to chart ("decode" or "prefill").
        snapshots: Latest-run snapshots keyed by model prefix.
        y0: Top y of the panel.

    Returns:
        The y coordinate just below the panel.
    """
    max_value = max(
        s.data[f"{pp}:{metric}"] for s in snapshots.values() for _, pp, _ in CONTEXT_LEVELS
    )
    svg.append(
        f'  <text x="20" y="{y0 + 14}" font-size="13" font-weight="bold" '
        f'fill="#1f2328">{title}</text>'
    )
    y = y0 + 26
    for display_name, prefix in MODELS:
        snapshot = snapshots[prefix]
        name, _, detail = snapshot.label.partition(" (")
        svg.append(
            f'  <text x="240" y="{y + 12:.1f}" font-size="11" '
            f'fill="#1f2328" text-anchor="end">{name}</text>'
        )
        if detail:
            svg.append(
                f'  <text x="240" y="{y + 22:.1f}" font-size="9" '
                f'fill="#8a8f98" text-anchor="end">{detail.rstrip(")")}</text>'
            )
        for row, (_, pp, color) in enumerate(CONTEXT_LEVELS):
            _bar(svg, y + row * 20, snapshot.data[f"{pp}:{metric}"],
                 max_value, 246, color)
        y += 44
    return y + 8


def render_svg(snapshots: dict[str, ModelReport]) -> str:
    """Build the complete self-contained SVG document.

    Args:
        snapshots: Latest-run snapshots keyed by model prefix.

    Returns:
        The SVG markup as a string.
    """
    svg: list[str] = []
    _legend(svg, [(label, color) for label, _, color in CONTEXT_LEVELS], 420)
    y = _panel(svg, "Decode tok/s", "decode", snapshots, 40)
    y = _panel(svg, "Prefill tok/s", "prefill", snapshots, y + 10)
    # Canvas height derives from the panel layout so the footer always
    # sits clear below the last bar, with a 12 px bottom margin.
    footer_y = y + 14
    height = int(footer_y) + 12
    svg.insert(0, (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" '
        f'height="{height}" viewBox="0 0 880 {height}" role="img" '
        'font-family="sans-serif">'
    ))
    svg.insert(1, (
        '  <title>Benchmark snapshot: decode and prefill per model at '
        'pp1024 and pp131072, latest run per model</title>'
    ))
    svg.insert(2, f'  <rect width="880" height="{height}" fill="#ffffff"/>')
    svg.append(
        f'  <text x="20" y="{footer_y}" font-size="10" '
        'fill="#1f2328">Generated by scripts/generate_chart.py — latest '
        'aggregated report per model from benchmarks/. Labels show the '
        'oMLX version and date of each model\'s run.</text>'
    )
    svg.append("</svg>")
    return "\n".join(svg) + "\n"


def print_table(snapshots: dict[str, ModelReport]) -> None:
    """Print mean ± sd / median / min–max cells for every model.

    Args:
        snapshots: Latest-run snapshots keyed by model prefix.
    """
    for _, prefix in MODELS:
        if prefix not in snapshots:
            continue
        snapshot = snapshots[prefix]
        print(f"## {snapshot.label}")
        for pp in PP_LEVELS:
            cells = []
            for metric in METRICS:
                med = parse_median(snapshot.path, pp, metric)
                cells.append(
                    f"{snapshot.data[f'{pp}:{metric}']} ± "
                    f"{snapshot.data[f'{pp}:{metric}:sd']} / "
                    f"{med} / {snapshot.data[f'{pp}:{metric}:min']}–"
                    f"{snapshot.data[f'{pp}:{metric}:max']}"
                )
            print(f"pp{pp}: prefill {cells[0]} | decode {cells[1]} | ttft {cells[2]}")
        for b in (1, 2, 4):
            key = f"batch{b}"
            print(
                f"batch{b}x: {snapshot.data[key]} ± "
                f"{snapshot.data[f'{key}:sd']} / "
                f"{snapshot.data[f'{key}:min']}–{snapshot.data[f'{key}:max']}"
            )
        print()


def main() -> None:
    """Parse args, collect snapshots, and either print tables or write the SVG."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--table", action="store_true",
        help="print mean ± sd / median / min–max cells instead of writing the SVG",
    )
    args = parser.parse_args()
    snapshots = collect()
    if args.table:
        print_table(snapshots)
        return
    out = BENCH_DIR / "benchmarks.svg"
    out.write_text(render_svg(snapshots), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)