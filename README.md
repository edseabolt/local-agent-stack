# local-agent-stack

My local agentic coding setup: open-weight LLMs served by oMLX on a Mac Studio, driven by [OpenCode](https://opencode.ai) with a multi-agent pipeline where each role gets the model that suits it. Nothing leaves the machine.

The pipeline gates themselves (plan approval, test evidence before review, reviewer round caps) are enforced by [turnstile](https://github.com/edseabolt/turnstile). This repo is the model and server side. The [`omlx-benchmark` skill](opencode/skills/omlx-benchmark/SKILL.md) runs oMLX's admin-API throughput benchmark (single-request prefill/decode at chosen context lengths, plus 2x/4x concurrent batches) and prints README-ready tables; the [`omlx-install` skill](opencode/skills/omlx-install/SKILL.md) applies any template change to the live config.

My models can be found on [huggingface](https://huggingface.co/rwtd5150)

## Contents

- [Hardware](#hardware)
- [Models](#models)
- [Agent roles](#agent-roles)
- [oMLX tuning](#omlx-tuning)
- [Setup](#setup)
- [Notes](#notes)
- [Benchmarks](#benchmarks)
- [License](#license)

## Hardware

- Mac Studio, M3 Ultra, 512 GB unified memory
- One oMLX server on port 8000, reachable on the LAN, API-key protected

## Models

All are quantized with oMLX's oQ format, and all run with MTP (multi-token
prediction) speculative decoding (MiniMax-M3.1-Flash is the exception: its
model type has no native MTP path in oMLX). See [Benchmarks](#benchmarks) for
the full measured data.

| Model | Quant | Context | Input | Prefill tok/s | Decode tok/s | Notes |
|---|---|---|---|---|---|---|
| GLM-5.3-Flash | oQ6 | 1M | text, image | ~486–560 | ~41–71 | All agent roles run on it. Decode rises with context (41.4 at pp1024 → 70.6 at pp131072). |
| Qwen3.8-Flash-Next | oQ4 | 256K | text, image | ~1126–1358 | ~58–104 | Fastest flat prefill; defined but no agent role uses it today. |
| Ornith-1.5-35B-A3B | oQ8 | 256K | text, image, video | ~2331–3086, ~1108 at pp131072 | ~131–158, ~102 at pp131072 | MoE, ~3B active parameters. Fastest short-context model. Pinned in memory. Runs title and summary. |
| Qwen3.8-27B | oQ8 | 128K | text, image, video | ~410–435, ~271 at pp131072 | ~43–71, non-monotonic with context | Dense. Defined but no agent role uses it today. |
| MiniMax-M3.1-Flash | oQ6 | 1M | text, image | ~290–372 | ~22–27 | MoE, 128 experts / 4 active, sparse attention. Slow single-stream decode; batch scaling reaches ~2.0x at 4x. Not wired to an agent role. |
| Inkling-2-Small | oQ6 | 1M | text, image | ~376–501 | ~29–44 | MoE, 384 experts / 8 active, 17B active of 594B. `mtp_adaptive_max_depth` 8. Decode degrades ~15 tok/s from pp4096 to pp131072. Not wired to an agent role. |

One more server-side entry exists without an OpenCode definition:
`GLM-5.3-Flash-oQ8-mtp` — a higher-fidelity quant kept for comparison.

Full per-context tables, median and min–max, and methodology:
[docs/benchmarks-v0.7.3.md](docs/benchmarks-v0.7.3.md) (latest full sweep)
and [docs/benchmarks-v0.8.4.md](docs/benchmarks-v0.8.4.md) (MiniMax and
Inkling on v0.8.4). Qwen3.8-Flash-Next and Qwen3.8-27B stay loaded and benchmarked,
but no agent role points at them right now.

Server-side per-model sampling: temperature 0.7 for GLM, 1.0 for everything else, with top-p 0.95 and top-k 20 (not set for GLM), thinking enabled with `reasoning_effort: low`. `force_sampling` is off, so the temperature OpenCode sends with each request wins. (oMLX also has a global fallback sampling profile for models without a per-model entry; the per-model values above are what matter here.)

## Agent roles

Defined in [`opencode/opencode.jsonc`](opencode/opencode.jsonc).

| Role | Model | Why |
|---|---|---|
| default, planner, plan-reviewer, executor, test-runner, reviewer, debugger | GLM-5.3-Flash (oQ6) | One model for every reasoning role keeps the prefix cache hot across turns. The 256K context holds a plan, diff, and test log at once. |
| title, summary | Ornith-1.5-35B-A3B | Cheap housekeeping calls. |

Each model also has three OpenCode variants: `precise` (0.1), `balanced` (0.5), and `creative` (0.9). turnstile further clamps executor, test-runner, and debugger to ≤ 0.2 and both reviewers to 0.

## oMLX tuning

From [`omlx/settings.json`](omlx/settings.json) and [`omlx/model_settings.json`](omlx/model_settings.json):

- **Memory:** balanced memory guard. (A 384 GB `memory_guard_custom_ceiling_gb` is set but only applies with tier `custom`, so it's inert here.)
- **Cache:** 35 GB hot (in-memory) prefix cache plus a 111 GB SSD cache directory (hot-cache-only mode is off). `preserve_mid_system_cache` keeps the shared system prompt cached across agent turns.
- **Scheduler:** 4 concurrent requests with chunked prefill, context-priority prefill, and decode fairness, so several agents (or several Orca worktrees) can share one server without one starving the others.
- **Decode:** aggressive burst decode, with the GPU kept warm every 0.5 s.
- **Context:** the server and OpenCode agree per model: 1M for GLM, MiniMax-M3.1-Flash, and Inkling-2-Small; 256K for Qwen3.8-Flash-Next and Ornith; 128K for Qwen3.8-27B. OpenCode compacts at those limits.

## Setup

1. Install oMLX and download the models into your oMLX models directory.
2. Run the install skill (or `python3 opencode/skills/omlx-install/scripts/install.py`): it creates `.env` (harvesting keys/hostname from an existing install, or generating them), substitutes the sentinels, backs up and installs `~/.omlx/settings.json`, `~/.omlx/model_settings.json`, `~/.config/opencode/opencode.jsonc`, and `~/.config/opencode/skills/`. The installed client config gets a literal `baseURL`/`apiKey`, so no `.env` sourcing is needed at launch.

3. Export `.env` if other tools need the values (`set -a; source .env; set +a`), then run `opencode`.

## Notes

- The server binds `0.0.0.0` so other machines on the LAN can use it. If you only use it locally, set `host` to `127.0.0.1`.
- The permission list auto-allows read-only shell commands (`git log`, `rg`, `jq`, and similar) plus `npm run *`, `gh *`, and a few low-risk utilities (`find *`, `sleep *`, `git branch *`, `git stash *`); destructive git operations (`git push * --force*`, `git worktree remove/prune`, `gh pr merge`) ask first, and everything else (edits, any other shell command) asks.
- The unsuffixed base checkpoint entries are gone from `model_settings.json` — only the quantized `-oQ*` entries are used. The one exception is `Inkling-2-Small`: the base entry is kept deliberately as a source for cutting another quant to test.

## Benchmarks

Throughput is measured with the `/omlx-benchmark` skill
(`opencode/skills/omlx-benchmark/`): 3 runs per model, single request at
four prompt lengths plus a 1x–4x batching sweep (capped at the scheduler's
4 concurrent requests).

![Benchmark snapshot: decode and prefill per model at pp1024 and pp131072, latest run per model](benchmarks/benchmarks.svg)

**oMLX v0.8.4 (2026-11-29/30):** two runs on this server version —
MiniMax-M3.1-Flash-oQ6 and Inkling-2-Small-oQ6. Full tables in
[docs/benchmarks-v0.8.4.md](docs/benchmarks-v0.8.4.md) (per-run detail in
[benchmarks/MiniMax-M3.1-Flash-oQ6-20261129-202443.md](benchmarks/MiniMax-M3.1-Flash-oQ6-20261129-202443.md)
and
[benchmarks/Inkling-2-Small-oQ6-20261130-081616.md](benchmarks/Inkling-2-Small-oQ6-20261130-081616.md)).
The other models' most recent full sweep is still the v0.7.3 run below.

**oMLX v0.7.3 (2026-11-15):** full tables — single-request cells
with mean ± stddev, median, and min–max (batching cells: mean ± stddev and
min–max) — plus methodology and per-model observations, in
[docs/benchmarks-v0.7.3.md](docs/benchmarks-v0.7.3.md).

**oMLX v0.7.2 (2026-10-21/22):** the previous run's tables
and observations, clearly labeled, in
[docs/benchmarks-v0.7.2.md](docs/benchmarks-v0.7.2.md).

Headline (single request, pp1024, decode tok/s, mean of 3):
GLM-5.3-Flash oQ6 41.4 · Qwen3.8-Flash-Next oQ4 103.6 ·
Ornith-1.5-35B-A3B oQ8 131.5 · Qwen3.8-27B oQ8 59.6 ·
MiniMax-M3.1-Flash oQ6 26.9 · Inkling-2-Small oQ6 37.6 (both v0.8.4).

## License

MIT
