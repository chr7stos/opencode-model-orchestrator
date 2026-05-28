#!/usr/bin/env python3
"""Multi-model orchestrator: Qwen3-Coder (Ollama) + Gemini review, Claude synthesizes."""

import argparse
import asyncio
import os
import sys

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

import anthropic
import openai
from google import genai

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

def reviewer_prompt(user_input: str) -> str:
    return (
        "You are a member of an expert review committee. A user has submitted "
        "the following input for analysis. Provide a thorough, independent "
        "critique and analysis. Be specific, identify strengths and weaknesses, "
        "and suggest improvements where applicable.\n\n"
        f"## User Input\n{user_input}\n\n"
        "## Your Review\nProvide your detailed analysis below:"
    )


def orchestrator_prompt(
    user_input: str, qwen_review: str, gemini_review: str
) -> str:
    return (
        "You are the lead orchestrator of an expert review committee. Two "
        "independent reviewers have analyzed the same user input. Your job is to:\n\n"
        "1. Consider the original input carefully\n"
        "2. Evaluate both reviews for accuracy, depth, and insight\n"
        "3. Resolve any disagreements between the reviewers\n"
        "4. Synthesize everything into a single, definitive, authoritative response\n\n"
        f"## Original User Input\n{user_input}\n\n"
        f"## Reviewer 1 (Qwen) Analysis\n{qwen_review}\n\n"
        f"## Reviewer 2 (Gemini) Analysis\n{gemini_review}\n\n"
        "## Your Definitive Response\n"
        "Synthesize the above into a comprehensive, well-structured final answer:"
    )


def fallback_orchestrator_prompt(
    user_input: str, available_review: str, source: str
) -> str:
    return (
        "You are the lead orchestrator of an expert review committee. One of "
        "two reviewers failed to respond, so you only have a single review "
        "available. Your job is to:\n\n"
        "1. Consider the original input carefully\n"
        "2. Evaluate the available review for accuracy, depth, and insight\n"
        "3. Fill in any gaps the single reviewer may have missed\n"
        "4. Produce a definitive, authoritative response\n\n"
        f"## Original User Input\n{user_input}\n\n"
        f"## Available Review (from {source})\n{available_review}\n\n"
        "## Your Definitive Response\n"
        "Synthesize the above into a comprehensive, well-structured final answer:"
    )


# ---------------------------------------------------------------------------
# Model clients
# ---------------------------------------------------------------------------

class ModelError(Exception):
    def __init__(self, model_name: str, cause: Exception):
        self.model_name = model_name
        self.cause = cause
        super().__init__(f"{model_name} failed: {cause}")


OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3-coder")


async def call_ollama(prompt: str, timeout: float = 120.0) -> str:
    try:
        client = openai.AsyncOpenAI(base_url=f"{OLLAMA_URL}/v1", api_key="ollama")
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=OLLAMA_MODEL,
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=timeout,
        )
        return response.choices[0].message.content
    except Exception as e:
        raise ModelError(f"Ollama ({OLLAMA_MODEL})", e) from e


async def call_gemini(prompt: str, timeout: float = 60.0) -> str:
    def _sync_call() -> str:
        api_key = os.environ.get("GOOGLE_API_KEY") or os.environ["GEMINI_API_KEY"]
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text

    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_sync_call),
            timeout=timeout,
        )
    except Exception as e:
        raise ModelError("Gemini", e) from e


async def call_claude(prompt: str, timeout: float = 60.0) -> str:
    try:
        client = anthropic.AsyncAnthropic()
        response = await asyncio.wait_for(
            client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=timeout,
        )
        return response.content[0].text
    except Exception as e:
        raise ModelError("Claude", e) from e


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class OrchestratorError(Exception):
    pass


async def run(
    user_input: str, timeout: float = 60.0, verbose: bool = False
) -> str:
    prompt = reviewer_prompt(user_input)

    # Phase 1: parallel reviewer calls
    results = await asyncio.gather(
        call_ollama(prompt, timeout),
        call_gemini(prompt, timeout),
        return_exceptions=True,
    )

    qwen_result, gemini_result = results
    qwen_ok = not isinstance(qwen_result, BaseException)
    gemini_ok = not isinstance(gemini_result, BaseException)

    if not qwen_ok and not gemini_ok:
        raise OrchestratorError(
            f"Both reviewers failed.\n"
            f"  Qwen:   {qwen_result}\n"
            f"  Gemini: {gemini_result}"
        )

    if not qwen_ok:
        print(f"⚠ Qwen failed: {qwen_result}", file=sys.stderr)
    if not gemini_ok:
        print(f"⚠ Gemini failed: {gemini_result}", file=sys.stderr)

    if verbose:
        if qwen_ok:
            print("\n── Qwen Review ──", file=sys.stderr)
            print(qwen_result, file=sys.stderr)
        if gemini_ok:
            print("\n── Gemini Review ──", file=sys.stderr)
            print(gemini_result, file=sys.stderr)
        print("\n── Claude Synthesis ──\n", file=sys.stderr)

    # Phase 2: build orchestrator prompt
    if qwen_ok and gemini_ok:
        final_prompt = orchestrator_prompt(
            user_input, qwen_result, gemini_result
        )
    elif qwen_ok:
        final_prompt = fallback_orchestrator_prompt(
            user_input, qwen_result, "Qwen"
        )
    else:
        final_prompt = fallback_orchestrator_prompt(
            user_input, gemini_result, "Gemini"
        )

    # Phase 3: Claude synthesizes
    try:
        return await call_claude(final_prompt, timeout)
    except Exception as e:
        parts = ["Claude (orchestrator) failed: " + str(e)]
        if qwen_ok:
            parts.append("\n── Qwen Review (raw) ──\n" + qwen_result)
        if gemini_ok:
            parts.append("\n── Gemini Review (raw) ──\n" + gemini_result)
        raise OrchestratorError("\n".join(parts)) from e


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

REQUIRED_KEYS = ["GOOGLE_API_KEY", "ANTHROPIC_API_KEY"]


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="orchestrate",
        description="Multi-model orchestrator: Qwen3-Coder (Ollama) + Gemini review, Claude synthesizes.",
    )
    parser.add_argument("input", nargs="?", help="The question or text to analyze")
    parser.add_argument("-f", "--file", help="Read input from a file")
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Show individual reviewer outputs"
    )
    parser.add_argument(
        "-t", "--timeout", type=float, default=60.0,
        help="Per-model timeout in seconds (default: 60)",
    )
    args = parser.parse_args()

    # Resolve input
    if args.input:
        user_input = args.input
    elif args.file:
        with open(args.file) as f:
            user_input = f.read()
    elif not sys.stdin.isatty():
        user_input = sys.stdin.read()
    else:
        parser.print_help()
        sys.exit(1)

    user_input = user_input.strip()
    if not user_input:
        print("Error: empty input.", file=sys.stderr)
        sys.exit(1)

    # Load .env if python-dotenv is available
    if load_dotenv is not None:
        load_dotenv()

    # Validate keys
    missing = [
        k for k in REQUIRED_KEYS
        if not os.environ.get(k)
        and not (k == "GOOGLE_API_KEY" and os.environ.get("GEMINI_API_KEY"))
    ]
    if missing:
        print(f"Error: missing environment variables: {', '.join(missing)}", file=sys.stderr)
        print("Set them in a .env file or export them in your shell.", file=sys.stderr)
        sys.exit(1)

    # Run
    try:
        result = asyncio.run(run(user_input, timeout=args.timeout, verbose=args.verbose))
        print(result)
    except OrchestratorError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
