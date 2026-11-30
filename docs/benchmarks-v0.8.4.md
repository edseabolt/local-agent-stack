# Benchmarks — oMLX v0.8.4 (2026-11-29)

Benchmark runs on the M3 Ultra server, oMLX v0.8.4, on 2026-11-29. Each
number is the aggregate of 3 runs per model. Earlier runs:
[benchmarks-v0.7.3.md](benchmarks-v0.7.3.md) (oMLX v0.7.3, 2026-11-15)
and [benchmarks-v0.7.2.md](benchmarks-v0.7.2.md) (oMLX v0.7.2,
2026-10-21/22). The chart at
[../benchmarks/benchmarks.svg](../benchmarks/benchmarks.svg) shows each
model's latest run at pp1024 and pp131072 — for MiniMax that is this run.

Methodology line, verbatim from the reports:

> oMLX throughput benchmark via the admin API, oMLX v0.8.4, MTP enabled, server defaults, code_python prompts, 256 generated tokens, decode = single-request gen_tps, batch = aggregate tg_tps at pp1024. n=3 run(s), reported as mean ± stddev (CV%) [min–max].

In the tables below, each cell reads `mean ± sd / median / min–max`. The
median is the middle of the 3 per-run values. This is the first run on
v0.8.4 and covers one model; the other models' latest full sweep is the
v0.7.3 run.

## MiniMax-M3.1-Flash (oQ6)

Single request:

| pp | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|
| 1024 | 372.3 ± 0.7 / 372.7 / 371.5–372.7 | 26.9 ± 0.2 / 26.8 / 26.7–27.1 | 2750.4 ± 5.1 / 2747.7 / 2747.3–2756.3 |
| 4096 | 366.8 ± 14.3 / 375.0 / 350.3–375.1 | 25.6 ± 0.2 / 25.6 / 25.5–25.8 | 11179.0 ± 445.3 / 10922.8 / 10921.0–11693.1 |
| 32768 | 317.5 ± 9.0 / 322.5 / 307.1–323.0 | 24.4 ± 0.1 / 24.4 / 24.3–24.4 | 103257.0 ± 2991.7 / 103257.0 / 101458.2–106710.6 |
| 131072 | 290.2 ± 7.2 / 293.9 / 281.9–294.8 | 22.3 ± 0.3 / 22.4 / 21.9–22.5 | 451869.6 ± 11394.8 / 446020.8 / 444586.9–465001.1 |

Batching at pp1024 (aggregate decode tok/s):

| 1x | 2x | 4x |
|---|---|---|
| 26.9 ± 0.0 / 26.9–26.9 | 37.7 ± 0.4 / 37.3–38.0 | 52.9 ± 0.2 / 52.7–53.0 |

The scheduler admits 4 concurrent requests, so 4× is the widest
true-parallel width.

- MiniMax-M3.1-Flash (oQ6) is the slowest decoder measured on this
  server: 26.9 tok/s single-stream at pp1024, falling to 22.3 at
  pp131072. Its model type has no native MTP path in oMLX, unlike every
  other model in the fleet.
- Prefill is competitive with the dense models (372.3 at pp1024, still
  290.2 at pp131072) and the tightest of any run so far (CV ≤ 3.9%
  everywhere).
- Batch scaling is the best of any model at 4× (1.97×, aggregate 52.9
  tok/s) — the sparse-attention MoE parallelizes well even though
  single-stream decode is slow.
- Full per-run tables: the source report at
  [../benchmarks/MiniMax-M3.1-Flash-oQ6-20261129-202443.md](../benchmarks/MiniMax-M3.1-Flash-oQ6-20261129-202443.md).