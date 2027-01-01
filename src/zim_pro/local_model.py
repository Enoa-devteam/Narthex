"""LM Studio native inventory and explicit local model preparation."""

import argparse
import asyncio
import json
import subprocess
from dataclasses import asdict, dataclass

import httpx

from .config import Config


@dataclass(frozen=True)
class Status:
    state: str
    detail: str
    context: int | None = None


def failure(text: str, code: int = 0) -> Status:
    lower = text.lower()
    if (
        code == 507
        or "http 507" in lower
        or any(
            s in lower
            for s in (
                "out of memory",
                "insufficient memory",
                "vram",
                "oom",
                "failed to allocate",
                "insufficient resources",
                "not enough memory",
            )
        )
    ):
        return Status("resource_exhausted", "Free memory or reduce model context and GPU offload.")
    if any(s in lower for s in ("vocab", "tokenizer", "tokeniser")):
        return Status("vocabulary_missing", "Check the model's local vocabulary and tokenizer.")
    if "timeout" in lower or "timed out" in lower:
        return Status("timeout", "Local model timed out. Check its load and retry.")
    return Status("model_error", "Check the local model and its service logs.")


def origin(cfg: Config) -> str:
    return f"http://127.0.0.1:{cfg.local_port}"


def inspect_models(cfg: Config, data: dict) -> Status:
    models = data["models"]
    if not isinstance(models, list):
        raise ValueError
    installed = False
    for model in models:
        if model["type"] != "llm":
            continue
        installed |= model["key"] == cfg.local_key
        for instance in model["loaded_instances"]:
            if instance["id"] != cfg.local_model:
                continue
            if cfg.local_key and model["key"] != cfg.local_key:
                return Status("alias_conflict", "The alias belongs to a different model.")
            return Status(
                "ready", "Local model ready.", instance.get("config", {}).get("context_length")
            )
    if cfg.local_key and not installed:
        return Status("model_missing", "The configured model is not installed locally.")
    return Status("alias_missing", "Instance absent or expired. Load the selected model again.")


def auth(cfg: Config):
    if cfg.local_engine == "strata" and (key := cfg.strata_api_key.get_secret_value()):
        return {"Authorization": f"Bearer {key}"}
    return {}


async def _strata(client: httpx.AsyncClient, cfg: Config) -> Status:
    # Never wake a lazy model as a side effect of listing instances.
    health = await client.get(origin(cfg) + "/health")
    if health.status_code != 200 or (data := health.json()).get("service") != "strata":
        return Status("port_conflict", "Expected Strata on this port.")
    if data.get("loaded") is not True:
        return Status("unloaded", "Start the selected Strata model before evaluation.")
    response = await client.get(origin(cfg) + "/v1/models", headers=auth(cfg))
    if response.status_code in {401, 403}:
        return Status("unauthorized", "Check the Strata credential.")
    if response.status_code != 200:
        return Status("port_conflict", "Strata model inventory unavailable.")
    for entry in response.json()["data"]:
        if entry["id"] != cfg.local_model or entry.get("owned_by") != "strata":
            continue
        if entry.get("alias_of", entry["id"]) != data.get("model"):
            return Status("alias_conflict", "Instance differs from the loaded model.")
        if entry["status"]["value"] != "loaded":
            return Status("unloaded", "Strata model is not resident.")
        return Status("ready", "Strata model ready.", entry.get("context_length"))
    return Status("model_missing", "Selected model is absent from Strata.")


async def probe(cfg: Config) -> Status:
    if not cfg.local_model:
        return Status("unconfigured", "Set KIWIX_LOCAL_MODEL to a loaded local instance.")
    try:
        async with httpx.AsyncClient(
            trust_env=False, follow_redirects=False, timeout=min(5.0, cfg.local_timeout)
        ) as client:
            async with asyncio.timeout(min(5.0, cfg.local_timeout)):
                if cfg.local_engine == "strata":
                    return await _strata(client, cfg)
                response = await client.get(origin(cfg) + "/api/v1/models")
        if response.status_code in (401, 403):
            return Status("unauthorized", "Check local LM Studio authentication.")
        if response.status_code >= 500:
            return failure(response.text, response.status_code)
        if response.status_code == 200:
            return inspect_models(cfg, response.json())
    except (TimeoutError, httpx.TimeoutException):
        return failure("timeout")
    except httpx.ConnectError:
        return Status("unreachable", f"Start the model service on loopback port {cfg.local_port}.")
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
        pass
    return Status("port_conflict", "Expected the selected model API. Check the port and service.")


async def prepare(cfg: Config, gpu: str, ttl: int) -> Status:
    """Opt in to starting the server and loading one already-installed model."""
    if cfg.local_engine == "strata":
        return await probe(cfg)
    if (
        not cfg.local_key
        or not cfg.local_model
        or any(s.startswith("-") for s in (cfg.local_key, cfg.local_model))
    ):
        return Status("unconfigured", "Set both KIWIX_LOCAL_KEY and KIWIX_LOCAL_MODEL.")
    state = await probe(cfg)
    try:
        if state.state == "unreachable":
            await asyncio.to_thread(
                subprocess.run,
                [
                    "lms",
                    "server",
                    "start",
                    "--bind",
                    "127.0.0.1",
                    "--port",
                    str(cfg.local_port),
                ],
                check=True,
                timeout=30,
                capture_output=True,
            )
            state = await probe(cfg)
        if state.state != "alias_missing":
            return state
        await asyncio.to_thread(
            subprocess.run,
            [
                "lms",
                "load",
                cfg.local_key,
                "--identifier",
                cfg.local_model,
                "--context-length",
                str(cfg.local_context),
                "--parallel",
                "1",
                "--gpu",
                gpu,
                "--ttl",
                str(ttl),
                "-y",
            ],
            check=True,
            timeout=cfg.local_timeout,
            capture_output=True,
        )
    except subprocess.TimeoutExpired:
        return failure("timeout")
    except subprocess.CalledProcessError as exc:
        return failure((exc.stdout + exc.stderr).decode(errors="replace"))
    except OSError:
        return Status("cli_missing", "Install the LM Studio CLI and check PATH.")
    return await probe(cfg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--gpu", type=float, default=0.4)
    parser.add_argument("--ttl", type=int, default=1800)
    args = parser.parse_args()
    if not 0 <= args.gpu <= 1 or args.ttl <= 0:
        parser.error("GPU fraction must be in [0,1] and TTL must be positive")
    cfg = Config()
    result = asyncio.run(prepare(cfg, str(args.gpu), args.ttl) if args.prepare else probe(cfg))
    print(json.dumps(asdict(result)))
    raise SystemExit(0 if result.state == "ready" else 1)
