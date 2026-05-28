# OpenCode Model Orchestrator

An [OpenCode](https://opencode.ai) skill that orchestrates multi-model review and synthesis. It sends your prompt to **ChatGPT (GPT-4o)** and **Gemini (2.5 Flash)** as independent reviewers in parallel, then has **Claude (Sonnet 4)** synthesize both reviews into a single authoritative response.

```
User Input
    |
    |---> ChatGPT (GPT-4o) ---> Review 1 --+
    |                                       +--> Claude (Sonnet 4) --> Final Synthesis
    +---> Gemini (2.5 Flash) --> Review 2 --+
```

## Install

### 1. Clone into your project

```bash
# From inside any project directory where you use OpenCode:
git clone https://github.com/YOUR_USERNAME/opencode-model-orchestrator.git .opencode-orchestrator-tmp
cp -r .opencode-orchestrator-tmp/.opencode/skills/model-orchestrator .opencode/skills/
cp -r .opencode-orchestrator-tmp/.opencode/commands/orchestrate.md .opencode/commands/
rm -rf .opencode-orchestrator-tmp
```

Or simply copy the `.opencode/` directory into your project root.

### 2. Install Python dependencies

```bash
pip install openai google-genai anthropic python-dotenv
```

Requires **Python 3.10+**.

### 3. Set API keys

Create a `.env` file in your project root (or export in your shell):

```bash
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=AI...        # or GEMINI_API_KEY=AI...
ANTHROPIC_API_KEY=sk-ant-...
```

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

# Custom timeout (default: 60s per model)
python .opencode/skills/model-orchestrator/scripts/orchestrate.py -t 90 "Your question"
```

### Via stdin

```bash
echo "Your question" | python .opencode/skills/model-orchestrator/scripts/orchestrate.py
```

## How it works

1. **Phase 1** - Your input is sent to ChatGPT and Gemini concurrently as independent reviewers
2. **Phase 2** - Claude receives the original input + both reviews and synthesizes a definitive response
3. **Fallback** - If one reviewer fails, Claude works from the single available review. If both fail, the script exits with an error. If Claude fails, raw reviewer outputs are returned.

## Setting up OpenCode with Ollama

[OpenCode](https://opencode.ai) supports local models via Ollama. Here's how to configure it:

### 1. Install Ollama

```bash
# macOS
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh
```

### 2. Pull a model

```bash
ollama pull llama3.1
# or any other model:
ollama pull codellama
ollama pull mistral
ollama pull deepseek-coder-v2
```

### 3. Configure OpenCode

Create or edit `.opencode/config.json` in your project root:

```json
{
  "provider": "ollama",
  "model": "llama3.1",
  "ollama": {
    "url": "http://localhost:11434"
  }
}
```

Or configure via environment variable:

```bash
export OLLAMA_HOST=http://localhost:11434
```

### 4. Run OpenCode with Ollama

```bash
# Start Ollama server (if not already running)
ollama serve

# In another terminal, start OpenCode
opencode
```

### OpenCode provider options

| Provider    | Config key    | Notes                                |
|-------------|---------------|--------------------------------------|
| `anthropic` | `anthropic`   | Default. Requires `ANTHROPIC_API_KEY`|
| `openai`    | `openai`      | Requires `OPENAI_API_KEY`            |
| `ollama`    | `ollama`      | Local models, no API key needed      |
| `openrouter`| `openrouter`  | Requires `OPENROUTER_API_KEY`        |

Example multi-provider config:

```json
{
  "provider": "ollama",
  "model": "llama3.1",
  "ollama": {
    "url": "http://localhost:11434"
  },
  "anthropic": {
    "model": "claude-sonnet-4-20250514"
  },
  "openai": {
    "model": "gpt-4o"
  }
}
```

> **Note**: The orchestrator skill itself always uses the cloud APIs (OpenAI, Google, Anthropic) regardless of your OpenCode provider setting. The Ollama configuration above is for OpenCode's own AI assistant, not for the orchestrator's reviewer models.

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
