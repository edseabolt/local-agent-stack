#!/usr/bin/env python3
"""Unit tests for scripts/generate_chart.py (parser, median, discovery, renderer)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
import unittest
import unittest.mock
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "generate_chart", Path(__file__).resolve().parent / "generate_chart.py"
)
gc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gc)  # type: ignore[union-attr]

FIXTURE_MD = """# Fixture model — oMLX throughput benchmark

3 recorded run(s) aggregated. oMLX v0.7.3. Profile: `code_python`, gen: 256.

## Single request — mean ± stddev (CV%) [min–max], n=3

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 486.0 ± 1.9 (CV 0.4%) [483.8–487.2] | 41.4 ± 1.9 (CV 4.6%) [40.1–43.6] | 2106.9 ± 8.4 (CV 0.4%) [2101.7–2116.6] |
| 4096 | 256 | 560.1 ± 2.4 (CV 0.4%) [557.4–562.1] | 43.2 ± 1.9 (CV 4.3%) [41.0–44.3] | 7312.6 ± 32.3 (CV 0.4%) [7286.4–7348.6] |
| 32768 | 256 | 540.0 ± 1.0 (CV 0.2%) [539.0–541.0] | 60.0 ± 1.0 (CV 1.7%) [59.0–61.0] | 60000.0 ± 100.0 (CV 0.2%) [59900.0–60100.0] |
| 131072 | 256 | 500.0 ± 1.0 (CV 0.2%) [499.0–501.0] | 70.0 ± 1.0 (CV 1.4%) [69.0–71.0] | 200000.0 ± 100.0 (CV 0.1%) [199900.0–200100.0] |

## Batching (pp1024) — mean ± stddev, n=3

| Batch | pp | Aggregate decode tok/s | vs 1x |
|---|---|---|---|
| 1x (single) | 1024 | 41.4 ± 0.0 (CV 0.0%) | 1.00 |
| 2x | 1024 | 42.4 ± 1.5 (CV 3.6%) [40.7–43.7] | 1.02 |
| 4x | 1024 | 80.0 ± 2.0 (CV 2.5%) [78.0–82.0] | 1.93 |

## Per-run tables (n=3)

### fixture-run1.json (`bench-1`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 487.2 | 43.6 | 2101.7 |
| 4096 | 256 | 562.1 | 44.3 | 7286.4 |
| 32768 | 256 | 541.0 | 61.0 | 59900.0 |
| 131072 | 256 | 501.0 | 71.0 | 199900.0 |

### fixture-run2.json (`bench-2`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 483.8 | 40.1 | 2116.6 |
| 4096 | 256 | 557.4 | 41.0 | 7348.6 |
| 32768 | 256 | 539.0 | 59.0 | 60100.0 |
| 131072 | 256 | 499.0 | 69.0 | 200100.0 |

### fixture-run3.json (`bench-3`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 487.0 | 40.5 | 2102.5 |
| 4096 | 256 | 561.0 | 42.0 | 7300.0 |
| 32768 | 256 | 540.0 | 60.0 | 60000.0 |
| 131072 | 256 | 500.0 | 70.0 | 200000.0 |
"""


class ParseReportTests(unittest.TestCase):
    """Tests for parse_report and parse_median against a fixture report."""

    def setUp(self) -> None:
        """Write the fixture report into a temporary directory."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "fixture.md"
        self.path.write_text(FIXTURE_MD, encoding="utf-8")

    def test_missing_report_raises(self) -> None:
        """A nonexistent report path raises FileNotFoundError."""
        with self.assertRaises(FileNotFoundError):
            gc.parse_report(Path(self.tmp.name) / "nope.md")

    def test_aggregated_mean_is_parsed(self) -> None:
        """The mean is the first number before the ± sign."""
        data = gc.parse_report(self.path)
        self.assertEqual(data["1024:prefill"], 486.0)
        self.assertEqual(data["1024:decode"], 41.4)

    def test_min_max_are_parsed(self) -> None:
        """Min and max come from the bracketed range."""
        data = gc.parse_report(self.path)
        self.assertEqual(data["1024:prefill:min"], 483.8)
        self.assertEqual(data["1024:prefill:max"], 487.2)

    def test_batch_row_is_parsed(self) -> None:
        """A 2x batching row lands under the batch2 key."""
        data = gc.parse_report(self.path)
        self.assertEqual(data["batch2"], 42.4)
        self.assertEqual(data["batch2:sd"], 1.5)

    def test_batch_1x_defaults_min_max_to_mean(self) -> None:
        """The 1x row has no range; min/max fall back to the mean."""
        data = gc.parse_report(self.path)
        self.assertEqual(data["batch1"], 41.4)

    def test_median_is_middle_of_three_runs(self) -> None:
        """Median of 40.1, 43.6, 40.5 is 40.5."""
        self.assertEqual(gc.parse_median(self.path, "1024", "decode"), 40.5)

    def test_median_prefill(self) -> None:
        """Median prefill of 487.2, 483.8, 487.0 is 487.0."""
        self.assertEqual(gc.parse_median(self.path, "1024", "prefill"), 487.0)

    def test_unparsable_report_raises(self) -> None:
        """A file without the expected tables raises ValueError."""
        bad = Path(self.tmp.name) / "bad.md"
        bad.write_text("# nothing useful\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            gc.parse_report(bad)


class FindLatestReportTests(unittest.TestCase):
    """Tests for latest-report discovery in a temporary benchmarks dir."""

    def setUp(self) -> None:
        """Point BENCH_DIR at a temp dir with two dated fixture reports."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bench_dir = Path(self.tmp.name)
        for name in (
            "GLM-5.3-Flash-oQ4-mtp-20261021-214649.md",
            "GLM-5.3-Flash-oQ6-mtp-20261115-125007.md",
            "GLM-5.3-Flash-oQ6-mtp-20261115-125007-run1.json.md",
        ):
            (self.bench_dir / name).write_text(FIXTURE_MD, encoding="utf-8")
        self._orig_bench_dir = gc.BENCH_DIR
        gc.BENCH_DIR = self.bench_dir
        self.addCleanup(setattr, gc, "BENCH_DIR", self._orig_bench_dir)

    def test_newest_date_wins(self) -> None:
        """The report with the latest run date in its name is picked."""
        chosen = gc.find_latest_report("GLM-5.3-Flash")
        self.assertEqual(chosen.name, "GLM-5.3-Flash-oQ6-mtp-20261115-125007.md")

    def test_per_run_files_are_excluded(self) -> None:
        """Raw per-run files never win discovery even with a newer date."""
        newer_run = self.bench_dir / "GLM-5.3-Flash-oQ6-mtp-20261201-000000-run1.json.md"
        newer_run.write_text(FIXTURE_MD, encoding="utf-8")
        chosen = gc.find_latest_report("GLM-5.3-Flash")
        self.assertFalse("-run" in chosen.stem)

    def test_missing_model_raises(self) -> None:
        """A model with no reports raises FileNotFoundError."""
        with self.assertRaises(FileNotFoundError):
            gc.find_latest_report("No-Such-Model")


class ReportLabelTests(unittest.TestCase):
    """Tests for the axis label built from a report's version and date."""

    def setUp(self) -> None:
        """Write the fixture report under a dated name in a temp dir."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "MiniMax-M3.1-Flash-oQ6-20261129-202443.md"
        self.path.write_text(FIXTURE_MD, encoding="utf-8")

    def test_label_has_quant_version_and_date(self) -> None:
        """The label combines name, quant, oMLX version, and ISO date."""
        label = gc._report_label("MiniMax-M3.1-Flash", self.path)
        self.assertEqual(
            label, "MiniMax-M3.1-Flash oQ6 (oMLX v0.7.3, 2026-11-29)"
        )

    def test_label_without_quant_omits_it(self) -> None:
        """A filename without an oQ segment yields a quant-less label."""
        path = self.path.with_name("No-Quant-20261129-202443.md")
        path.write_text(FIXTURE_MD, encoding="utf-8")
        label = gc._report_label("No-Quant", path)
        self.assertEqual(label, "No-Quant (oMLX v0.7.3, 2026-11-29)")

    def test_label_without_version_omits_part(self) -> None:
        """A report without a version line yields a date-only label."""
        path = self.path.with_name("No-Version-20261129-202443.md")
        path.write_text("# no version here\n", encoding="utf-8")
        label = gc._report_label("No-Version", path)
        self.assertEqual(label, "No-Version (2026-11-29)")


class PrintTableTests(unittest.TestCase):
    """Tests for the --table output (print_table) against the fixture."""

    def setUp(self) -> None:
        """Build one snapshot from the fixture report."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "GLM-5.3-Flash-oQ6-mtp-20261115-125007.md"
        path.write_text(FIXTURE_MD, encoding="utf-8")
        self.snapshot = gc.ModelReport(
            prefix="GLM-5.3-Flash",
            label="GLM-5.3-Flash oQ6 (oMLX v0.7.3, 2026-11-15)",
            path=path,
            data=gc.parse_report(path),
        )

    def test_table_prints_median_and_cell_format(self) -> None:
        """Cells use 'mean ± sd / median / min–max' and the median appears."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            gc.print_table({"GLM-5.3-Flash": self.snapshot})
        output = buffer.getvalue()
        self.assertIn("487.0", output)  # median prefill at pp1024
        self.assertIn("486.0 ± 1.9 / 487.0 / 483.8–487.2", output)
        self.assertIn("## GLM-5.3-Flash oQ6 (oMLX v0.7.3, 2026-11-15)", output)

    def test_table_prints_batch_rows(self) -> None:
        """Batching rows appear with the same slash-separated format."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            gc.print_table({"GLM-5.3-Flash": self.snapshot})
        self.assertIn("batch4x: 80.0 ± 2.0 / 78.0–82.0", buffer.getvalue())


class RenderTests(unittest.TestCase):
    """Tests for the SVG renderer's structure and self-containment."""

    def setUp(self) -> None:
        """Build one snapshot from the fixture for rendering."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "fixture.md"
        path.write_text(FIXTURE_MD, encoding="utf-8")
        self.snapshots = {
            prefix: gc.ModelReport(
                prefix=prefix,
                label=f"{name} oQ6 (oMLX v0.7.3, 2026-11-15)",
                path=path,
                data=gc.parse_report(path),
            )
            for name, prefix in gc.MODELS
        }

    def test_output_starts_with_svg(self) -> None:
        """The document starts with an <svg element."""
        self.assertTrue(gc.render_svg(self.snapshots).startswith("<svg"))

    def test_no_external_references(self) -> None:
        """No http/https references appear in the SVG."""
        svg = gc.render_svg(self.snapshots)
        self.assertNotIn("http", svg.replace('xmlns="http://www.w3.org/2000/svg"', ""))

    def test_panel_titles_present(self) -> None:
        """Both panel titles and the context legend appear in the output."""
        svg = gc.render_svg(self.snapshots)
        self.assertIn("Decode tok/s", svg)
        self.assertIn("Prefill tok/s", svg)
        self.assertIn("pp1024", svg)
        self.assertIn("pp131072", svg)

    def test_both_context_bars_drawn(self) -> None:
        """Each model gets one bar per context level per panel."""
        svg = gc.render_svg(self.snapshots)
        bars = [line for line in svg.splitlines() if "<rect" in line
                and 'width="880"' not in line and 'width="14"' not in line]
        # 6 models x 2 contexts x 2 panels
        self.assertEqual(len(bars), 24)
        colors = {'fill="#8a8f98"', 'fill="#2563eb"'}
        self.assertTrue(all(any(c in line for c in colors) for line in bars))

    def test_model_labels_present(self) -> None:
        """Every model's axis label appears in the output."""
        svg = gc.render_svg(self.snapshots)
        for name, _ in gc.MODELS:
            self.assertIn(name, svg)

    def test_footer_clears_bars_and_canvas(self) -> None:
        """The footer sits below every bar and inside the canvas height."""
        svg = gc.render_svg(self.snapshots)
        height = int(svg.split('height="')[1].split('"')[0])
        footer_y = max(
            float(line.split('y="')[1].split('"')[0])
            for line in svg.splitlines()
            if "Generated by" in line
        )
        bar_bottoms = [
            float(line.split('y="')[1].split('"')[0]) + 18
            for line in svg.splitlines()
            if "<rect" in line and 'width="880"' not in line
            and 'width="14"' not in line
        ]
        self.assertLess(max(bar_bottoms), footer_y - 4)
        self.assertLess(footer_y + 10, height)

    def test_height_grows_with_model_count(self) -> None:
        """Adding a model extends the canvas instead of clipping the footer."""
        svg = gc.render_svg(self.snapshots)
        height = int(svg.split('height="')[1].split('"')[0])
        extra_model = ("Extra-Model", "Extra-Model")
        extra_snapshot = gc.ModelReport(
            prefix="Extra-Model",
            label="Extra-Model oQ6 (oMLX v0.8.4, 2026-11-30)",
            path=Path("extra.md"),
            data=dict(self.snapshots["GLM-5.3-Flash"].data),
        )
        with unittest.mock.patch.object(gc, "MODELS",
                                      [*gc.MODELS, extra_model]):
            taller = int(gc.render_svg(
                {**self.snapshots, "Extra-Model": extra_snapshot}
            ).split('height="')[1].split('"')[0])
        # One model adds one 44 px row to each of the two panels.
        self.assertEqual(taller - height, 88)

    def test_bar_widths_scale_with_value(self) -> None:
        """A larger value produces a wider bar."""
        self.snapshots["GLM-5.3-Flash"].data["1024:decode"] = 200.0
        self.snapshots["GLM-5.3-Flash"].data["131072:decode"] = 200.0
        svg = gc.render_svg(self.snapshots)
        widths = [
            float(line.split('width="')[1].split('"')[0])
            for line in svg.splitlines()
            if "<rect" in line and 'width="880"' not in line
        ]
        self.assertGreater(max(widths), min(widths))


if __name__ == "__main__":
    unittest.main()