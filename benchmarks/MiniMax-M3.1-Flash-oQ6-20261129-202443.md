# MiniMax-M3.1-Flash-oQ6 — oMLX throughput benchmark

3 recorded run(s) aggregated. oMLX v0.8.4. Profile: `code_python`, gen: 256.

Raw results:
- `MiniMax-M3.1-Flash-oQ6-20261129-202443-run1.json` (bench `bench-0644a5574582`)
- `MiniMax-M3.1-Flash-oQ6-20261129-202443-run2.json` (bench `bench-ce1b13f69fe5`)
- `MiniMax-M3.1-Flash-oQ6-20261129-202443-run3.json` (bench `bench-bfc941f74531`)

## Single request — mean ± stddev (CV%) [min–max], n=3

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 372.3 ± 0.7 (CV 0.2%) [371.5–372.7] | 26.9 ± 0.2 (CV 0.8%) [26.7–27.1] | 2750.4 ± 5.1 (CV 0.2%) [2747.3–2756.3] |
| 4096 | 256 | 366.8 ± 14.3 (CV 3.9%) [350.3–375.1] | 25.6 ± 0.2 (CV 0.6%) [25.5–25.8] | 11179.0 ± 445.3 (CV 4.0%) [10921.0–11693.1] |
| 32768 | 256 | 317.5 ± 9.0 (CV 2.8%) [307.1–323.0] | 24.4 ± 0.1 (CV 0.2%) [24.3–24.4] | 103257.0 ± 2991.7 (CV 2.9%) [101458.2–106710.6] |
| 131072 | 256 | 290.2 ± 7.2 (CV 2.5%) [281.9–294.8] | 22.3 ± 0.3 (CV 1.4%) [21.9–22.5] | 451869.6 ± 11394.8 (CV 2.5%) [444586.9–465001.1] |

## Batching (pp1024) — mean ± stddev, n=3

| Batch | pp | Aggregate decode tok/s | vs 1x |
|---|---|---|---|
| 1x (single) | 1024 | 26.9 ± 0.0 (CV 0.0%) | 1.00 |
| 2x | 1024 | 37.7 ± 0.4 (CV 1.0%) [37.3–38.0] | 1.40 |
| 4x | 1024 | 52.9 ± 0.2 (CV 0.3%) [52.7–53.0] | 1.97 |

## Per-run tables (n=3)

### MiniMax-M3.1-Flash-oQ6-20261129-202443-run1.json (`bench-0644a5574582`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 372.7 | 27.1 | 2747.3 |
| 4096 | 256 | 350.3 | 25.8 | 11693.1 |
| 32768 | 256 | 307.1 | 24.4 | 106710.6 |
| 131072 | 256 | 281.9 | 22.4 | 465001.1 |

### MiniMax-M3.1-Flash-oQ6-20261129-202443-run2.json (`bench-ce1b13f69fe5`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 372.7 | 26.8 | 2747.7 |
| 4096 | 256 | 375.1 | 25.6 | 10921.0 |
| 32768 | 256 | 322.5 | 24.4 | 101602.3 |
| 131072 | 256 | 293.9 | 22.5 | 446020.8 |

### MiniMax-M3.1-Flash-oQ6-20261129-202443-run3.json (`bench-bfc941f74531`)

| pp | tg | Prefill tok/s | Decode tok/s | TTFT ms |
|---|---|---|---|---|
| 1024 | 256 | 371.5 | 26.7 | 2756.3 |
| 4096 | 256 | 375.0 | 25.5 | 10922.8 |
| 32768 | 256 | 323.0 | 24.3 | 101458.2 |
| 131072 | 256 | 294.8 | 21.9 | 444586.9 |

> oMLX throughput benchmark via the admin API, oMLX v0.8.4, MTP enabled, server defaults, code_python prompts, 256 generated tokens, decode = single-request gen_tps, batch = aggregate tg_tps at pp1024. n=3 run(s), reported as mean ± stddev (CV%) [min–max].
