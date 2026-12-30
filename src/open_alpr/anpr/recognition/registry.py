"""Discoverable ALPR engine adapters.

Third-party providers can register an entry point in the open_alpr.engines
group. Each entry point must load a factory accepting the engine configuration
dictionary and returning an object with predict(image).
"""

from __future__ import annotations

from importlib.metadata import entry_points
from typing import Any, Callable

from open_alpr.anpr.recognition.fast_alpr_engine import FastALPREngine

ENGINE_GROUP = "open_alpr.engines"


def engine_factories() -> dict[str, Callable[[dict], Any]]:
    factories: dict[str, Callable[[dict], Any]] = {
        "fast_alpr": lambda config: FastALPREngine(
            config["detector_model"], config["ocr_model"]
        )
    }
    for entry_point in entry_points(group=ENGINE_GROUP):
        if entry_point.name == "fast_alpr":
            continue
        factories[entry_point.name] = entry_point.load()
    return factories


def available_engines() -> dict[str, str]:
    labels = {"fast_alpr": "FastALPR / ONNX Runtime"}
    for entry_point in entry_points(group=ENGINE_GROUP):
        if entry_point.name != "fast_alpr":
            labels[entry_point.name] = entry_point.name.replace("_", " ").title()
    return labels


def create_engine(config: dict) -> Any:
    name = str(config.get("name", "fast_alpr"))
    factory = engine_factories().get(name)
    if factory is None:
        raise ValueError(
            f"Unknown ALPR engine '{name}'. Available engines: "
            f"{', '.join(engine_factories())}"
        )
    engine = factory(config)
    if not callable(getattr(engine, "predict", None)):
        raise TypeError(
            f"ALPR engine '{name}' must return an object with predict(image)"
        )
    return engine
