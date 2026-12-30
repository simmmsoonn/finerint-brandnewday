"""Checks the four spec models for a tool call, a structured answer and a scanned page: python -m app.agents.smoke"""
from __future__ import annotations

import base64
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor

import openai

from ..settings import config
from .models import ModelFailed, Models

_TOOL = [{"type": "function", "function": {"name": "save_fact", "description": "Saves one figure", "parameters": {"type": "object", "properties": {"item": {"type": "string"}, "value": {"type": "string"}}, "required": ["item", "value"]}}}]


def _picture() -> str:
    from PIL import Image, ImageDraw

    page = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(page).text((20, 60), "Total revenue 11,432.3 RMB million", fill="black", font_size=36)
    buffer = io.BytesIO()
    page.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def check(models: Models, model: str, ability: str) -> tuple[bool, str]:
    started = time.monotonic()
    try:
        if ability == "tool call":
            reply = models.complete(model, [{"role": "user", "content": "Revenue was 11,432.3. Save it with save_fact, item revenue."}], tools=_TOOL)
            passed = bool(reply.calls) and "11,432.3" in json.loads(reply.calls[0].arguments).get("value", "")
        elif ability == "structured answer":
            reply = models.complete(model, [{"role": "user", "content": 'Cash covers debt 3 times. Answer with JSON only: {"verdict": "lend" or "no_lend", "reason": "..."}'}], response_format={"type": "json_object"})
            passed = json.loads(reply.text).get("verdict") in ("lend", "no_lend")
        else:
            reply = models.complete(model, [{"role": "user", "content": [{"type": "text", "text": "Copy the text in this picture."}, {"type": "image_url", "image_url": {"url": _picture()}}]}])
            passed = "11,432.3" in reply.text
        return passed, f"{time.monotonic() - started:.1f}s"
    except openai.APIStatusError as error:
        return False, f"HTTP {error.status_code}"
    except (openai.APIError, ModelFailed, json.JSONDecodeError, AttributeError) as error:
        return False, type(error).__name__


def main() -> dict[str, dict[str, bool]]:
    spec = list(dict.fromkeys(config()["spec_models"].values()))
    abilities = ("tool call", "structured answer", "scanned page")
    models, results = Models(), {}
    with ThreadPoolExecutor(6) as pool:
        waiting = {(model, ability): pool.submit(check, models, model, ability) for model in spec for ability in abilities}
        for (model, ability), job in waiting.items():
            passed, detail = job.result()
            results.setdefault(model, {})[ability] = passed
            print(f"{model:28s} {ability:18s} {'pass' if passed else 'FAIL'}  {detail}")
    print("\nRoles in use:", ", ".join(f"{role} = {model}" for role, model in config()["models"].items()))
    return results


if __name__ == "__main__":
    main()
