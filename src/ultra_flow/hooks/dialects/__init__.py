"""Dialects translate a runtime's hook JSON to the canonical event and back."""

from importlib import import_module


def get(runtime: str):
    return import_module(f"ultra_flow.hooks.dialects.{runtime.replace('-', '_')}")
