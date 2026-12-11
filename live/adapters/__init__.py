"""Un adapter per piattaforma: legge i risultati e li restituisce nel formato comune."""

from __future__ import annotations


def get_adapter(name: str):
    if name == "picklebook":
        from live.adapters import picklebook

        return picklebook
    if name == "ppatour":
        from live.adapters import ppatour

        return ppatour
    if name == "tournify":
        from live.adapters import tournify

        return tournify
    if name == "tournated":
        from live.adapters import tournated

        return tournated
    if name == "pickleprotour":
        from live.adapters import pickleprotour

        return pickleprotour
    raise ValueError(f"Adapter sconosciuto: {name}")
