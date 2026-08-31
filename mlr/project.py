"""Manifest parsing and normalized project specification helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mlr.simple_yaml import load_simple_yaml

TYPE_WIDTHS: dict[str, int] = {
    "bool": 1,
    "u8": 8,
    "u32": 32,
}
MAX_SERVICES = 256


def find_repo_root(workspace_dir: Path) -> Path:
    """Find the nearest workspace ancestor that contains component definitions."""
    resolved_workspace = workspace_dir.resolve()
    for candidate in (resolved_workspace, *resolved_workspace.parents):
        if (candidate / "components").is_dir():
            return candidate
    raise FileNotFoundError(
        f"could not find a repository root containing components/ above {workspace_dir}"
    )


def _mapping(value: Any, path: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be a mapping")
    return value


def sanitize_identifier(value: str) -> str:
    """Return a Verilog/C friendly identifier."""
    cleaned = re.sub(r"[^0-9a-zA-Z_]", "_", value)
    if not cleaned:
        return "_"
    if cleaned[0].isdigit():
        cleaned = "_" + cleaned
    return cleaned


@dataclass(slots=True)
class ServiceSpec:
    component_type: str
    component_name: str
    name: str
    access: str
    data_type: str
    width: int
    description: str | None = None
    code_hint: int | None = None
    service_id: int = -1

    @property
    def c_macro_name(self) -> str:
        return sanitize_identifier(f"PERIPHX_{self.component_name}_{self.name}_ID").upper()

    @property
    def c_function_name(self) -> str:
        return sanitize_identifier(f"periphx_{self.component_name}_{self.name}")

    @property
    def port_prefix(self) -> str:
        return sanitize_identifier(self.name)


@dataclass(slots=True)
class ComponentSpec:
    component_type: str
    name: str
    parameters: dict[str, Any] = field(default_factory=dict)
    pins: dict[str, Any] = field(default_factory=dict)
    services: list[ServiceSpec] = field(default_factory=list)
    interface_path: Path | None = None

    @property
    def module_prefix(self) -> str:
        return sanitize_identifier(f"periphx_{self.component_type}_adapter")

    @property
    def pin_port_names(self) -> dict[str, str]:
        return {pin_name: sanitize_identifier(f"{self.name}_{pin_name}") for pin_name in self.pins}


@dataclass(slots=True)
class ProjectSpec:
    workspace_dir: Path
    manifest_path: Path
    config: dict[str, Any]
    fpga: dict[str, Any]
    clock_pin: str | None
    rst_pin: str | None
    spi_pins: dict[str, str | None]
    components: list[ComponentSpec]
    services: list[ServiceSpec]
    total_services: int


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    data = load_simple_yaml(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("manifest root must be a mapping")
    return data


def load_project_spec(workspace_dir: Path, manifest_data: dict[str, Any]) -> ProjectSpec:
    repo_root = find_repo_root(workspace_dir)
    config = _mapping(manifest_data.get("config"), "config")
    fpga = _mapping(config.get("fpga"), "config.fpga")
    clock = _mapping(config.get("clock"), "config.clock")
    rst = _mapping(config.get("rst"), "config.rst")
    spi = _mapping(config.get("spi"), "config.spi")

    components_data = manifest_data.get("components", []) or []
    if not isinstance(components_data, list):
        raise ValueError("components must be a list")
    components: list[ComponentSpec] = []
    services: list[ServiceSpec] = []
    component_names: set[str] = set()
    component_identifiers: set[str] = set()

    for component_index, comp_entry in enumerate(components_data):
        if not isinstance(comp_entry, dict):
            raise ValueError(f"components[{component_index}] must be a mapping")
        comp_type = str(comp_entry.get("type", "")).strip()
        comp_name = str(comp_entry.get("name", "")).strip()
        if not comp_type:
            raise ValueError("component type cannot be empty")
        if not comp_name:
            raise ValueError(f"component {comp_type} is missing a name")
        if comp_name in component_names:
            raise ValueError(f"duplicate component name: {comp_name}")
        component_identifier = sanitize_identifier(comp_name)
        if component_identifier in component_identifiers:
            raise ValueError(f"component name collides after sanitizing: {comp_name}")
        component_names.add(comp_name)
        component_identifiers.add(component_identifier)

        parameters = _mapping(
            comp_entry.get("parameters"), f"component {comp_name}.parameters"
        )
        pins = _mapping(comp_entry.get("pins"), f"component {comp_name}.pins")

        interface_path = repo_root / "components" / comp_type / "interface.yml"
        if not interface_path.exists():
            raise FileNotFoundError(f"missing interface file: {interface_path}")

        interface_data = _mapping(
            load_simple_yaml(interface_path.read_text(encoding="utf-8")),
            f"interface {interface_path}",
        )

        interface_component = str(interface_data.get("component", "")).strip()
        if interface_component and interface_component != comp_type:
            raise ValueError(
                f"interface component mismatch for {comp_name}: "
                f"expected {comp_type}, got {interface_component}"
            )

        service_entries = interface_data.get("services", []) or []
        if not isinstance(service_entries, list):
            raise ValueError(f"services in {interface_path} must be a list")
        comp_services: list[ServiceSpec] = []
        service_names: set[str] = set()
        for service_index, service_entry in enumerate(service_entries):
            if not isinstance(service_entry, dict):
                raise ValueError(
                    f"services[{service_index}] in {interface_path} must be a mapping"
                )
            service_name = str(service_entry.get("name", "")).strip()
            access = str(service_entry.get("access", "")).strip().lower()
            data_type = str(service_entry.get("type", "")).strip()
            description = service_entry.get("description")
            code_hint_raw = service_entry.get("code")
            code_hint = int(code_hint_raw, 0) if isinstance(code_hint_raw, str) else code_hint_raw

            if not service_name:
                raise ValueError(f"service entry in {comp_name} is missing a name")
            if service_name in service_names:
                raise ValueError(f"duplicate service name: {comp_name}.{service_name}")
            service_names.add(service_name)
            if access not in {"input", "output"}:
                raise ValueError(
                    f"service {comp_name}.{service_name} has unsupported access: {access}"
                )
            if data_type not in TYPE_WIDTHS:
                raise ValueError(
                    f"service {comp_name}.{service_name} has unsupported type: {data_type}"
                )

            spec = ServiceSpec(
                component_type=comp_type,
                component_name=comp_name,
                name=service_name,
                access=access,
                data_type=data_type,
                width=TYPE_WIDTHS[data_type],
                description=description if isinstance(description, str) else None,
                code_hint=int(code_hint) if code_hint is not None else None,
            )
            comp_services.append(spec)
            services.append(spec)

        components.append(
            ComponentSpec(
                component_type=comp_type,
                name=comp_name,
                parameters=parameters,
                pins=pins,
                services=comp_services,
                interface_path=interface_path,
            )
        )

    if len(services) > MAX_SERVICES:
        raise ValueError(
            f"project defines {len(services)} services, but the protocol supports at most "
            f"{MAX_SERVICES}"
        )

    for service_id, service in enumerate(services):
        service.service_id = service_id

    return ProjectSpec(
        workspace_dir=workspace_dir,
        manifest_path=workspace_dir / "manifest.yaml",
        config=config,
        fpga=fpga,
        clock_pin=clock.get("input_pin"),
        rst_pin=rst.get("input_pin"),
        spi_pins={
            "spi_clk_pin": spi.get("spi_clk_pin"),
            "spi_cs_pin": spi.get("spi_cs_pin"),
            "spi_mosi_pin": spi.get("spi_mosi_pin"),
            "spi_miso_pin": spi.get("spi_miso_pin"),
        },
        components=components,
        services=services,
        total_services=len(services),
    )
