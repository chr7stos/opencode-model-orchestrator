---
name: model-orchestrator
description: >
  Multi-model orchestrator that sends a prompt to Qwen3-Coder (via Ollama) and Gemini as
  independent reviewers in parallel, then has Claude synthesize both reviews into a definitive answer.
license: MIT
allowed-tools:
  - bash
  - read
  - write
metadata:
  version: "0.1.0"
  author: christos
---

# Model Orchestrator Skill

This skill orchestrates multi-model review and synthesis. It sends a user's question
to Qwen3-Coder (via Ollama, running locally) and Gemini (2.5 Flash) as independent
reviewers, then Claude synthesizes both reviews into a single authoritative response.

## Prerequisites

- Python 3.10+ available on PATH
- [Ollama](https://ollama.com) running locally with `qwen3-coder` model pulled
- Environment variables set (in shell or `.env` file in project root):
  - `GEMINI_API_KEY` (or `GOOGLE_API_KEY`)
  - `ANTHROPIC_API_KEY`
- Optional environment variables:
  - `OLLAMA_HOST` (default: `http://localhost:11434`)
  - `OLLAMA_MODEL` (default: `qwen3-coder`)
- Python packages: `openai`, `google-genai`, `anthropic`, `python-dotenv`
  (install via `pip install openai google-genai anthropic python-dotenv`)

## How to Use

Run the orchestration script located at `.opencode/skills/model-orchestrator/scripts/orchestrate.py`.

### Basic usage

```bash
python .opencode/skills/model-orchestrator/scripts/orchestrate.py "Your question here"
```

### With verbose output (shows individual reviewer responses)

```bash
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -v "Your question here"
```

### Read input from a file

```bash
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -f input.txt
```

### Custom timeout (default 60s)

```bash
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -t 90 "Your question here"
```

## Architecture

```
User Input
    │
    ├──► Qwen3-Coder (Ollama) ──► Review 1 ─┐
    │                                        ├──► Claude (Sonnet) ──► Final Synthesis
    └──► Gemini (2.5 Flash) ───► Review 2 ───┘
```

- **Phase 1**: Qwen3-Coder (local, via Ollama) and Gemini receive the same prompt and produce independent reviews concurrently.
- **Phase 2**: Claude receives both reviews plus the original input and synthesizes a definitive response.
- **Fallback**: If one reviewer fails, Claude synthesizes from the single available review. If both fail, the script exits with an error.

## When to Invoke

- When the user wants a multi-perspective analysis of a question or text
- When the user explicitly asks to "orchestrate" or get "multi-model" feedback
- When the user runs the `/orchestrate` command
