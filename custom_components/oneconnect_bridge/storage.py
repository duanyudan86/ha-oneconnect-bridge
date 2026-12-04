from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
from typing import Any

from .const import DOMAIN


_PATH_SEPARATORS = ("/", "\\", "\x00")


def is_safe_child_key(key: object) -> bool:
    """Return whether a mapping key can be used as a single child directory name."""

    return (
        isinstance(key, str)
        and bool(key)
        and key not in {".", ".."}
        and not any(char in key for char in _PATH_SEPARATORS)
        and not any(ord(char) < 0x20 or ord(char) == 0x7F for char in key)
    )


class GatewayStore:
    """Store runtime material below HA's .storage directory."""

    def __init__(self, config_dir: str, serial: str) -> None:
        if not serial or any(char not in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_-" for char in serial):
            raise ValueError("gateway serial contains an unsafe path character")
        self._serial = serial
        self._gateways_root = (
            Path(config_dir) / ".storage" / DOMAIN / "gateways"
        )
        self.root = self._gateways_root / serial
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def path(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        if self.root.resolve() not in path.parents and path != self.root.resolve():
            raise ValueError("storage path escapes the gateway directory")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        return path

    def read_json(self, relative: str) -> dict[str, Any] | None:
        path = self.path(relative)
        if not path.is_file():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(f"stored JSON is invalid: {path}") from error
        if not isinstance(value, dict):
            raise ValueError(f"stored JSON object expected: {path}")
        return value

    def child_material_paths(self) -> list[tuple[str, str]]:
        """List legacy and product-specific registrations for each child key."""
        children_root = self.root / "children"
        if not children_root.is_dir():
            return []

        paths: list[tuple[str, str]] = []
        for child_root in sorted(children_root.iterdir(), key=lambda path: path.name):
            if not child_root.is_dir():
                continue
            legacy = child_root / "material.json"
            if legacy.is_file():
                paths.append((child_root.name, legacy.relative_to(self.root).as_posix()))
            for binding in sorted((child_root / "bindings").glob("*.json")):
                if binding.is_file():
                    paths.append((child_root.name, binding.relative_to(self.root).as_posix()))
        return paths

    def read_child_materials(self) -> dict[str, dict[str, Any]]:
        """Read credentials for cloud cleanup when removing the gateway."""
        materials: dict[str, dict[str, Any]] = {}
        for _, relative in self.child_material_paths():
            try:
                value = self.read_json(relative)
            except (OSError, ValueError):
                value = None
            materials[relative.removeprefix("children/")] = value or {}
        return materials

    def write_json(self, relative: str, value: dict[str, Any]) -> Path:
        path = self.path(relative)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.chmod(temporary, 0o600)
        temporary.replace(path)
        os.chmod(path, 0o600)
        return path

    def ensure_mapping_file(self, source: Path) -> Path:
        """Copy the bundled sample mapping once into this gateway scope."""

        target = self.path("mapping.yaml")
        if target.is_file():
            return target
        if not source.is_file():
            raise FileNotFoundError(source)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_bytes(source.read_bytes())
        os.chmod(temporary, 0o600)
        temporary.replace(target)
        os.chmod(target, 0o600)
        return target

    def remove_gateway(self) -> None:
        """Remove exactly this gateway's storage scope."""

        root = self.root.resolve()
        gateways_root = self._gateways_root.resolve()
        if root.parent != gateways_root or root.name != self._serial:
            raise ValueError("refusing to remove an unexpected gateway path")
        if root.is_dir():
            shutil.rmtree(root)

    def remove_child_material(self, key: str, relative: str) -> None:
        """Forget one registration after the cloud confirmed its removal."""
        child_root = f"children/{key}"
        if relative == f"{child_root}/material.json":
            self.path(f"{child_root}/identity.json").unlink(missing_ok=True)
        self.path(relative).unlink(missing_ok=True)
