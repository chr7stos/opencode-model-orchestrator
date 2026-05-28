#!/usr/bin/env python3
"""Multi-model orchestrator: ChatGPT + Gemini review, Claude synthesizes."""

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
    user_input: str, chatgpt_review: str, gemini_review: str
) -> str:
    return (
        "You are the lead orchestrator of an expert review committee. Two "
        "independent reviewers have analyzed the same user input. Your job is to:\n\n"
        "1. Consider the original input carefully\n"
        "2. Evaluate both reviews for accuracy, depth, and insight\n"
        "3. Resolve any disagreements between the reviewers\n"
        "4. Synthesize everything into a single, definitive, authoritative response\n\n"
        f"## Original User Input\n{user_input}\n\n"
        f"## Reviewer 1 (ChatGPT) Analysis\n{chatgpt_review}\n\n"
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


async def call_chatgpt(prompt: str, timeout: float = 60.0) -> str:
    try:
        client = openai.AsyncOpenAI()
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=timeout,
        )
        return response.choices[0].message.content
    except Exception as e:
        raise ModelError("ChatGPT", e) from e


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
        call_chatgpt(prompt, timeout),
        call_gemini(prompt, timeout),
        return_exceptions=True,
    )

    chatgpt_result, gemini_result = results
    chatgpt_ok = not isinstance(chatgpt_result, BaseException)
    gemini_ok = not isinstance(gemini_result, BaseException)

    if not chatgpt_ok and not gemini_ok:
        raise OrchestratorError(
            f"Both reviewers failed.\n"
            f"  ChatGPT: {chatgpt_result}\n"
            f"  Gemini:  {gemini_result}"
        )

    if not chatgpt_ok:
        print(f"⚠ ChatGPT failed: {chatgpt_result}", file=sys.stderr)
    if not gemini_ok:
        print(f"⚠ Gemini failed: {gemini_result}", file=sys.stderr)

    if verbose:
        if chatgpt_ok:
            print("\n── ChatGPT Review ──", file=sys.stderr)
            print(chatgpt_result, file=sys.stderr)
        if gemini_ok:
            print("\n── Gemini Review ──", file=sys.stderr)
            print(gemini_result, file=sys.stderr)
        print("\n── Claude Synthesis ──\n", file=sys.stderr)

    # Phase 2: build orchestrator prompt
    if chatgpt_ok and gemini_ok:
        final_prompt = orchestrator_prompt(
            user_input, chatgpt_result, gemini_result
        )
    elif chatgpt_ok:
        final_prompt = fallback_orchestrator_prompt(
            user_input, chatgpt_result, "ChatGPT"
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
        if chatgpt_ok:
            parts.append("\n── ChatGPT Review (raw) ──\n" + chatgpt_result)
        if gemini_ok:
            parts.append("\n── Gemini Review (raw) ──\n" + gemini_result)
        raise OrchestratorError("\n".join(parts)) from e


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

REQUIRED_KEYS = ["OPENAI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"]


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="orchestrate",
        description="Multi-model orchestrator: ChatGPT + Gemini review, Claude synthesizes.",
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
