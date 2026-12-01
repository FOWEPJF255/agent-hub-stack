# Benchmark report (auto-generated)

Run: see `results/latest.json` for raw JSON.

## Method

- **API**: OpenAI-compatible chat completions (`AES/.env` `AGENT_API_*`)
- **Modes**:
  - `baseline` — full fixture embedded in user prompt
  - `stack` — pre-compute summary (simulates context-mode "think in code")
- **Scenarios**: git log stats, JSON error count, py file count
- **Quality**: JSON field match vs ground truth

## Offline checks vs. remote A/B benchmark

- **Offline preprocessing checks** (`python -B -m unittest discover -s benchmark -p test_preprocess.py -v`): Python standard library only, no API keys or network calls; checks deterministic `stack_preprocess` summaries and UTF-8 payload byte counts against the checked-in fixtures.
- **Remote A/B benchmark** (`.\stack.ps1 benchmark`): calls a live chat-completions endpoint (`deepseek-flash` in `results/latest.json` below) and measures actual API tokens, wall latency, and end-to-end model JSON accuracy.

## How to re-run

```powershell
cd agent-hub-stack
.\stack.ps1 benchmark
```

## Latest run (2026-10-07 UTC)

| Metric | Baseline | Stack | Delta |
|--------|----------|-------|-------|
| Total tokens | 38,081 | 627 | **-98.35%** |
| Wall latency (API) | 18,450 ms | 3,079 ms | **-83.3%** |
| Quality pass | 3/3 | 3/3 | Same |

Model: `deepseek-flash` via `api.deepseek.com`

Raw: `results/latest.json`
