# OpenCode Model Orchestrator

An [OpenCode](https://opencode.ai) skill that orchestrates multi-model review and synthesis. It sends your prompt to **Qwen3-Coder** (locally via Ollama) and **Gemini (2.5 Flash)** as independent reviewers in parallel, then has **Claude (Sonnet 4)** synthesize both reviews into a single authoritative response.

```
User Input
    |
    |---> Qwen3-Coder (Ollama) --> Review 1 --+
    |                                          +--> Claude (Sonnet 4) --> Final Synthesis
    +---> Gemini (2.5 Flash) ----> Review 2 --+
```

## Install

### 1. Install and set up Ollama

```bash
# macOS
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh

# Pull the Qwen3-Coder model
ollama pull qwen3-coder

# Start the server (if not already running)
ollama serve
```

### 2. Clone into your project

```bash
# From inside any project directory where you use OpenCode:
git clone https://github.com/YOUR_USERNAME/opencode-model-orchestrator.git .opencode-orchestrator-tmp
cp -r .opencode-orchestrator-tmp/.opencode/skills/model-orchestrator .opencode/skills/
cp -r .opencode-orchestrator-tmp/.opencode/commands/orchestrate.md .opencode/commands/
rm -rf .opencode-orchestrator-tmp
```

Or simply copy the `.opencode/` directory into your project root.

### 3. Install Python dependencies

```bash
pip install openai google-genai anthropic python-dotenv
```

Requires **Python 3.10+**.

### 4. Set API keys

Create a `.env` file in your project root (or export in your shell):

```bash
GOOGLE_API_KEY=AI...        # or GEMINI_API_KEY=AI...
ANTHROPIC_API_KEY=sk-ant-...

# Optional Ollama settings (defaults shown)
# OLLAMA_HOST=http://localhost:11434
# OLLAMA_MODEL=qwen3-coder
```

No API key needed for Ollama -- it runs locally.

## Usage

### Via OpenCode command

```
/orchestrate "What are the trade-offs between microservices and monoliths?"
```

### Via command line

```bash
# Direct question
python .opencode/skills/model-orchestrator/scripts/orchestrate.py "Your question"

# Verbose mode (shows individual reviews before synthesis)
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -v "Your question"

# From file
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -f input.txt

# Custom timeout (default: 60s per model, Ollama defaults to 120s)
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -t 90 "Your question"
```

### Via stdin

```bash
echo "Your question" | python .opencode/skills/model-orchestrator/scripts/orchestrate.py
```

## How it works

1. **Phase 1** - Your input is sent to Qwen3-Coder (local) and Gemini concurrently as independent reviewers
2. **Phase 2** - Claude receives the original input + both reviews and synthesizes a definitive response
3. **Fallback** - If one reviewer fails, Claude works from the single available review. If both fail, the script exits with an error. If Claude fails, raw reviewer outputs are returned.

## Customizing the Ollama model

You can swap `qwen3-coder` for any Ollama model by setting the `OLLAMA_MODEL` environment variable:

```bash
export OLLAMA_MODEL=qwen3-coder:30b    # specific size
export OLLAMA_MODEL=codellama           # different model entirely
export OLLAMA_MODEL=deepseek-coder-v2   # another option
```

To point at a remote Ollama instance:

```bash
export OLLAMA_HOST=http://192.168.1.100:11434
```

## Setting up OpenCode with Ollama

[OpenCode](https://opencode.ai) itself can also use Ollama as its AI provider (separate from this orchestrator skill).

### Configure OpenCode

Create or edit `.opencode/config.json` in your project root:

```json
{
  "provider": "ollama",
  "model": "qwen3-coder",
  "ollama": {
    "url": "http://localhost:11434"
  }
}
```

Or configure via environment variable:

```bash
export OLLAMA_HOST=http://localhost:11434
```

### OpenCode provider options

| Provider    | Config key    | Notes                                |
|-------------|---------------|--------------------------------------|
| `anthropic` | `anthropic`   | Default. Requires `ANTHROPIC_API_KEY`|
| `openai`    | `openai`      | Requires `OPENAI_API_KEY`            |
| `ollama`    | `ollama`      | Local models, no API key needed      |
| `openrouter`| `openrouter`  | Requires `OPENROUTER_API_KEY`        |

> **Note**: The orchestrator skill uses Ollama for the Qwen reviewer and cloud APIs for Gemini + Claude, regardless of your OpenCode provider setting.

## Project structure

```
.opencode/
  commands/
    orchestrate.md          # OpenCode /orchestrate command
  skills/
    model-orchestrator/
      SKILL.md              # Skill metadata and documentation
      scripts/
        orchestrate.py      # Self-contained orchestration script
.env.example                # API key template
README.md
```

## License

MIT
