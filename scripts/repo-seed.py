#!/usr/bin/env python3
"""repo-seed maintainer tooling: build, labels, notes. Never copied into targets."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYNC_SCRIPT = ROOT / "pack" / "files" / "scripts" / "sync-docs.py"


def load_sync():
    spec = importlib.util.spec_from_file_location("sync_docs", SYNC_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["sync_docs"] = module
    spec.loader.exec_module(module)
    return module


# build

def contained_file(root: Path, relative: str, kind: str) -> Path:
    source = root / relative
    if source.is_symlink():
        raise ValueError(f"{kind} cannot be a symbolic link: {relative}")
    resolved = source.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as ex:
        raise ValueError(f"{kind} resolves outside {root.name}: {relative}") from ex
    if not resolved.is_file():
        raise FileNotFoundError(f"Missing {kind.lower()}: {relative}")
    return resolved


def build_archive(source_root: Path, output_dir: Path) -> Path:
    pack_root = source_root / "pack"
    manifest = load_sync().load_manifest(pack_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / f"repo-seed-pack-{manifest.pack_version}.zip"
    files_root = pack_root / "files"
    package_sources = [(p, contained_file(pack_root, p, "Package file")) for p in manifest.package_files]
    # Generated assets share their source file, so only authored paths ship.
    asset_sources = [
        (a.path, contained_file(files_root, a.path, "Release source")) for a in manifest.assets if a.source is None
    ]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(pack_root / "manifest.json", "pack/manifest.json")
        for path, source in package_sources:
            bundle.write(source, f"pack/{path}")
        for path, source in asset_sources:
            bundle.write(source, f"pack/files/{path}")
    print(f"created {archive}")
    return archive


# labels
LABEL_LIST_LIMIT = 1000
DEFAULT_CATALOG = ROOT / "pack" / "github-labels.json"
RETIRED_TYPE_REPLACEMENT = "type: feature, type: tech-debt, or type: chore"
LEGACY_LABELS = {
    "bug": "type: bug",
    "enhancement": "type: feature",
    "feature": "type: feature",
    "critical": None,
    "high": None,
    "medium": None,
    "low": None,
    "lowest": None,
    "priority: critical": None,
    "priority: high": None,
    "priority: medium": None,
    "priority: low": None,
    "type: decision": RETIRED_TYPE_REPLACEMENT,
    "type: idea": RETIRED_TYPE_REPLACEMENT,
}


def legacy_hint(replacement: str | None) -> str:
    return "retired, no replacement" if replacement is None else f"replace with '{replacement}'"


def load_catalog(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Label catalog must be a JSON object")
    labels = data.get("labels")
    if not isinstance(labels, list) or not labels:
        raise ValueError("Label catalog must define a non-empty 'labels' array")
    seen: set[str] = set()
    for entry in labels:
        if not isinstance(entry, dict):
            raise ValueError("Each catalog entry must be an object")
        name = entry.get("name")
        description = entry.get("description")
        if not isinstance(name, str) or not name:
            raise ValueError("Each catalog label needs a non-empty 'name'")
        if not isinstance(description, str) or not description:
            raise ValueError(f"Label '{name}' needs a non-empty string 'description'")
        color = entry.get("color")
        if color is not None and not isinstance(color, str):
            raise ValueError(f"Label '{name}' color must be a string")
        if name in seen:
            raise ValueError(f"Duplicate label in catalog: {name}")
        seen.add(name)
    return labels


def require_gh() -> str:
    gh = shutil.which("gh")
    if gh is None:
        raise RuntimeError("The GitHub CLI ('gh') is required and was not found on PATH")
    return gh


def fetch_hosted_labels(gh: str, repo: str | None) -> list[dict]:
    command = [gh, "label", "list", "--json", "name,description,color", "--limit", str(LABEL_LIST_LIMIT)]
    if repo:
        command.extend(["--repo", repo])
    result = subprocess.run(command, capture_output=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise RuntimeError(f"gh label list failed: {result.stderr.strip()}")
    labels = json.loads(result.stdout)
    if len(labels) >= LABEL_LIST_LIMIT:
        raise RuntimeError(
            f"The repository has {LABEL_LIST_LIMIT} or more labels, so the list may be truncated; refusing to compare"
        )
    return labels


def run_label_mutation(command: list[str], operation: str, name: str) -> None:
    result = subprocess.run(command, capture_output=True, encoding="utf-8", check=False)
    if result.returncode != 0:
        raise RuntimeError(f"gh label {operation} failed for '{name}': {result.stderr.strip()}")


def create_label(gh: str, repo: str | None, label: dict) -> None:
    command = [gh, "label", "create", label["name"], "--description", label.get("description", "")]
    if label.get("color"):
        command.extend(["--color", label["color"]])
    if repo:
        command.extend(["--repo", repo])
    run_label_mutation(command, "create", label["name"])


def update_label(gh: str, repo: str | None, label: dict, existing_name: str | None = None) -> None:
    command = [gh, "label", "edit", existing_name or label["name"], "--description", label.get("description", "")]
    if existing_name is not None and existing_name != label["name"]:
        command.extend(["--name", label["name"]])
    if label.get("color"):
        command.extend(["--color", label["color"]])
    if repo:
        command.extend(["--repo", repo])
    run_label_mutation(command, "edit", label["name"])


def label_differs(label: dict, existing: dict) -> bool:
    if label.get("description") and existing.get("description") != label["description"]:
        return True
    if label.get("color") and (existing.get("color") or "").lower() != label["color"].lower():
        return True
    return existing.get("name") != label["name"]


def index_by_name(hosted: list[dict]) -> dict[str, dict]:
    return {entry["name"].lower(): entry for entry in hosted}


def audit(catalog: list[dict], hosted: list[dict]) -> list[str]:
    hosted_by_name = index_by_name(hosted)
    findings: list[str] = []
    for label in catalog:
        name = label["name"]
        existing = hosted_by_name.get(name.lower())
        if existing is None:
            findings.append(f"missing: {name}")
        elif label_differs(label, existing):
            findings.append(f"drift: {name} differs from the canonical catalog")
    for legacy_name, replacement in LEGACY_LABELS.items():
        if legacy_name.lower() in hosted_by_name:
            findings.append(f"legacy label: '{legacy_name}' is still hosted ({legacy_hint(replacement)})")
    return findings


def apply_catalog(gh: str, repo: str | None, catalog: list[dict], hosted: list[dict]) -> list[str]:
    hosted_by_name = index_by_name(hosted)
    report: list[str] = []
    for label in catalog:
        existing = hosted_by_name.get(label["name"].lower())
        if existing is None:
            create_label(gh, repo, label)
            report.append(f"created: {label['name']}")
        elif label_differs(label, existing):
            update_label(gh, repo, label, existing["name"])
            report.append(f"updated: {label['name']}")
    for legacy_name, replacement in LEGACY_LABELS.items():
        if legacy_name.lower() in hosted_by_name:
            report.append(f"legacy label present, not removed: '{legacy_name}' ({legacy_hint(replacement)})")
    return report


# notes
DEFAULT_CHANGELOG = ROOT / "CHANGELOG.md"
SEMVER_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


def heading_lines(lines: list[str]) -> list[int]:
    indexes: list[int] = []
    fence: str | None = None
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        marker = stripped[:3] if stripped.startswith(("```", "~~~")) else None
        if marker is not None:
            fence = None if fence == marker else (fence or marker)
        elif fence is None and line.startswith("## "):
            indexes.append(index)
    return indexes


def entry_for(changelog: str, version: str) -> str:
    if not SEMVER_PATTERN.fullmatch(version):
        raise ValueError(f"Not a MAJOR.MINOR.PATCH version: {version}")
    lines = changelog.split("\n")
    headings = heading_lines(lines)
    start = next((index for index in headings if lines[index].startswith(f"## {version} - ")), None)
    if start is None:
        raise ValueError(f"CHANGELOG.md has no entry for version {version}")
    end = next((index for index in headings if index > start), len(lines))
    body = "\n".join(lines[start + 1 : end]).strip()
    if not body:
        raise ValueError(f"CHANGELOG.md entry for version {version} is empty")
    return body


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="repo-seed maintainer tooling.")
    commands = parser.add_subparsers(dest="command", required=True)

    cmd = commands.add_parser("build", help="Build the release archive.")
    cmd.add_argument("--source", default=".", help="Repository root containing pack/. Defaults to the current directory.")
    cmd.add_argument("--output", default="dist", help="Output directory. Defaults to dist.")

    cmd = commands.add_parser("labels", help="Check or apply the hosted label catalog.")
    cmd.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Label catalog JSON. Defaults to pack/github-labels.json.")
    cmd.add_argument("--repo", help="owner/repo. Defaults to the current gh repository.")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Report drift without changing labels.")
    mode.add_argument("--apply", action="store_true", help="Create missing labels and update managed fields. Never deletes.")

    cmd = commands.add_parser("notes", help="Print the CHANGELOG.md entry for one version.")
    cmd.add_argument("version", help="Version such as 5.18.0, without a leading v.")
    cmd.add_argument("--changelog", default=str(DEFAULT_CHANGELOG), help="Changelog path. Defaults to CHANGELOG.md.")
    return parser


def run_labels(args: argparse.Namespace) -> int:
    catalog = load_catalog(Path(args.catalog).expanduser().resolve())
    gh = require_gh()
    hosted = fetch_hosted_labels(gh, args.repo)
    if args.check:
        findings = audit(catalog, hosted)
        print("\n".join(findings) if findings else "no drift detected")
        return 1 if findings else 0
    for line in apply_catalog(gh, args.repo, catalog, hosted):
        print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "build":
            build_archive(Path(args.source).expanduser().resolve(), Path(args.output).expanduser().resolve())
        elif args.command == "labels":
            return run_labels(args)
        else:
            print(entry_for(Path(args.changelog).expanduser().read_text(encoding="utf-8"), args.version))
    except (OSError, ValueError, RuntimeError) as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
