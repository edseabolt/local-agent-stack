# Benchmarks — oMLX v0.8.4 (2026-11-29/30)

Benchmark runs on the M3 Ultra server, oMLX v0.8.4, on 2026-11-29. Each
number is the aggregate of 3 runs per model. Earlier runs:
[benchmarks-v0.7.3.md](benchmarks-v0.7.3.md) (oMLX v0.7.3, 2026-11-15)
and [benchmarks-v0.7.2.md](benchmarks-v0.7.2.md) (oMLX v0.7.2,
2026-10-21/22). The chart at
[../benchmarks/benchmarks.svg](../benchmarks/benchmarks.svg) shows each
model's latest run at pp1024 and pp131072 — for MiniMax and Inkling
that is these runs.

Methodology line, verbatim from the reports:

> oMLX throughput benchmark via the admin API, oMLX v0.8.4, MTP enabled, server defaults, code_python prompts, 256 generated tokens, decode = single-request gen_tps, batch = aggregate tg_tps at pp1024. n=3 run(s), reported as mean ± stddev (CV%) [min–max].

In the tables below, each cell reads `mean ± sd / median / min–max`. The
median is the middle of the 3 per-run values. Two models have run on
v0.8.4 so far: MiniMax-M3.1-Flash on 2026-11-29 and Inkling-2-Small on
2026-11-30. The other models' latest full sweep is the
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

## Inkling-2-Small (oQ6)

Single request:

| pp | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|
| 1024 | 443.7 ± 5.6 / 446.5 / 437.3–447.4 | 37.6 ± 3.8 / 39.4 / 33.2–40.1 | 2307.8 ± 29.2 / 2293.4 / 2288.7–2341.4 |
| 4096 | 501.4 ± 1.9 / 500.4 / 500.2–503.5 | 44.1 ± 1.3 / 43.4 / 43.2–45.6 | 8169.8 ± 30.1 / 8185.6 / 8135.1–8188.6 |
| 32768 | 471.9 ± 2.6 / 471.0 / 469.9–474.9 | 35.6 ± 1.5 / 36.3 / 33.9–36.6 | 69435.1 ± 389.1 / 69569.3 / 68996.6–69739.3 |
| 131072 | 383.1 ± 6.3 / 385.2 / 376.0–388.1 | 29.3 ± 0.5 / 29.4 / 28.8–29.8 | 342173.2 ± 5706.5 / 340232.2 / 337690.4–348597.0 |

Batching at pp1024 (aggregate decode tok/s):

| 1x | 2x | 4x |
|---|---|---|
| 37.6 ± 0.0 / 37.6–37.6 | 54.0 ± 2.6 / 51.8–56.9 | 64.9 ± 3.1 / 62.8–68.5 |

The scheduler admits 4 concurrent requests, so 4× is the widest
true-parallel width.

- Inkling-2-Small (oQ6) is the fastest decoder of the two models run on
  v0.8.4 at short context: 37.6 tok/s single-stream at pp1024, and the
  best 4× batch throughput at 64.9 tok/s (1.73× scaling).
- Decode holds up well at long context: 44.1 tok/s at pp4096 falls
  ~15 tok/s to 29.3 at pp131072, and prefill stays at 383.1 — the
  strongest long-context prefill of the two models run on v0.8.4
  (MiniMax reaches 290.2).
- Decode at pp1024 has the widest spread of any cell in this doc
  (33.2–40.1): run 2 was a low outlier, which the source report calls
  out; prefill was unaffected.
- Full per-run tables: the source report at
  [../benchmarks/Inkling-2-Small-oQ6-20261130-081616.md](../benchmarks/Inkling-2-Small-oQ6-20261130-081616.md).