#!/usr/bin/env python3
import argparse
import os
import sys

from runtime import __version__
from runtime.client import DEFAULT_HOST, DEFAULT_MODEL, OllamaClient
from runtime.engine import AgentEngine


def check_ollama_preflight(client: OllamaClient) -> None:
    """Verify the Ollama daemon is reachable and warn if the target model is missing.

    Args:
        client: Configured Ollama client instance.
    """
    try:
        models_resp = client.client.list()
        available_models = []
        models_list = getattr(models_resp, "models", [])
        if not models_list and isinstance(models_resp, dict):
            models_list = models_resp.get("models", [])

        for m in models_list:
            name = (
                getattr(m, "model", None)
                or (m.get("model") if isinstance(m, dict) else None)
                or (m.get("name") if isinstance(m, dict) else None)
            )
            if name:
                available_models.append(name)

        target = client.model
        matched = any(target in m or m in target for m in available_models)
        if not matched and available_models:
            print(
                f"[\033[93m!\033[0m] Notice: Model '{target}' not found in local Ollama library.\n"
                f"    To pull the recommended NanoHat {__version__} model:\n"
                f"    \033[1mollama pull {target}\033[0m\n",
                file=sys.stderr,
            )
    except Exception as e:
        err_msg = str(e).lower()
        if "connect" in err_msg or "refused" in err_msg or "failed to communicate" in err_msg:
            print(
                f"[\033[91m!\033[0m] Error: Cannot connect to Ollama daemon at {client.host}.\n"
                f"    NanoHat {__version__} requires an active Ollama instance for local, private Linux inference.\n\n"
                f"    To install Ollama:  curl -fsSL https://ollama.com/install.sh | sh\n"
                f"    To start daemon:    systemctl start ollama   (or run 'ollama serve')\n",
                file=sys.stderr,
            )
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        prog="nanohat",
        description=f"NanoHat {__version__} — Linux Fedora OS Agent",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("query", nargs="*", type=str, help="User instruction or natural query")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help=f"Ollama model tag (default: {DEFAULT_MODEL})")
    parser.add_argument("--host", type=str, default=DEFAULT_HOST, help=f"Ollama server URL (default: {DEFAULT_HOST})")
    parser.add_argument("--sandbox", action="store_true", help="Enable dry-run sandbox for mutating OS actions")
    parser.add_argument("-v", "--verbose", action="store_true", help="Log execution details")
    args = parser.parse_args()

    if args.sandbox:
        os.environ["NANOHAT_SANDBOX"] = "1"

    user_query = " ".join(args.query).strip()
    if not user_query:
        parser.print_help()
        sys.exit(0)

    client = OllamaClient(host=args.host, model=args.model)
    check_ollama_preflight(client)

    engine = AgentEngine(client=client, verbose=args.verbose)

    try:
        result = engine.run(user_query)
        if args.verbose:
            print("[\033[94mNanoHat\033[0m]\n" + result)
        else:
            print(result)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
