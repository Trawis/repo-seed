from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PACK_ROOT = REPOSITORY_ROOT / "pack"
SYNC_SCRIPT = PACK_ROOT / "files" / "scripts" / "sync-docs.py"
TOOLING = REPOSITORY_ROOT / "scripts" / "repo-seed.py"
GITHUB_LABELS_CATALOG = PACK_ROOT / "github-labels.json"
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_skill_frontmatter(content: str):
    lines = content.splitlines()
    if not lines or lines[0] != "---":
        raise AssertionError("SKILL.md must start with YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise AssertionError("SKILL.md frontmatter is not closed") from exc

    fields = {}
    current_key = None
    for line in lines[1:end]:
        if not line.strip():
            continue
        is_continuation = line[:1].isspace()
        if not is_continuation and ":" in line:
            key, value = (part.strip() for part in line.split(":", 1))
            if key in fields:
                raise AssertionError(f"duplicate frontmatter field: {key}")
            fields[key] = value
            current_key = key
        elif current_key is not None:
            # Fold a multi-line / block / quoted YAML value onto its key.
            fields[current_key] = f"{fields[current_key]} {line.strip()}".strip()
        else:
            raise AssertionError(f"unsupported frontmatter line: {line!r}")
    return fields, "\n".join(lines[end + 1 :]).strip()


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sync = load_module("sync_docs", SYNC_SCRIPT)
tooling = load_module("repo_seed_tooling", TOOLING)

PACK_VERSION = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))["pack_version"]


def schema_1_state(profile: str = "app", managed_files: dict[str, str] | None = None) -> dict:
    """A minimal schema-1 state representative of the active pre-5.0 fleet."""
    return {
        "schema_version": 1,
        "pack_version": "4.1.0",
        "profile": profile,
        "managed_files": managed_files or {},
        "tombstones": {},
    }


def schema_2_state(
    profile: str = "app",
    conventions: list[str] | None = None,
    managed_files: dict[str, str] | None = None,
    tombstones: dict[str, str] | None = None,
    pack_version: str = "5.0.0",
) -> dict:
    """A schema-2 state, optionally carrying historical evidence a current
    manifest no longer fully recognizes (a removed convention id, a managed
    path no longer in the manifest).
    """
    return {
        "schema_version": 2,
        "pack_version": pack_version,
        "profile": profile,
        "conventions": list(conventions or []),
        "managed_files": managed_files or {},
        "tombstones": tombstones or {},
    }


class ManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = sync.load_manifest(PACK_ROOT)

    def test_manifest_is_versioned_and_complete(self):
        self.assertEqual(self.manifest.schema_version, 3)
        self.assertEqual(self.manifest.pack_version, PACK_VERSION)
        self.assertEqual(self.manifest.state_file, ".repo-seed-state.json")
        self.assertEqual(self.manifest.profiles, ("minimal", "library", "app", "game"))
        self.assertEqual(self.manifest.package_files, ("README.md", "LICENSE", "github-labels.json"))
        for package_file in self.manifest.package_files:
            self.assertTrue((PACK_ROOT / package_file).is_file(), package_file)
        for asset in self.manifest.assets:
            self.assertTrue((PACK_ROOT / "files" / Path(asset.source_path)).is_file(), asset.path)

    def test_cli_version_comes_from_manifest(self):
        self.assertEqual(sync.resolve_cli_version(str(PACK_ROOT), None), self.manifest.pack_version)

    def test_pack_directory_and_manifest_inventory_match(self):
        files_root = PACK_ROOT / "files"
        actual = {
            path.relative_to(files_root).as_posix()
            for path in files_root.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        listed = {asset.source_path for asset in self.manifest.assets}
        self.assertEqual(actual, listed)

        actual_package_files = {
            path.name
            for path in PACK_ROOT.iterdir()
            if path.is_file() and path.name != "manifest.json"
        }
        self.assertEqual(actual_package_files, set(self.manifest.package_files))
        self.assertEqual(
            (PACK_ROOT / "LICENSE").read_text(encoding="utf-8"),
            (REPOSITORY_ROOT / "LICENSE").read_text(encoding="utf-8"),
        )

    def test_manifest_uses_target_mirroring_paths_only(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        forbidden = {"id", "source", "target", "role", "legacy_targets", "previous_hashes", "migration"}
        self.assertNotIn("migration", raw)
        for asset in raw["assets"]:
            self.assertFalse(forbidden.intersection(asset), asset)

    def test_core_guidance_is_installed_for_every_profile_regardless_of_conventions(self):
        all_profiles = {"minimal", "library", "app", "game"}
        library_profiles = {"library", "app", "game"}
        expected = {
            "AGENTS.md": all_profiles,
            "scripts/sync-docs.py": all_profiles,
            ".agents/guidelines/documentation.md": all_profiles,
            ".agents/guidelines/git.md": all_profiles,
            ".agents/guidelines/ci-cd.md": all_profiles,
            ".agents/guidelines/issues.md": all_profiles,
            ".agents/skills/rs-code-review/SKILL.md": all_profiles,
            ".agents/skills/rs-issue-authoring/SKILL.md": all_profiles,
            ".agents/skills/rs-issue-implementation/SKILL.md": all_profiles,
            ".agents/skills/rs-project-review/SKILL.md": all_profiles,
            ".agents/skills/rs-repository-audit/SKILL.md": all_profiles,
            ".agents/skills/rs-repository-bootstrap/SKILL.md": all_profiles,
            ".agents/skills/rs-repository-upgrade/SKILL.md": all_profiles,
            ".agents/skills/rs-technical-design/SKILL.md": library_profiles,
            ".agents/skills/rs-documentation-bootstrap/SKILL.md": library_profiles,
        }
        # Every skill is installed under both surfaces with the same profiles.
        for path in [path for path in expected if path.startswith(".agents/skills/")]:
            expected[path.replace(".agents/skills/", ".claude/skills/", 1)] = expected[path]
        actual = {
            asset.path: set(asset.profiles)
            for asset in self.manifest.assets
            if asset.asset_type == "managed" and asset.convention is None
        }
        self.assertEqual(actual, expected)

    def test_convention_catalog_is_independent_of_profile(self):
        all_profiles = {"minimal", "library", "app", "game"}
        expected = {
            ".agents/conventions/csharp.md": "csharp",
            ".agents/conventions/css.md": "css",
            ".agents/conventions/html.md": "html",
            ".agents/conventions/javascript.md": "javascript",
            ".agents/conventions/laravel.md": "laravel",
            ".agents/conventions/php.md": "php",
            ".agents/conventions/powershell.md": "powershell",
            ".agents/conventions/python.md": "python",
            ".agents/conventions/scripts.md": "scripts",
            ".agents/conventions/shell.md": "shell",
            ".agents/conventions/sql.md": "sql",
            ".agents/conventions/unity.md": "unity",
        }
        convention_assets_by_path = {
            asset.path: asset for asset in self.manifest.assets if asset.convention is not None
        }
        self.assertEqual({path: asset.convention for path, asset in convention_assets_by_path.items()}, expected)
        for path, asset in convention_assets_by_path.items():
            self.assertEqual(set(asset.profiles), all_profiles, path)
        self.assertEqual(sync.known_conventions(self.manifest), frozenset(expected.values()))

    def test_profiles_select_only_relevant_project_templates(self):
        common = {"changelog.template.md", "readme.template.md"}
        expected = {
            "minimal": common,
            "library": common | {"architecture.template.md", "tsd.template.md"},
            "app": common | {"architecture.template.md", "fsd.template.md", "tsd.template.md", "user-guide.template.md"},
            "game": common | {"architecture.template.md", "gdd.template.md", "tsd.template.md"},
        }
        for profile, expected_names in expected.items():
            selected = sync.assets_for_profile(self.manifest, profile)
            actual_names = {
                Path(asset.path).name
                for asset in selected
                if asset.asset_type == "template"
                and asset.path.startswith("docs/templates/")
                and "/.github/" not in asset.path
                and Path(asset.path).name != "editorconfig.template"
            }
            self.assertEqual(actual_names, expected_names, profile)

    def test_tsd_template_is_reference_only(self):
        assets = {asset.path: asset for asset in self.manifest.assets}
        self.assertIsNone(assets["docs/templates/tsd.template.md"].scaffold_target)
        self.assertEqual(
            assets["docs/templates/architecture.template.md"].scaffold_target,
            "docs/project/architecture.md",
        )

    def test_optional_group_covers_the_on_demand_documents(self):
        optional_targets = {
            asset.scaffold_target
            for asset in self.manifest.assets
            if asset.scaffold_group == "optional"
        }
        self.assertEqual(
            optional_targets,
            {
                "docs/project/architecture.md",
                "docs/project/fsd.md",
                "docs/project/gdd.md",
                "docs/project/user-guide.md",
            },
        )
        project_targets = {
            asset.scaffold_target
            for asset in self.manifest.assets
            if asset.scaffold_group == "project"
        }
        self.assertEqual(project_targets, {"README.md", "CHANGELOG.md"})

    def test_template_scaffold_fields_must_be_both_present_or_absent(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        asset = next(
            item
            for item in raw["assets"]
            if item["path"] == "docs/templates/tsd.template.md"
        )
        asset["scaffold_group"] = "project"
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            shutil.copytree(PACK_ROOT / "files", pack / "files")
            raw["package_files"] = []
            (pack / "manifest.json").write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "both scaffold fields or neither"):
                sync.load_manifest(pack)

    def test_unsafe_paths_are_rejected(self):
        for value in ("../outside", "/absolute", r"docs\windows", "C:/drive", "docs/./file"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    sync.relative_path(value, "test")

    def test_invalid_manifest_and_missing_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            (pack / "files").mkdir()
            invalid = {
                "schema_version": 3,
                "pack_version": PACK_VERSION,
                "state_file": ".repo-seed-state.json",
                "profiles": ["minimal"],
                "assets": [
                    {
                        "path": "../outside.md",
                        "type": "managed",
                        "profiles": ["minimal"],
                    }
                ],
            }
            (pack / "manifest.json").write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaises(ValueError):
                sync.load_manifest(pack)

            invalid["assets"][0]["path"] = "missing.md"
            (pack / "manifest.json").write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                sync.load_manifest(pack)

    def test_unsupported_schema_version_is_rejected(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        for version in (2, 4, None):
            with self.subTest(version=version):
                with tempfile.TemporaryDirectory() as temp:
                    pack = Path(temp)
                    shutil.copytree(PACK_ROOT / "files", pack / "files")
                    modified = dict(raw)
                    modified["schema_version"] = version
                    (pack / "manifest.json").write_text(json.dumps(modified), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "schema_version"):
                        sync.load_manifest(pack)

    def test_package_files_must_be_safe_and_present(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            managed = pack / "files/AGENTS.md"
            managed.parent.mkdir(parents=True)
            managed.write_text("# Managed\n", encoding="utf-8")
            manifest = {
                "schema_version": 3,
                "pack_version": PACK_VERSION,
                "state_file": ".repo-seed-state.json",
                "profiles": ["minimal"],
                "package_files": ["../README.md"],
                "assets": [
                    {"path": "AGENTS.md", "type": "managed", "profiles": ["minimal"]}
                ],
            }
            (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unsafe path"):
                sync.load_manifest(pack)

            manifest["package_files"] = ["README.md"]
            (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                sync.load_manifest(pack)

    def test_manifest_rejects_scaffold_managed_path_collisions(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            template = pack / "files/docs/templates/readme.template.md"
            managed = pack / "files/README.md"
            template.parent.mkdir(parents=True)
            managed.parent.mkdir(parents=True, exist_ok=True)
            template.write_text(
                "# Template\n<!-- repo-seed-template:start -->\nmetadata\n"
                "<!-- repo-seed-template:end -->\nBody\n",
                encoding="utf-8",
            )
            managed.write_text("# Managed\n", encoding="utf-8")
            manifest = {
                "schema_version": 3,
                "pack_version": PACK_VERSION,
                "state_file": ".repo-seed-state.json",
                "profiles": ["minimal"],
                "assets": [
                    {"path": "README.md", "type": "managed", "profiles": ["minimal"]},
                    {
                        "path": "docs/templates/readme.template.md",
                        "type": "template",
                        "profiles": ["minimal"],
                        "scaffold_group": "project",
                        "scaffold_target": "README.md",
                    },
                ],
            }
            (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "collide"):
                sync.load_manifest(pack)

    def test_manifest_rejects_project_owned_workflow_paths(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))

        def assert_rejected(manifest):
            with tempfile.TemporaryDirectory() as temp:
                pack = Path(temp)
                (pack / "manifest.json").write_text(
                    json.dumps(manifest),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "project-owned tree"):
                    sync.load_manifest(pack, validate_sources=False)

        managed = json.loads(json.dumps(raw))
        managed["assets"][0]["path"] = ".github/workflows/ci.yml"
        assert_rejected(managed)

        scaffolded = json.loads(json.dumps(raw))
        template = next(
            asset
            for asset in scaffolded["assets"]
            if asset.get("scaffold_group") == "github"
        )
        template["scaffold_target"] = ".github/workflows/ci.yml"
        assert_rejected(scaffolded)

    def test_only_the_workflows_group_may_target_the_workflows_tree_and_only_inside_it(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        outside = json.loads(json.dumps(raw))
        template = next(a for a in outside["assets"] if a.get("scaffold_group") == "workflows")
        template["scaffold_target"] = ".github/other/repo-seed-audit.yml"
        for manifest in (outside,):
            with tempfile.TemporaryDirectory() as temp:
                pack = Path(temp)
                (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "must be under .github/workflows"):
                    sync.load_manifest(pack, validate_sources=False)
        # The shipped manifest is valid, with exactly one workflows scaffold.
        sync.load_manifest(PACK_ROOT, validate_sources=False)
        workflow_scaffolds = [a for a in raw["assets"] if a.get("scaffold_group") == "workflows"]
        self.assertEqual(sorted(a["scaffold_target"] for a in workflow_scaffolds),
            [".github/workflows/repo-seed-audit.yml", ".github/workflows/repo-seed-sync.yml"],
        )

    def test_convention_field_only_applies_to_managed_assets(self):
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        modified = json.loads(json.dumps(raw))
        template = next(asset for asset in modified["assets"] if asset["path"].endswith("readme.template.md"))
        template["convention"] = "csharp"
        modified["package_files"] = []
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            shutil.copytree(PACK_ROOT / "files", pack / "files")
            (pack / "manifest.json").write_text(json.dumps(modified), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "convention only applies to managed"):
                sync.load_manifest(pack)


class GuidanceAndTemplateTests(unittest.TestCase):
    def test_pack_ships_no_claude_instruction_file(self):
        paths = {asset.path for asset in sync.load_manifest(PACK_ROOT).assets}
        self.assertFalse({path for path in paths if Path(path).name in {"CLAUDE.md", "CLAUDE.local.md"}})

    def test_claude_skills_are_generated_from_the_authored_tree(self):
        manifest = sync.load_manifest(PACK_ROOT)
        raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse((PACK_ROOT / "files/.claude").exists())
        self.assertFalse([a for a in raw["assets"] if a["path"].startswith(".claude/skills/")])
        authored = {a.path: a for a in manifest.assets if a.path.startswith(".agents/skills/")}
        generated = {a.path: a for a in manifest.assets if a.path.startswith(".claude/skills/")}
        self.assertTrue(authored)
        self.assertEqual(
            {p.replace(".agents/skills/", ".claude/skills/", 1) for p in authored}, set(generated)
        )
        for path, asset in generated.items():
            source = authored[path.replace(".claude/skills/", ".agents/skills/", 1)]
            self.assertEqual(asset.source_path, source.path)
            self.assertEqual(asset.profiles, source.profiles)
            self.assertEqual(asset.asset_type, "managed")

    def test_managed_skill_files_have_valid_portable_structure(self):
        manifest = sync.load_manifest(PACK_ROOT)
        skill_assets = [
            asset
            for asset in manifest.assets
            if asset.asset_type == "managed"
            and "/skills/" in asset.path
            and asset.path.endswith("/SKILL.md")
        ]
        self.assertTrue(skill_assets)
        for asset in skill_assets:
            path = PACK_ROOT / "files" / asset.source_path
            fields, body = parse_skill_frontmatter(path.read_text(encoding="utf-8"))
            with self.subTest(path=asset.path):
                self.assertEqual(set(fields), {"name", "description"})
                name = fields["name"]
                description = fields["description"]
                self.assertRegex(name, SKILL_NAME_RE)
                self.assertLessEqual(len(name), 64)
                self.assertEqual(name, path.parent.name)
                self.assertTrue(description)
                self.assertLessEqual(len(description), 1024)
                self.assertTrue(body)

    def test_repository_audit_commands_named_by_the_skill_exist_and_write_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "target"
            target.mkdir()
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset())
            (target / "AGENTS.md").write_text("local edit\n", encoding="utf-8")
            before = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
            base = [
                sys.executable,
                str(target / "scripts/sync-docs.py"),
                "--source",
                str(PACK_ROOT),
                "--target",
                str(target),
            ]
            audit = subprocess.run(base + ["--audit"], capture_output=True, text=True, check=False)
            dry_run = subprocess.run(base + ["--dry-run"], capture_output=True, text=True, check=False)
            self.assertEqual(audit.returncode, 0, audit.stderr)
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn("drift: AGENTS.md", audit.stdout)
            after = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
            self.assertEqual(before, after)

    def test_repository_bootstrap_first_sync_matches_the_documented_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "target"
            (target / ".github/workflows").mkdir(parents=True)
            (target / ".github/workflows/ci.yml").write_text("name: project ci\n", encoding="utf-8")
            (target / "README.md").write_text("project readme\n", encoding="utf-8")
            (target / "AGENTS.md").write_text("project instructions\n", encoding="utf-8")
            script = PACK_ROOT / "files/scripts/sync-docs.py"
            args = [
                sys.executable,
                str(script),
                "--source",
                str(PACK_ROOT),
                "--target",
                str(target),
                "--profile",
                "library",
                "--conventions",
                "python",
                "--scaffold-project-files",
            ]
            before = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
            dry_run = subprocess.run(args + ["--dry-run"], capture_output=True, text=True, check=False)
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn("AGENTS.md (would overwrite managed copy; no recorded baseline)", dry_run.stdout)
            self.assertEqual(before, {p: p.read_bytes() for p in target.rglob("*") if p.is_file()})

            applied = subprocess.run(args, capture_output=True, text=True, check=False)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["profile"], "library")
            self.assertEqual(state["conventions"], ["python"])
            for surface in (".agents", ".claude"):
                self.assertTrue((target / surface / "skills/rs-repository-bootstrap/SKILL.md").is_file())
            self.assertTrue((target / ".agents/conventions/python.md").is_file())
            self.assertFalse((target / ".agents/conventions/csharp.md").exists())
            # Project-owned files survive, including a customized README and the workflows tree.
            self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "project readme\n")
            self.assertEqual(
                (target / ".github/workflows/ci.yml").read_text(encoding="utf-8"), "name: project ci\n"
            )
            self.assertNotEqual((target / "AGENTS.md").read_text(encoding="utf-8"), "project instructions\n")

            follow_up = subprocess.run(args + ["--dry-run"], capture_output=True, text=True, check=False)
            self.assertEqual(follow_up.returncode, 0, follow_up.stderr)
            self.assertNotIn("would overwrite", follow_up.stdout)
            self.assertNotIn("would create", follow_up.stdout)
            self.assertNotIn("would remove", follow_up.stdout)

    def test_every_template_has_valid_metadata_and_a_body(self):
        for asset in sync.load_manifest(PACK_ROOT).assets:
            if asset.asset_type == "template":
                body = sync.template_body(PACK_ROOT / "files" / asset.path)
                self.assertTrue(body.strip(), asset.path)
                self.assertNotIn(sync.TEMPLATE_METADATA_START, body)
                self.assertNotIn(sync.TEMPLATE_METADATA_END, body)

    def test_issue_forms_scaffold_verbatim_without_markdown_provenance(self):
        manifest = sync.load_manifest(PACK_ROOT)
        for suffix in (
            "bug-report.template.yml",
            "feature-request.template.yml",
            "tech-debt.template.yml",
            "chore.template.yml",
        ):
            asset = next(a for a in manifest.assets if a.path.endswith(suffix))
            with self.subTest(form=suffix), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                action = sync.scaffold_asset(PACK_ROOT, target, asset, dry_run=False)
                content = (target / asset.scaffold_target).read_text(encoding="utf-8")
                self.assertEqual(action.action, "scaffold")
                self.assertEqual(content, sync.template_body(PACK_ROOT / "files" / asset.path))
                self.assertNotIn("<!--", content)

    def test_scaffolded_issue_templates_use_canonical_type_labels(self):
        manifest = sync.load_manifest(PACK_ROOT)
        bug_asset = next(
            asset for asset in manifest.assets if asset.path.endswith("bug-report.template.yml")
        )
        feature_asset = next(
            asset for asset in manifest.assets if asset.path.endswith("feature-request.template.yml")
        )
        bug_rendered = sync.render_scaffold(PACK_ROOT, bug_asset)
        feature_rendered = sync.render_scaffold(PACK_ROOT, feature_asset)
        self.assertIn('labels: ["type: bug"]', bug_rendered)
        self.assertIn('labels: ["type: feature"]', feature_rendered)
        for suffix, label in (("tech-debt.template.yml", "type: tech-debt"), ("chore.template.yml", "type: chore")):
            asset = next(a for a in manifest.assets if a.path.endswith(suffix))
            self.assertIn(f'labels: ["{label}"]', sync.render_scaffold(PACK_ROOT, asset))
        self.assertNotIn("labels: bug", bug_rendered)
        self.assertNotIn("labels: enhancement", feature_rendered)

    def test_no_distributed_file_references_repo_seed_only_tooling_paths(self):
        forbidden = ("pack/github-labels.json", "scripts/repo-seed.py")
        files_root = PACK_ROOT / "files"
        for path in files_root.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            content = path.read_text(encoding="utf-8")
            for needle in forbidden:
                with self.subTest(path=path.relative_to(PACK_ROOT), needle=needle):
                    self.assertNotIn(needle, content)

    def test_manifest_github_scaffolds_are_issue_forms_and_pr_template(self):
        github_scaffolds = {
            asset.scaffold_target
            for asset in sync.load_manifest(PACK_ROOT).assets
            if asset.scaffold_group == "github"
        }
        self.assertEqual(
            github_scaffolds,
            {
                ".github/ISSUE_TEMPLATE/bug_report.yml",
                ".github/ISSUE_TEMPLATE/feature_request.yml",
                ".github/ISSUE_TEMPLATE/tech_debt.yml",
                ".github/ISSUE_TEMPLATE/chore.yml",
                ".github/ISSUE_TEMPLATE/config.yml",
                ".github/pull_request_template.md",
            },
        )

    @staticmethod
    def _form_fields(content):
        """Map each form element's label to whether it is required (stdlib-only parse)."""
        fields = {}
        for chunk in re.split(r"^  - type: ", content, flags=re.MULTILINE)[1:]:
            label = re.search(r"^      label: (.+)$", chunk, re.MULTILINE)
            if label:
                fields[label.group(1).strip()] = "      required: true" in chunk
        return fields

    def test_issue_forms_require_the_minimum_contract_and_nothing_more(self):
        implementation_fields = {
            "Summary": True,
            "Goal": True,
            "Suggested approach": False,
            "Done when": True,
        }
        expected = {
            "bug-report.template.yml": {
                "Summary": True,
                "Steps to Reproduce": True,
                "Expected Behavior": True,
                "Actual Behavior": True,
                "Environment": True,
                "Additional Context": False,
            },
            "feature-request.template.yml": implementation_fields,
            "tech-debt.template.yml": implementation_fields,
            "chore.template.yml": implementation_fields,
        }
        manifest = sync.load_manifest(PACK_ROOT)
        for suffix, fields in expected.items():
            asset = next(a for a in manifest.assets if a.path.endswith(suffix))
            rendered = sync.render_scaffold(PACK_ROOT, asset)
            with self.subTest(form=suffix):
                self.assertEqual(self._form_fields(rendered), fields)
                self.assertNotIn("title:", rendered)
                self.assertNotIn("assignees:", rendered)
                self.assertNotIn("[BUG]", rendered)
                self.assertNotRegex(rendered, r"(?i)priority")
                self.assertNotIn("repo-seed-template", rendered)
                self.assertNotIn("Scaffolded from", rendered)
            repo_form = REPOSITORY_ROOT / ".github/ISSUE_TEMPLATE" / asset.scaffold_target.rsplit("/", 1)[1]
            self.assertEqual(self._form_fields(repo_form.read_text(encoding="utf-8")), fields)

    def test_root_issue_chooser_has_one_issue_form_per_type(self):
        issue_root = REPOSITORY_ROOT / ".github/ISSUE_TEMPLATE"
        self.assertEqual(
            sorted(path.name for path in issue_root.iterdir()),
            ["bug_report.yml", "chore.yml", "config.yml", "feature_request.yml", "tech_debt.yml"],
        )
        for name, label in (
            ("bug_report.yml", "type: bug"),
            ("feature_request.yml", "type: feature"),
            ("tech_debt.yml", "type: tech-debt"),
            ("chore.yml", "type: chore"),
        ):
            content = (issue_root / name).read_text(encoding="utf-8")
            self.assertRegex(content, r"(?m)^name: .+$", name)
            self.assertRegex(content, r"(?m)^description: .+$", name)
            self.assertIn(f'labels: ["{label}"]', content, name)
            self.assertRegex(content, r"(?m)^body:$", name)
        self.assertEqual(
            (issue_root / "config.yml").read_text(encoding="utf-8").strip(),
            "blank_issues_enabled: false",
        )


class ConventionSelectionTests(unittest.TestCase):
    def test_fresh_install_selects_no_conventions_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app")
            manifest = sync.load_manifest(PACK_ROOT)
            for name in sync.known_conventions(manifest):
                self.assertFalse((target / f".agents/conventions/{name}.md").exists(), name)
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["schema_version"], 2)
            self.assertEqual(state["conventions"], [])

    def test_selected_conventions_are_installed_and_persisted(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))
            self.assertTrue((target / ".agents/conventions/csharp.md").is_file())
            self.assertFalse((target / ".agents/conventions/python.md").exists())
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["conventions"], ["csharp"])

    def test_each_convention_is_independently_selectable_under_every_profile(self):
        manifest = sync.load_manifest(PACK_ROOT)
        conventions = sorted(sync.known_conventions(manifest))
        for profile in manifest.profiles:
            for name in conventions:
                with self.subTest(profile=profile, convention=name), tempfile.TemporaryDirectory() as temp:
                    target = Path(temp)
                    sync.synchronize(PACK_ROOT, target, profile, conventions=frozenset({name}))
                    installed = sorted(path.stem for path in (target / ".agents/conventions").glob("*.md"))
                    self.assertEqual(installed, [name])
                    state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
                    self.assertEqual(state["conventions"], [name])

    def test_multiple_conventions_can_be_selected_together(self):
        manifest = sync.load_manifest(PACK_ROOT)
        conventions = frozenset(sync.known_conventions(manifest))
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=conventions)
            installed = {path.stem for path in (target / ".agents/conventions").glob("*.md")}
            self.assertEqual(installed, set(conventions))
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["conventions"], sorted(conventions))

    def test_conventions_available_even_under_the_minimal_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"python"}))
            self.assertTrue((target / ".agents/conventions/python.md").is_file())

    def test_omitted_conventions_reuse_the_recorded_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp", "shell"}))
            sync.synchronize(PACK_ROOT, target, "app")
            self.assertTrue((target / ".agents/conventions/csharp.md").is_file())
            self.assertTrue((target / ".agents/conventions/shell.md").is_file())

    def test_changing_conventions_prunes_unchanged_but_preserves_modified_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp", "python"}))
            (target / ".agents/conventions/python.md").write_text("local customization\n", encoding="utf-8")

            actions = sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))

            self.assertTrue((target / ".agents/conventions/csharp.md").is_file())
            self.assertTrue((target / ".agents/conventions/python.md").is_file())
            self.assertEqual(
                (target / ".agents/conventions/python.md").read_text(encoding="utf-8"),
                "local customization\n",
            )
            self.assertTrue(
                any(
                    action.action == "preserve" and action.path == ".agents/conventions/python.md"
                    for action in actions
                )
            )
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertIn(".agents/conventions/python.md", state["tombstones"])

    def test_switching_conventions_removes_unchanged_unselected_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp", "python"}))
            actions = sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))
            self.assertFalse((target / ".agents/conventions/python.md").exists())
            self.assertTrue(
                any(
                    action.action == "remove" and action.path == ".agents/conventions/python.md"
                    for action in actions
                )
            )

    def test_custom_conventions_are_project_owned(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"python"}))
            custom = target / ".agents/custom"
            self.assertFalse(custom.exists())
            custom.mkdir()
            rules = custom / "database.md"
            content = b"Project-specific database rules.\n"
            rules.write_bytes(content)
            (target / ".agents/project.md").write_text(
                "For database work, read .agents/custom/database.md.\n", encoding="utf-8",
            )

            sync.synchronize(PACK_ROOT, target, "minimal")
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"csharp"}))

            self.assertEqual(rules.read_bytes(), content)
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertNotIn(".agents/custom/database.md", state["managed_files"])
            self.assertNotIn(".agents/custom/database.md", state["tombstones"])
            report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertTrue(any(line.endswith("no drift detected") for line in report))

    def test_unknown_convention_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with self.assertRaisesRegex(ValueError, "Unknown convention"):
                sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"not-a-convention"}))
            self.assertEqual(list(target.iterdir()), [])

    def test_pre_5_0_state_is_rejected_with_the_last_converting_release_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / ".repo-seed-state.json").write_text(json.dumps(schema_1_state()), encoding="utf-8")
            before = (target / ".repo-seed-state.json").read_bytes()

            for conventions in (None, frozenset({"csharp"})):
                with self.subTest(conventions=conventions):
                    with self.assertRaisesRegex(ValueError, re.escape("releases/tag/v5.13.2")):
                        sync.synchronize(PACK_ROOT, target, "app", conventions=conventions)
            with self.assertRaisesRegex(ValueError, "pre-5.0"):
                sync.audit_target(PACK_ROOT, target, "app")

            self.assertEqual((target / ".repo-seed-state.json").read_bytes(), before)
            self.assertEqual(list(target.iterdir()), [target / ".repo-seed-state.json"])

    def test_audit_reports_unused_managed_convention(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp", "python"}))

            report = sync.audit_target(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))

            self.assertTrue(
                any("unused managed convention: .agents/conventions/python.md" in line for line in report)
            )
            self.assertIn("conventions: csharp", report)
            self.assertTrue((target / ".agents/conventions/python.md").is_file())

    def test_state_parsing_succeeds_when_a_recorded_convention_is_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            old_tool = target / ".agents/conventions/old-tool.md"
            old_tool.parent.mkdir(parents=True, exist_ok=True)
            old_tool.write_text("old tool convention content\n", encoding="utf-8")
            state = schema_2_state(
                conventions=["csharp", "old-tool"],
                managed_files={".agents/conventions/old-tool.md": sync.managed_file_hash(old_tool)},
            )
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            manifest = sync.load_manifest(PACK_ROOT)
            parsed = sync.read_managed_state(target, manifest)

            self.assertEqual(parsed.conventions, frozenset({"csharp", "old-tool"}))

    def test_sync_without_conventions_fails_clearly_when_a_recorded_convention_is_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            old_tool = target / ".agents/conventions/old-tool.md"
            old_tool.parent.mkdir(parents=True, exist_ok=True)
            old_tool.write_text("old tool convention content\n", encoding="utf-8")
            state = schema_2_state(
                conventions=["csharp", "old-tool"],
                managed_files={".agents/conventions/old-tool.md": sync.managed_file_hash(old_tool)},
            )
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")
            before = (target / ".repo-seed-state.json").read_bytes()

            with self.assertRaisesRegex(ValueError, "no longer available"):
                sync.synchronize(PACK_ROOT, target, "app")

            self.assertEqual((target / ".repo-seed-state.json").read_bytes(), before)
            self.assertFalse((target / "AGENTS.md").exists())
            self.assertEqual(old_tool.read_text(encoding="utf-8"), "old tool convention content\n")

    def test_sync_with_explicit_conventions_resolves_a_removed_convention(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            old_tool = target / ".agents/conventions/old-tool.md"
            old_tool.parent.mkdir(parents=True, exist_ok=True)
            old_tool.write_text("old tool convention content\n", encoding="utf-8")
            state = schema_2_state(
                conventions=["csharp", "old-tool"],
                managed_files={".agents/conventions/old-tool.md": sync.managed_file_hash(old_tool)},
            )
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            actions = sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))

            self.assertTrue((target / ".agents/conventions/csharp.md").is_file())
            new_state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(new_state["conventions"], ["csharp"])

            # The removed convention's managed file is no longer a manifest
            # asset at all. It sits in a pack-owned tree and still matches its
            # recorded hash, so the generic retirement path removes it, with no
            # convention-specific migration logic.
            self.assertFalse(old_tool.exists())
            self.assertNotIn(".agents/conventions/old-tool.md", new_state["tombstones"])
            self.assertTrue(
                any(
                    action.action == "remove"
                    and action.path == ".agents/conventions/old-tool.md"
                    for action in actions
                )
            )

    def test_audit_does_not_crash_on_a_removed_recorded_convention(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            state = schema_2_state(conventions=["csharp", "old-tool"])
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "app")

            self.assertTrue(any("recorded convention unavailable: old-tool" in line for line in report))
            self.assertIn("conventions: unresolved (recorded convention no longer available)", report)
            self.assertFalse(any(line == "conventions: none selected" for line in report))
            self.assertTrue(any("finding(s) reported above" in line for line in report))

    def test_audit_with_explicit_conventions_resolves_the_removed_convention_finding(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            state = schema_2_state(conventions=["csharp", "old-tool"])
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))

            self.assertFalse(any("recorded convention unavailable" in line for line in report))
            self.assertIn("conventions: csharp", report)

    def test_cli_conventions_flag_is_persisted_and_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            first = subprocess.run(
                [
                    sys.executable,
                    str(SYNC_SCRIPT),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--profile",
                    "app",
                    "--conventions",
                    "csharp,shell",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue((target / ".agents/conventions/csharp.md").is_file())
            self.assertTrue((target / ".agents/conventions/shell.md").is_file())
            self.assertFalse((target / ".agents/conventions/python.md").exists())

            repeat = subprocess.run(
                [
                    sys.executable,
                    str(SYNC_SCRIPT),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(repeat.returncode, 0, repeat.stderr)

    def test_cli_rejects_an_unknown_convention_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            result = subprocess.run(
                [
                    sys.executable,
                    str(SYNC_SCRIPT),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--profile",
                    "app",
                    "--conventions",
                    "not-a-convention",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Unknown convention", result.stderr)
            self.assertEqual(list(target.iterdir()), [])

    def test_cli_reports_the_pre_5_0_error_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / ".repo-seed-state.json").write_text(json.dumps(schema_1_state()), encoding="utf-8")
            before = (target / ".repo-seed-state.json").read_bytes()

            result = subprocess.run(
                [
                    sys.executable,
                    str(SYNC_SCRIPT),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--profile",
                    "app",
                ],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("pre-5.0 repo-seed state", result.stderr)
            self.assertIn("releases/tag/v5.13.2", result.stderr)
            self.assertEqual((target / ".repo-seed-state.json").read_bytes(), before)


class SyncBehaviorTests(unittest.TestCase):
    def cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SYNC_SCRIPT), "--source", str(PACK_ROOT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_non_utf8_managed_file_stops_the_sync_before_any_write(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "AGENTS.md").write_bytes(b"caf\xe9 not utf-8")
            result = self.cli("--target", str(target), "--profile", "minimal")
            self.assertEqual(result.returncode, 2)
            self.assertIn("not valid UTF-8", result.stderr)
            self.assertEqual((target / "AGENTS.md").read_bytes(), b"caf\xe9 not utf-8")
            self.assertFalse((target / ".repo-seed-state.json").exists())
            self.assertFalse((target / "scripts/sync-docs.py").exists())

    def test_overwrite_without_baseline_shows_a_diff_and_a_note(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "AGENTS.md").write_text("my own rules\n", encoding="utf-8")
            dry = self.cli("--target", str(target), "--profile", "minimal", "--dry-run", "--diff")
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("no recorded baseline", dry.stdout)
            self.assertIn("+my own rules", dry.stdout)
            self.assertIn("NOTE:", dry.stdout)
            self.assertEqual((target / "AGENTS.md").read_text(encoding="utf-8"), "my own rules\n")
            real = self.cli("--target", str(target), "--profile", "minimal")
            self.assertIn("NOTE:", real.stdout)
            self.assertIn("without a recorded baseline", real.stdout)

    def test_audit_reports_non_utf8_managed_file_as_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            (target / "AGENTS.md").write_bytes(b"\xff\xfe bad")
            result = self.cli("--target", str(target), "--audit")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("drift: AGENTS.md is not valid UTF-8", result.stdout)

    def test_audit_reports_the_direction_of_version_drift(self):
        major, minor, patch = (int(part) for part in PACK_VERSION.split("."))
        cases = {
            "older": (f"{major}.{minor - 1}.{patch}" if minor else f"{major - 1}.0.0", "behind"),
            "older numerically, later as text": ("5.9.0", "behind"),
            "newer": (f"{major}.{minor}.{patch + 1}", "ahead of"),
            "newer numerically, earlier as text": (f"{major}.{minor + 100}.0", "ahead of"),
            "same": (PACK_VERSION, None),
        }
        for name, (recorded, direction) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                sync.synchronize(PACK_ROOT, target, "minimal")
                state_path = target / ".repo-seed-state.json"
                state = json.loads(state_path.read_text(encoding="utf-8"))
                state["pack_version"] = recorded
                state_path.write_text(json.dumps(state), encoding="utf-8")
                before = state_path.read_bytes()
                result = self.cli("--target", str(target), "--audit")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(state_path.read_bytes(), before)
                self.assertIn(f"pack version (target): {recorded}", result.stdout)
                drift = [line for line in result.stdout.splitlines() if "target pack version" in line]
                if direction is None:
                    self.assertEqual(drift, [])
                    self.assertIn("no drift detected", result.stdout)
                else:
                    self.assertEqual(drift, [f"drift: target pack version is {direction} the source pack"])

    def test_sync_notes_a_downgrade_and_nothing_else(self):
        major, minor, patch = (int(part) for part in PACK_VERSION.split("."))
        newer = f"{major}.{minor}.{patch + 1}"
        cases = {"newer": (newer, True), "same": (PACK_VERSION, False), "older": ("5.9.0", False)}
        for name, (recorded, is_downgrade) in cases.items():
            for extra, effect in ((("--dry-run",), "would downgrade"), ((), "downgraded")):
                for profile in ((), ("--profile", "minimal")):
                    with self.subTest(name, extra=extra, profile=profile), tempfile.TemporaryDirectory() as temp:
                        target = Path(temp)
                        sync.synchronize(PACK_ROOT, target, "minimal")
                        state_path = target / ".repo-seed-state.json"
                        state = json.loads(state_path.read_text(encoding="utf-8"))
                        state["pack_version"] = recorded
                        state_path.write_text(json.dumps(state), encoding="utf-8")
                        result = self.cli("--target", str(target), *profile, *extra)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        notes = [line for line in result.stdout.splitlines() if line.startswith("NOTE:")]
                        if is_downgrade:
                            self.assertEqual(len(notes), 1)
                            for text in (PACK_VERSION, recorded, effect):
                                self.assertIn(text, notes[0])
                        else:
                            self.assertEqual(notes, [])

    def test_sync_notes_a_claude_file_that_hides_agents_md(self):
        cases = {
            "own rules": ({"CLAUDE.md": "project rules\n"}, "CLAUDE.md"),
            "own rules in .claude": ({".claude/CLAUDE.md": "project rules\n"}, ".claude/CLAUDE.md"),
            "wrapper": ({"CLAUDE.md": "<!-- wrapper -->\n@AGENTS.md\n"}, None),
            "wrapper in .claude": ({".claude/CLAUDE.md": "@../AGENTS.md\n"}, None),
            "one of two imports": ({"CLAUDE.md": "project rules\n", ".claude/CLAUDE.md": "@../AGENTS.md\n"}, None),
            "no file": ({}, None),
        }
        for name, (files, reported) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                for path, content in files.items():
                    (Path(temp) / path).parent.mkdir(exist_ok=True)
                    (Path(temp) / path).write_text(content, encoding="utf-8")
                for extra in (("--dry-run",), ()):
                    result = self.cli("--target", temp, "--profile", "minimal", *extra)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    notes = [line for line in result.stdout.splitlines() if "does not import AGENTS.md" in line]
                    self.assertEqual([note.split()[1] for note in notes], [reported] if reported else [])

    def test_first_sync_has_no_downgrade_note(self):
        with tempfile.TemporaryDirectory() as temp:
            result = self.cli("--target", temp, "--profile", "minimal")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("downgrade", result.stdout)

    def test_state_that_is_not_an_object_or_too_deep_is_rejected_cleanly(self):
        for content in ("[1, 2]", "[" * 100000):
            with self.subTest(content[:5]), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                (target / ".repo-seed-state.json").write_text(content, encoding="utf-8")
                result = self.cli("--target", str(target), "--profile", "minimal", "--dry-run")
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)

    def test_sync_installs_identical_claude_skills_and_audit_flags_their_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app")
            authored = sorted((target / ".agents/skills").rglob("*"))
            self.assertTrue(any(p.is_file() for p in authored))
            for path in authored:
                if path.is_file():
                    mirror = target / ".claude/skills" / path.relative_to(target / ".agents/skills")
                    self.assertEqual(mirror.read_bytes(), path.read_bytes())
            (target / ".claude/skills/rs-repository-bootstrap/SKILL.md").write_text("edited\n", encoding="utf-8")
            result = self.cli("--target", str(target), "--audit")
            self.assertIn("drift: .claude/skills/rs-repository-bootstrap/SKILL.md differs", result.stdout)
            self.cli("--target", str(target))
            self.assertEqual(
                (target / ".claude/skills/rs-repository-bootstrap/SKILL.md").read_bytes(),
                (target / ".agents/skills/rs-repository-bootstrap/SKILL.md").read_bytes(),
            )

    def test_discovery_requires_the_sync_script(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp) / "pack"
            shutil.copytree(PACK_ROOT, pack)
            (pack / "files" / "scripts" / "sync-docs.py").unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                sync.load_manifest(pack)

    def test_matching_managed_files_are_unchanged_without_rewriting(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            agents = target / "AGENTS.md"
            guideline = target / ".agents/guidelines/git.md"
            state_path = target / ".repo-seed-state.json"
            marker_time = 1_600_000_000_000_000_000
            os.utime(agents, ns=(marker_time, marker_time))
            os.utime(state_path, ns=(marker_time, marker_time))
            guideline.write_text(guideline.read_text(encoding="utf-8"), encoding="utf-8", newline="\r\n")
            guideline_bytes = guideline.read_bytes()

            actions = sync.synchronize(PACK_ROOT, target, "minimal")
            managed = [
                action
                for action in actions
                if action.path in {asset.path for asset in sync.assets_for_profile(sync.load_manifest(PACK_ROOT), "minimal")}
            ]
            self.assertTrue(managed)
            self.assertEqual({action.action for action in managed}, {"unchanged"})
            self.assertTrue(
                any(
                    action.action == "unchanged" and action.path == ".repo-seed-state.json"
                    for action in actions
                )
            )
            self.assertEqual(agents.stat().st_mtime_ns, marker_time)
            self.assertEqual(state_path.stat().st_mtime_ns, marker_time)
            self.assertEqual(guideline.read_bytes(), guideline_bytes)

            dry_run_actions = sync.synchronize(PACK_ROOT, target, "minimal", dry_run=True)
            self.assertEqual(
                {
                    action.action
                    for action in dry_run_actions
                    if action.path in {managed_action.path for managed_action in managed}
                },
                {"unchanged"},
            )
            self.assertEqual(agents.stat().st_mtime_ns, marker_time)
            self.assertEqual(state_path.stat().st_mtime_ns, marker_time)

    def test_different_managed_files_and_templates_are_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "docs/templates").mkdir(parents=True)
            (target / "AGENTS.md").write_text("local edit\n", encoding="utf-8")
            (target / "docs/templates/readme.template.md").write_text("local template edit\n", encoding="utf-8")
            sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertEqual((target / "AGENTS.md").read_bytes(), (PACK_ROOT / "files/AGENTS.md").read_bytes())
            self.assertEqual(
                (target / "docs/templates/readme.template.md").read_bytes(),
                (PACK_ROOT / "files/docs/templates/readme.template.md").read_bytes(),
            )
            self.assertFalse((target / "README.md").exists())
            self.assertFalse((target / "LICENSE").exists())

    def test_first_sync_keeps_an_existing_claude_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for profile in sync.load_manifest(PACK_ROOT).profiles:
                target = root / profile
                target.mkdir()
                (target / "CLAUDE.md").write_text("project rules\n", encoding="utf-8")
                sync.synchronize(PACK_ROOT, target, profile)
                self.assertEqual((target / "CLAUDE.md").read_text(encoding="utf-8"), "project rules\n", profile)

    def test_retired_claude_wrapper_is_kept_and_reported_until_deleted(self):
        content = b"<!-- wrapper -->\n@AGENTS.md\n"
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            (target / "CLAUDE.md").write_bytes(content)
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["pack_version"] = "8.0.3"
            state["managed_files"]["CLAUDE.md"] = sync.managed_file_hash(target / "CLAUDE.md")
            state_path.write_text(json.dumps(state), encoding="utf-8")

            sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertEqual((target / "CLAUDE.md").read_bytes(), content)
            self.assertTrue(any("CLAUDE.md" in line for line in sync.audit_target(PACK_ROOT, target, None)))

            (target / "CLAUDE.md").unlink()
            sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertEqual(sync.audit_target(PACK_ROOT, target, None)[-1], "no drift detected")

    def test_every_profile_transition_leaves_exact_managed_selection(self):
        manifest = sync.load_manifest(PACK_ROOT)
        for source_profile in manifest.profiles:
            for target_profile in manifest.profiles:
                with self.subTest(source=source_profile, target=target_profile):
                    with tempfile.TemporaryDirectory() as temp:
                        target = Path(temp)
                        unknown = target / "project-owned.txt"
                        unknown.write_text("keep\n", encoding="utf-8")
                        sync.synchronize(PACK_ROOT, target, source_profile)
                        sync.synchronize(PACK_ROOT, target, target_profile)

                        selected = {
                            asset.path
                            for asset in sync.assets_for_profile(manifest, target_profile)
                        }
                        for asset in manifest.assets:
                            self.assertEqual(
                                (target / asset.path).is_file(),
                                asset.path in selected,
                                f"{source_profile} -> {target_profile}: {asset.path}",
                            )
                        self.assertEqual(unknown.read_text(encoding="utf-8"), "keep\n")

    def test_profile_changes_preserve_existing_github_workflows(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            workflows = target / ".github/workflows"
            workflows.mkdir(parents=True)
            ci = workflows / "ci.yml"
            release = workflows / "release.yml"
            ci.write_text("name: Project CI\n", encoding="utf-8")
            release.write_text("name: Project release\n", encoding="utf-8")
            expected = {ci: ci.read_bytes(), release: release.read_bytes()}

            sync.synchronize(PACK_ROOT, target, "game", scaffold_github_templates=True)
            actions = sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)

            for path, content in expected.items():
                self.assertEqual(path.read_bytes(), content)
            self.assertFalse(any(action.path.startswith(".github/workflows/") for action in actions))

    def test_profile_reduction_removes_unchanged_stale_managed_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "game", conventions=frozenset({"unity"}))
            gdd = target / "docs/templates/gdd.template.md"
            self.assertTrue(gdd.is_file())
            actions = sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset())

            self.assertFalse(gdd.exists())
            self.assertFalse((target / ".agents/conventions/unity.md").exists())
            removed = {action.path for action in actions if action.action == "remove"}
            self.assertIn("docs/templates/gdd.template.md", removed)
            self.assertIn(".agents/conventions/unity.md", removed)
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["profile"], "minimal")
            self.assertEqual(state["tombstones"], {})

    def test_modified_stale_asset_remains_tombstoned_until_safe_to_remove(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "game")
            gdd = target / "docs/templates/gdd.template.md"
            original = (PACK_ROOT / "files/docs/templates/gdd.template.md").read_bytes()
            gdd.write_text("local changes\n", encoding="utf-8")

            actions = sync.synchronize(PACK_ROOT, target, "app")

            self.assertTrue(gdd.is_file())
            self.assertTrue(
                any(
                    action.action == "preserve" and action.path == "docs/templates/gdd.template.md"
                    for action in actions
                )
            )
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertIn("docs/templates/gdd.template.md", state["tombstones"])

            gdd.write_bytes(original)
            before_dry_run = state_path.read_bytes()
            actions = sync.synchronize(PACK_ROOT, target, "app", dry_run=True)
            self.assertTrue(gdd.is_file())
            self.assertEqual(state_path.read_bytes(), before_dry_run)
            self.assertTrue(
                any(
                    action.action == "remove" and action.path == "docs/templates/gdd.template.md"
                    for action in actions
                )
            )

            sync.synchronize(PACK_ROOT, target, "app")
            self.assertFalse(gdd.exists())
            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertNotIn("docs/templates/gdd.template.md", state["tombstones"])

    def test_state_bootstrap_without_a_state_file_never_infers_ownership(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "game")
            (target / ".repo-seed-state.json").unlink()
            unknown = target / "project-owned.txt"
            unknown.write_text("keep\n", encoding="utf-8")

            sync.synchronize(PACK_ROOT, target, "app")

            # No state file means no historical ownership knowledge: a
            # previously-synced asset no longer selected by the new profile
            # must be preserved rather than pruned, exactly like any other
            # unrecognized pre-existing file.
            self.assertTrue((target / "docs/templates/gdd.template.md").exists())
            self.assertEqual(unknown.read_text(encoding="utf-8"), "keep\n")

    def test_project_scaffolding_excludes_editorconfig(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app", scaffold_project_files=True)
            for relative in ("README.md", "CHANGELOG.md"):
                self.assertTrue((target / relative).is_file(), relative)
            self.assertFalse((target / ".editorconfig").exists())
            self.assertFalse((target / ".gitignore").exists())
            self.assertFalse((target / "docs/project").exists())
            readme = (target / "README.md").read_text(encoding="utf-8")
            self.assertIn("<!-- Scaffolded from: docs/templates/readme.template.md -->", readme)
            self.assertNotIn(sync.TEMPLATE_METADATA_START, readme)

    def test_scaffold_project_files_only_creates_the_baseline_readme_and_changelog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for profile in ("minimal", "library", "app", "game"):
                target = root / profile
                target.mkdir()
                sync.synchronize(PACK_ROOT, target, profile, scaffold_project_files=True)
                actual = {
                    path.relative_to(target).as_posix()
                    for path in target.rglob("*")
                    if path.is_file() and (path.name in {"README.md", "CHANGELOG.md"} or "docs/project" in path.as_posix())
                }
                self.assertEqual(actual, {"README.md", "CHANGELOG.md"}, profile)

    def test_on_demand_scaffold_creates_only_the_requested_optional_document(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            actions = sync.synchronize(PACK_ROOT, target, "app", scaffold_names=("architecture",))
            self.assertTrue((target / "docs/project/architecture.md").is_file())
            self.assertFalse((target / "docs/project/fsd.md").exists())
            self.assertFalse((target / "docs/project/user-guide.md").exists())
            self.assertFalse((target / "README.md").exists())
            content = (target / "docs/project/architecture.md").read_text(encoding="utf-8")
            self.assertIn("<!-- Scaffolded from: docs/templates/architecture.template.md -->", content)
            self.assertTrue(
                any(
                    action.action == "scaffold" and action.path == "docs/project/architecture.md"
                    for action in actions
                )
            )

    def test_on_demand_scaffold_can_combine_multiple_names_with_baseline_flags(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(
                PACK_ROOT,
                target,
                "app",
                scaffold_project_files=True,
                scaffold_names=("fsd", "user-guide"),
            )
            for relative in ("README.md", "CHANGELOG.md", "docs/project/fsd.md", "docs/project/user-guide.md"):
                self.assertTrue((target / relative).is_file(), relative)
            self.assertFalse((target / "docs/project/architecture.md").exists())

    def test_on_demand_scaffold_refuses_a_name_unavailable_for_the_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with self.assertRaisesRegex(ValueError, "Unknown or unavailable scaffold 'gdd'"):
                sync.synchronize(PACK_ROOT, target, "app", scaffold_names=("gdd",))
            self.assertEqual(list(target.iterdir()), [])

    def test_on_demand_scaffold_never_overwrites_a_project_owned_document(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            architecture = target / "docs/project/architecture.md"
            architecture.parent.mkdir(parents=True)
            architecture.write_text("# Existing project architecture\n", encoding="utf-8")

            actions = sync.synchronize(PACK_ROOT, target, "app", scaffold_names=("architecture",))

            self.assertEqual(architecture.read_text(encoding="utf-8"), "# Existing project architecture\n")
            self.assertTrue(
                any(
                    action.action == "skip" and action.path == "docs/project/architecture.md"
                    for action in actions
                )
            )

    def test_app_to_game_prunes_references_but_preserves_live_docs(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(
                PACK_ROOT,
                target,
                "app",
                scaffold_project_files=True,
                scaffold_names=("architecture", "user-guide", "fsd"),
            )
            project_tsd = target / "docs/project/tsd.md"
            project_tsd.parent.mkdir(parents=True, exist_ok=True)
            project_tsd.write_text("# Existing project TSD\n", encoding="utf-8")
            live_documents = (
                "docs/project/architecture.md",
                "docs/project/user-guide.md",
                "docs/project/fsd.md",
                "docs/project/tsd.md",
            )
            for path in live_documents:
                self.assertTrue((target / path).is_file())

            sync.synchronize(PACK_ROOT, target, "game")

            for path in (
                "docs/templates/user-guide.template.md",
                "docs/templates/fsd.template.md",
            ):
                self.assertFalse((target / path).exists())
            for path in (
                "docs/templates/architecture.template.md",
                "docs/templates/tsd.template.md",
            ):
                self.assertTrue((target / path).is_file())
            for path in live_documents:
                self.assertTrue((target / path).is_file())

    def test_existing_project_owned_files_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            existing = {
                "README.md": "project readme\n",
                ".editorconfig": "root = false\n",
                ".gitignore": "project-specific-output/\n",
                ".github/ISSUE_TEMPLATE/bug_report.yml": "project bug form\n",
                "docs/project/features.md": "project capability index\n",
                "docs/project/tsd.md": "existing project technical document\n",
            }
            for relative, content in existing.items():
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            actions = sync.synchronize(
                PACK_ROOT,
                target,
                "app",
                scaffold_project_files=True,
                scaffold_github_templates=True,
                scaffold_editorconfig=True,
            )
            for relative, content in existing.items():
                self.assertEqual((target / relative).read_text(encoding="utf-8"), content)
            self.assertFalse(any(action.path == ".gitignore" for action in actions))

            repeat = sync.synchronize(
                PACK_ROOT,
                target,
                "app",
                scaffold_project_files=True,
                scaffold_github_templates=True,
                scaffold_editorconfig=True,
            )
            self.assertFalse(any(action.path == ".gitignore" for action in repeat))

    def test_customized_issue_forms_and_legacy_markdown_templates_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            issue_root = target / ".github/ISSUE_TEMPLATE"
            issue_root.mkdir(parents=True)
            (issue_root / "bug_report.yml").write_text("name: Our bug form\n", encoding="utf-8")
            (issue_root / "feature_request.md").write_text("our legacy template\n", encoding="utf-8")
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)
            self.assertEqual((issue_root / "bug_report.yml").read_text(encoding="utf-8"), "name: Our bug form\n")
            self.assertEqual((issue_root / "feature_request.md").read_text(encoding="utf-8"), "our legacy template\n")
            self.assertTrue((issue_root / "feature_request.yml").is_file())

    def test_github_scaffolding_is_explicit_and_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            issue_root = target / ".github/ISSUE_TEMPLATE"
            self.assertFalse(issue_root.exists())
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)
            for name in ("bug_report.yml", "feature_request.yml", "tech_debt.yml", "chore.yml", "config.yml"):
                self.assertTrue((issue_root / name).is_file(), name)
            self.assertEqual(
                (issue_root / "config.yml").read_text(encoding="utf-8").strip(),
                "blank_issues_enabled: false",
            )

    def test_drift_workflow_scaffold_is_opt_in_pinned_to_the_pack_and_never_overwritten(self):
        workflow = ".github/workflows/repo-seed-audit.yml"
        for profile in ("minimal", "library", "app", "game"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                sync.synchronize(PACK_ROOT, target, profile, scaffold_github_templates=True, scaffold_project_files=True)
                self.assertFalse((target / workflow).exists(), "created without the flag")

                preview = sync.synchronize(PACK_ROOT, target, profile, scaffold_workflows=True, dry_run=True)
                self.assertTrue(any(a.path == workflow and a.action == "scaffold" for a in preview))
                self.assertFalse((target / workflow).exists(), "dry run wrote the file")

                sync.synchronize(PACK_ROOT, target, profile, scaffold_workflows=True)
                content = (target / workflow).read_text(encoding="utf-8")
                self.assertIn(
                    f"uses: Trawis/repo-seed/.github/workflows/audit.yml@v{PACK_VERSION}\n", content
                )
                self.assertNotIn("__PACK_VERSION__", content)
                self.assertNotIn("repo-seed-template", content)
                self.assertRegex(content, r"(?m)^      contents: read$")
                self.assertRegex(content, r"(?m)^      issues: write$")

                (target / workflow).write_text("name: mine\n", encoding="utf-8")
                again = sync.synchronize(PACK_ROOT, target, profile, scaffold_workflows=True)
                self.assertEqual((target / workflow).read_text(encoding="utf-8"), "name: mine\n")
                self.assertTrue(any(a.path == workflow and a.action == "skip" for a in again))

    def test_independent_workflow_scaffolds_are_opt_in_and_preserve_existing_callers(self):
        names = {"repo-seed-sync.yml", "repo-seed-audit.yml"}
        cases = (
            (["--scaffold-sync-workflow"], {"repo-seed-sync.yml"}),
            (["--scaffold-audit-workflow"], {"repo-seed-audit.yml"}),
            (["--scaffold-sync-workflow", "--scaffold-audit-workflow"], names),
            (["--scaffold-workflows"], names),
        )
        for flags, expected in cases:
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                workflows = target / ".github/workflows"
                sync.synchronize(PACK_ROOT, target, "minimal")
                command = ["--source", str(PACK_ROOT), "--target", temp, *flags]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(sync.main([*command, "--dry-run"]), 0)
                self.assertFalse(workflows.exists())
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(sync.main(command), 0)
                self.assertEqual({path.name for path in workflows.iterdir()}, expected)
                for name in expected:
                    (workflows / name).write_text("name: mine\n", encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(sync.main([*command, "--scaffold-workflows"]), 0)
                self.assertEqual({path.name for path in workflows.iterdir()}, names)
                for name in expected:
                    self.assertEqual((workflows / name).read_text(encoding="utf-8"), "name: mine\n")

    def test_workflows_tree_is_still_never_managed_when_the_scaffold_is_requested(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            workflows = target / ".github/workflows"
            workflows.mkdir(parents=True)
            (workflows / "ci.yml").write_text("name: project ci\n", encoding="utf-8")
            actions = sync.synchronize(PACK_ROOT, target, "minimal", scaffold_workflows=True)
            touched = {a.path for a in actions if a.path.startswith(".github/workflows/")}
            self.assertEqual(
                touched, {".github/workflows/repo-seed-audit.yml", ".github/workflows/repo-seed-sync.yml"}
            )
            self.assertEqual((workflows / "ci.yml").read_text(encoding="utf-8"), "name: project ci\n")

    def test_preflight_rejects_directory_managed_target_before_copying(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            agents = target / "AGENTS.md"
            agents.write_text("preserve me\n", encoding="utf-8")
            (target / "scripts/sync-docs.py").mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "not a file"):
                sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertEqual(agents.read_text(encoding="utf-8"), "preserve me\n")
            self.assertEqual(list((target / "scripts/sync-docs.py").iterdir()), [])

    def test_preflight_rejects_parent_file_before_copying(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            agents = target / "AGENTS.md"
            agents.write_text("preserve me\n", encoding="utf-8")
            (target / "scripts").write_text("not a directory\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "parent is not a directory"):
                sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertEqual(agents.read_text(encoding="utf-8"), "preserve me\n")

    def test_conflicting_output_paths_are_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pack = root / "pack"
            shutil.copytree(PACK_ROOT, pack)
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for asset in manifest["assets"]:
                if asset.get("scaffold_target") == "README.md":
                    asset["scaffold_target"] = "AGENTS.md/README.md"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            target = root / "target"
            target.mkdir()

            with self.assertRaises(ValueError):
                sync.synchronize(pack, target, "minimal", scaffold_project_files=True)

            self.assertEqual(list(target.iterdir()), [])

    def test_invalid_source_is_rejected_before_target_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pack = root / "pack"
            shutil.copytree(PACK_ROOT, pack)
            (pack / "files/.agents/guidelines/git.md").write_bytes(b"\xff")
            target = root / "target"
            target.mkdir()
            existing = target / "AGENTS.md"
            existing.write_bytes(b"before\n")

            with self.assertRaises(UnicodeDecodeError):
                sync.synchronize(pack, target, "minimal")

            self.assertEqual(existing.read_bytes(), b"before\n")
            self.assertEqual(list(target.iterdir()), [existing])

    def test_staging_failure_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            existing = target / "AGENTS.md"
            existing.write_bytes(b"before\n")

            def fail_copy(source, destination):
                Path(destination).write_bytes(b"incomplete")
                raise OSError("injected staging failure")

            with mock.patch.object(sync.shutil, "copy2", side_effect=fail_copy):
                with self.assertRaises(OSError) as caught:
                    sync.synchronize(PACK_ROOT, target, "minimal")

            self.assertIn("AGENTS.md", str(caught.exception))
            self.assertEqual(existing.read_bytes(), b"before\n")
            self.assertEqual(list(target.iterdir()), [existing])

    def test_replacement_failure_reports_completed_and_unconfirmed_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            script = target / "scripts/sync-docs.py"
            script.parent.mkdir()
            script.write_bytes(b"before\n")
            original_replace = Path.replace

            def fail_replace(source, destination):
                if Path(destination) == script:
                    raise OSError("injected replacement failure")
                return original_replace(source, destination)

            with mock.patch.object(Path, "replace", new=fail_replace):
                with self.assertRaises(OSError) as caught:
                    sync.synchronize(PACK_ROOT, target, "minimal")

            message = str(caught.exception)
            completed, pending = message.split("Planned changes not confirmed:", 1)
            self.assertIn("copy AGENTS.md", completed)
            self.assertIn("copy scripts/sync-docs.py", pending)
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertEqual(script.read_bytes(), b"before\n")
            self.assertFalse((target / ".repo-seed-state.json").exists())
            self.assertFalse(list(target.rglob(".repo-seed-staging-*")))

    def test_keyboard_interrupt_reports_recovery_and_propagates(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            existing = target / "AGENTS.md"
            existing.write_bytes(b"before\n")
            stderr = io.StringIO()

            def interrupted_copy(source, destination):
                Path(destination).write_bytes(b"incomplete")
                raise KeyboardInterrupt

            with mock.patch.object(sync.shutil, "copy2", side_effect=interrupted_copy):
                with contextlib.redirect_stderr(stderr):
                    with self.assertRaises(KeyboardInterrupt):
                        sync.synchronize(PACK_ROOT, target, "minimal")

            self.assertIn("copy AGENTS.md", stderr.getvalue())
            self.assertEqual(existing.read_bytes(), b"before\n")
            self.assertFalse(list(target.rglob(".repo-seed-staging-*")))

    def test_prune_failure_reports_completed_removals(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"csharp", "python"}))
            first = target / ".agents/conventions/csharp.md"
            second = target / ".agents/conventions/python.md"
            state = target / ".repo-seed-state.json"
            before = state.read_bytes()
            original_unlink = Path.unlink

            def fail_unlink(path, *args, **kwargs):
                if path == second:
                    raise OSError("injected removal failure")
                return original_unlink(path, *args, **kwargs)

            with mock.patch.object(Path, "unlink", new=fail_unlink):
                with self.assertRaises(OSError) as caught:
                    sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset())

            completed, pending = str(caught.exception).split("Planned changes not confirmed:", 1)
            self.assertIn("remove .agents/conventions/csharp.md", completed)
            self.assertIn("remove .agents/conventions/python.md", pending)
            self.assertFalse(first.exists())
            self.assertTrue(second.is_file())
            self.assertEqual(state.read_bytes(), before)

    def test_state_replacement_failure_preserves_previous_state_and_allows_reviewed_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"python"}))
            state = target / ".repo-seed-state.json"
            before = state.read_bytes()
            original_replace = Path.replace

            def fail_replace(source, destination):
                if Path(destination) == state:
                    raise OSError("injected state replacement failure")
                return original_replace(source, destination)

            with mock.patch.object(Path, "replace", new=fail_replace):
                with self.assertRaises(OSError) as caught:
                    sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"csharp"}))

            message = str(caught.exception)
            completed, pending = message.split("Planned changes not confirmed:", 1)
            self.assertIn("remove .agents/conventions/python.md", completed)
            self.assertIn("copy .agents/conventions/csharp.md", completed)
            self.assertIn("state .repo-seed-state.json", pending)
            self.assertEqual(state.read_bytes(), before)
            self.assertFalse(list(target.rglob(".repo-seed-staging-*")))
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"csharp"}), dry_run=True)
            sync.synchronize(PACK_ROOT, target, "minimal", conventions=frozenset({"csharp"}))
            self.assertEqual(json.loads(state.read_text(encoding="utf-8"))["conventions"], ["csharp"])

    def test_dry_run_validates_but_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            actions = sync.synchronize(
                PACK_ROOT,
                target,
                "app",
                conventions=frozenset({"csharp"}),
                scaffold_project_files=True,
                scaffold_github_templates=True,
                scaffold_editorconfig=True,
                scaffold_names=("architecture",),
                dry_run=True,
            )
            self.assertTrue(actions)
            self.assertEqual(list(target.iterdir()), [])

    def test_editorconfig_scaffolding_is_explicit(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_editorconfig=True)
            content = (target / ".editorconfig").read_text(encoding="utf-8")
            self.assertIn("root = true", content)
            self.assertNotIn(sync.TEMPLATE_METADATA_START, content)

    def test_invalid_managed_state_fails_before_copying(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / ".repo-seed-state.json").write_text("{invalid", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "not valid JSON"):
                sync.synchronize(PACK_ROOT, target, "minimal")

            self.assertFalse((target / "AGENTS.md").exists())

    def test_state_path_not_in_the_current_manifest_is_preserved_not_rejected(self):
        # A state-recorded path does not need to exist in the current manifest:
        # a future pack may remove a managed asset entirely, and the state file
        # alone is sufficient historical ownership evidence. Reading such state
        # must succeed, and the historical file must never be auto-deleted
        # merely because its hash matches.
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            historical = target / "src/important.py"
            historical.parent.mkdir(parents=True)
            historical.write_text("important = True\n", encoding="utf-8")
            state = {
                "schema_version": 2,
                "pack_version": "5.0.0",
                "profile": "minimal",
                "conventions": [],
                "managed_files": {
                    "src/important.py": sync.managed_file_hash(historical),
                },
                "tombstones": {},
            }
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            actions = sync.synchronize(PACK_ROOT, target, "minimal")

            self.assertEqual(historical.read_text(encoding="utf-8"), "important = True\n")
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue(
                any(
                    action.action == "preserve"
                    and action.path == "src/important.py"
                    and "no longer in the manifest" in action.detail
                    for action in actions
                )
            )
            new_state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertIn("src/important.py", new_state["tombstones"])

            # Once the user manually removes the historical file, the tombstone
            # naturally drops on the next sync.
            historical.unlink()
            sync.synchronize(PACK_ROOT, target, "minimal")
            final_state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertNotIn("src/important.py", final_state["tombstones"])

    def test_a_future_manifest_that_removes_a_managed_asset_removes_its_unchanged_historical_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            future_pack = root / "future-pack"
            target.mkdir()
            shutil.copytree(PACK_ROOT / "files", future_pack / "files")
            for package_file in sync.load_manifest(PACK_ROOT).package_files:
                shutil.copy2(PACK_ROOT / package_file, future_pack / package_file)

            sync.synchronize(PACK_ROOT, target, "app", conventions=frozenset({"csharp"}))
            state_path = target / ".repo-seed-state.json"
            self.assertIn(".agents/guidelines/ci-cd.md", json.loads(state_path.read_text(encoding="utf-8"))["managed_files"])

            manifest_raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
            manifest_raw["assets"] = [
                asset for asset in manifest_raw["assets"] if asset["path"] != ".agents/guidelines/ci-cd.md"
            ]
            (future_pack / "manifest.json").write_text(json.dumps(manifest_raw), encoding="utf-8")
            (future_pack / "files/.agents/guidelines/ci-cd.md").unlink()

            actions = sync.synchronize(future_pack, target, "app", conventions=frozenset({"csharp"}))

            # The state remains readable, sync proceeds normally, and the removed
            # asset's unchanged historical file is deleted.
            self.assertFalse((target / ".agents/guidelines/ci-cd.md").exists())
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue(
                any(
                    action.action == "remove" and action.path == ".agents/guidelines/ci-cd.md"
                    for action in actions
                )
            )
            new_state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertNotIn(".agents/guidelines/ci-cd.md", new_state["tombstones"])
            self.assertNotIn(".agents/guidelines/ci-cd.md", new_state["managed_files"])

    def test_fresh_sync_with_no_state_never_infers_ownership_of_a_matching_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            source = PACK_ROOT / "files/.agents/conventions/unity.md"
            preexisting = target / ".agents/conventions/unity.md"
            preexisting.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, preexisting)

            sync.synchronize(PACK_ROOT, target, "app")

            # No .repo-seed-state.json existed, so repo-seed has no historical
            # ownership knowledge: it must not infer ownership of an unselected
            # pre-existing file merely because its bytes match a pack asset.
            self.assertTrue(preexisting.is_file())
            self.assertEqual(preexisting.read_bytes(), source.read_bytes())

    def test_copied_script_updates_from_an_explicit_pack(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            result = subprocess.run(
                [
                    sys.executable,
                    str(target / "scripts/sync-docs.py"),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--profile",
                    "minimal",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Sync complete.", result.stdout)

    def test_copied_script_reports_version_from_managed_state(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            result = subprocess.run(
                [
                    sys.executable,
                    str(target / "scripts/sync-docs.py"),
                    "--target",
                    str(target),
                    "--version",
                ],
                cwd=target,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), f"sync-docs.py {PACK_VERSION}")

    def test_copied_script_without_a_pack_requests_source(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            result = subprocess.run(
                [sys.executable, str(target / "scripts/sync-docs.py"), "--target", str(target)],
                cwd=target,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("pass --source", result.stderr)

    def test_audit_reports_no_drift_for_a_fresh_sync(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            project_guidance = target / ".agents/project.md"
            project_guidance.parent.mkdir(parents=True, exist_ok=True)
            project_guidance.write_text("# Project\n", encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "minimal")

            self.assertTrue(any(line.endswith("no drift detected") for line in report))
            self.assertIn("profile: minimal", report)

    def test_audit_reports_a_managed_symlink_even_when_content_matches(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            managed = target / "AGENTS.md"
            copy = target / "agents-copy.md"
            managed.rename(copy)
            try:
                managed.symlink_to(copy)
            except OSError as ex:
                self.skipTest(f"Symbolic links are unavailable: {ex}")

            report = sync.audit_target(PACK_ROOT, target, "minimal")

            self.assertTrue(any(line.startswith("drift:") and "symbolic link" in line for line in report))
            self.assertFalse(any(line.endswith("no drift detected") for line in report))
            self.assertTrue(managed.is_symlink())

    def test_audit_reports_an_existing_tombstone_as_a_finding(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "game")
            gdd = target / "docs/templates/gdd.template.md"
            gdd.write_text("local changes\n", encoding="utf-8")
            sync.synchronize(PACK_ROOT, target, "app")
            self.assertTrue(gdd.is_file())
            state_before = (target / ".repo-seed-state.json").read_bytes()

            report = sync.audit_target(PACK_ROOT, target, "app")

            self.assertIn(
                "tombstone: docs/templates/gdd.template.md (preserved stale managed content requires review)",
                report,
            )
            self.assertFalse(any(line.endswith("no drift detected") for line in report))
            self.assertTrue(any("finding(s) reported above" in line for line in report))
            # Audit is read-only: it never touches state, even when it finds
            # something to report.
            self.assertEqual((target / ".repo-seed-state.json").read_bytes(), state_before)

    def test_audit_reports_a_tombstone_that_resolves_outside_the_repository_and_keeps_going(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.mkdir()
            sync.synchronize(PACK_ROOT, target, "app")
            outside = root / "outside.txt"
            outside.write_text("not part of the repository\n", encoding="utf-8")
            link = target / "docs/old.md"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are not available")
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["tombstones"] = {"docs/old.md": "a" * 64}
            state_path.write_text(json.dumps(state), encoding="utf-8")
            state_before = state_path.read_bytes()

            report = sync.audit_target(PACK_ROOT, target, "app")

            self.assertIn("tombstone: docs/old.md (resolves outside the repository; review manually)", report)
            self.assertTrue(any("finding(s) reported above" in line for line in report))
            self.assertEqual(state_path.read_bytes(), state_before)

    def test_audit_reports_a_tombstoned_dangling_symbolic_link(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "app")
            link = target / "docs/old.md"
            try:
                link.symlink_to("missing-destination.md")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are not available")
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["tombstones"] = {"docs/old.md": "a" * 64}
            state_path.write_text(json.dumps(state), encoding="utf-8")
            state_before = state_path.read_bytes()

            report = sync.audit_target(PACK_ROOT, target, "app")

            self.assertIn("tombstone: docs/old.md (preserved stale managed content requires review)", report)
            self.assertFalse(any(line.endswith("no drift detected") for line in report))
            self.assertTrue(link.is_symlink())
            self.assertEqual(state_path.read_bytes(), state_before)

    def test_audit_reports_a_historical_managed_path_not_yet_tombstoned(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            historical = target / "docs/templates/old-asset.md"
            historical.parent.mkdir(parents=True, exist_ok=True)
            historical.write_text("retired content\n", encoding="utf-8")
            state = schema_2_state(
                profile="app",
                managed_files={"docs/templates/old-asset.md": sync.managed_file_hash(historical)},
            )
            (target / ".repo-seed-state.json").write_text(json.dumps(state), encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "app")

            matching = [
                line
                for line in report
                if line.startswith("tombstone:") and "docs/templates/old-asset.md" in line
            ]
            self.assertEqual(len(matching), 1)

    def test_audit_becomes_clean_after_a_tombstoned_file_is_removed_and_synced(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "game")
            gdd = target / "docs/templates/gdd.template.md"
            gdd.write_text("local changes\n", encoding="utf-8")
            sync.synchronize(PACK_ROOT, target, "app")
            self.assertTrue(any(line.startswith("tombstone:") for line in sync.audit_target(PACK_ROOT, target, "app")))

            gdd.unlink()
            sync.synchronize(PACK_ROOT, target, "app")

            report = sync.audit_target(PACK_ROOT, target, "app")
            self.assertFalse(any(line.startswith("tombstone:") for line in report))
            self.assertTrue(any(line.endswith("no drift detected") for line in report))

    def test_audit_reports_missing_guidance_drift_and_legacy_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)
            bug_form = target / ".github/ISSUE_TEMPLATE/bug_report.yml"
            bug_form.write_text(
                bug_form.read_text(encoding="utf-8").replace('labels: ["type: bug"]', 'labels: ["bug"]'),
                encoding="utf-8",
            )
            (target / "AGENTS.md").write_text("local edit\n", encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "minimal")

            self.assertTrue(any(line == "info: .agents/project.md not present" for line in report))
            self.assertFalse(any(line.startswith("missing: .agents/project.md") for line in report))
            self.assertTrue(any(line.startswith("drift: AGENTS.md") for line in report))
            self.assertTrue(any("legacy label" in line and "bug_report.yml" in line for line in report))

    def test_audit_flags_legacy_labels_in_forms_and_markdown_templates_but_not_canonical_ones(self):
        legacy = {
            "inline_form.yml": 'name: A\nlabels: ["bug"]\nbody: []\n',
            "bare_form.yml": "name: B\nlabels: enhancement\nbody: []\n",
            "list_form.yaml": 'name: C\nlabels: [ "type: feature", \'enhancement\' ]\nbody: []\n',
            "block_form.yml": 'name: D\nlabels:\n  - "type: bug"\n  - bug  # old\nbody: []\n',
            "old_template.md": "---\nname: E\nabout: x\nlabels: bug\n---\n\nBody\n",
            "retired_idea.yml": 'name: K\nlabels: ["type: idea"]\nbody: []\n',
            "retired_decision.yml": "name: L\nlabels:\n  - 'type: decision'\nbody: []\n",
        }
        clean = {
            "canonical_form.yml": 'name: F\nlabels: ["type: bug"]\nbody: []\n',
            "canonical_block.yml": "name: G\nlabels:\n  - 'type: feature'\nbody: []\n",
            "canonical_template.md": '---\nname: H\nlabels: ["type: bug"]\n---\n',
            "config.yml": "blank_issues_enabled: false\n",
            # `labels` below the top level, or outside Markdown front matter, is not a template label.
            "nested.yml": "name: I\nbody:\n  - type: dropdown\n    attributes:\n      labels: bug\n",
            "body_text.md": "---\nname: J\n---\n\nlabels: bug\n",
            "notes.txt": "labels: bug\n",
        }
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            directory = target / ".github/ISSUE_TEMPLATE"
            directory.mkdir(parents=True)
            for name, text in {**legacy, **clean}.items():
                (directory / name).write_text(text, encoding="utf-8")

            report = sync.audit_target(PACK_ROOT, target, "minimal")

            flagged = {
                line.split(" uses ")[0].rsplit("/", 1)[1]
                for line in report
                if line.startswith("legacy label:")
            }
            self.assertEqual(flagged, set(legacy))
            self.assertIn(
                "legacy label: .github/ISSUE_TEMPLATE/bare_form.yml uses 'enhancement' "
                "instead of a canonical type: label",
                report,
            )
            self.assertFalse(any(line.endswith("no drift detected") for line in report))

    def test_audit_is_clean_for_the_scaffolded_issue_forms_and_survives_unreadable_templates(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_github_templates=True)
            report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("legacy label:") for line in report))
            self.assertTrue(any(line.endswith("no drift detected") for line in report))

            directory = target / ".github/ISSUE_TEMPLATE"
            (directory / "binary.yml").write_bytes(b"\xff\xfe\x00labels: bug\n")
            outside = target / "outside.yml"
            outside.write_text("labels: bug\n", encoding="utf-8")
            try:
                (directory / "link.yml").symlink_to(outside)
            except OSError:
                pass
            (directory / "subdir.yml").mkdir()

            report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("legacy label:") for line in report))

    def test_audit_without_an_issue_template_directory_reports_no_legacy_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("legacy label:") for line in report))

    def test_audit_missing_project_md_is_informational_and_allows_no_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertFalse((target / ".agents/project.md").exists())

            report = sync.audit_target(PACK_ROOT, target, "minimal")

            self.assertIn("info: .agents/project.md not present", report)
            self.assertTrue(any(line.endswith("no drift detected") for line in report))
            self.assertFalse(any(line.startswith(("drift:", "missing:")) for line in report))

    def test_audit_scaffold_status_distinguishes_current_customized_and_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            manifest = sync.load_manifest(PACK_ROOT)
            readme_asset = next(a for a in manifest.assets if a.path.endswith("readme.template.md"))
            source_body = sync.template_body(PACK_ROOT / "files" / readme_asset.path)

            # Verified current scaffold: exactly what the sync path would produce.
            sync.synchronize(PACK_ROOT, target, "minimal", scaffold_project_files=True)
            current_report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("outdated scaffold:") for line in current_report))
            self.assertFalse(any(line.startswith("info:") and "README.md" in line for line in current_report))

            # Locally customized scaffold (provenance present but content has since
            # changed) must never be reported as "outdated"; at most informational.
            readme = target / readme_asset.scaffold_target
            readme.write_text(
                sync.add_source_marker(source_body, readme_asset.path) + "\nSome locally added section.\n",
                encoding="utf-8",
            )
            customized_report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("outdated scaffold:") for line in customized_report))
            self.assertTrue(
                any(
                    line.startswith("info:") and "README.md" in line and "customized" in line
                    for line in customized_report
                )
            )
            self.assertFalse(any("README.md" in line for line in customized_report if line.startswith("drift:")))

            # Fully customized/hand-written scaffold with no repo-seed markers at all:
            # no provenance to evaluate, so no warning of any kind.
            readme.write_text("# Our own readme\n", encoding="utf-8")
            no_provenance_report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any("README.md" in line for line in no_provenance_report))

            # Invalid/mismatched provenance: source marker points at the wrong template.
            other_asset = next(a for a in manifest.assets if a.path.endswith("changelog.template.md"))
            mismatched = sync.add_source_marker(source_body, other_asset.path)
            readme.write_text(mismatched, encoding="utf-8")
            mismatched_report = sync.audit_target(PACK_ROOT, target, "minimal")
            self.assertFalse(any(line.startswith("outdated scaffold:") for line in mismatched_report))

    def test_audit_without_a_recorded_profile_reports_and_does_not_write(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            report = sync.audit_target(PACK_ROOT, target, None)
            self.assertTrue(any("no recorded or requested profile" in line for line in report))
            self.assertEqual(list(target.iterdir()), [])

    def test_cli_audit_reports_without_writing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sync.synchronize(PACK_ROOT, target, "minimal")
            before = sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file())

            result = subprocess.run(
                [
                    sys.executable,
                    str(SYNC_SCRIPT),
                    "--source",
                    str(PACK_ROOT),
                    "--target",
                    str(target),
                    "--audit",
                ],
                capture_output=True,
                text=True,
                check=False,
            )

            after = sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file())
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("profile: minimal", result.stdout)
            self.assertEqual(before, after)


class BundleAndCliTests(unittest.TestCase):
    def test_first_sync_requires_an_explicit_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            result = subprocess.run(
                [sys.executable, str(SYNC_SCRIPT), "--target", str(target), "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("No reusable project profile is recorded", result.stderr)
            self.assertEqual(list(target.iterdir()), [])

    def test_later_sync_reuses_the_recorded_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            first = subprocess.run(
                [sys.executable, str(SYNC_SCRIPT), "--target", str(target), "--profile", "library"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(first.returncode, 0, first.stderr)

            repeat = subprocess.run(
                [sys.executable, str(SYNC_SCRIPT), "--target", str(target), "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(repeat.returncode, 0, repeat.stderr)
            self.assertIn("profile        library", repeat.stdout)

    def test_universal_archive_contains_exact_manifest_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            archive = tooling.build_archive(REPOSITORY_ROOT, output)
            self.assertEqual(archive.name, f"repo-seed-pack-{PACK_VERSION}.zip")
            self.assertEqual(list(output.glob("*.zip")), [archive])
            raw = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
            expected = {"pack/manifest.json"} | {
                f"pack/{package_file}" for package_file in raw["package_files"]
            } | {
                f"pack/files/{asset['path']}" for asset in raw["assets"]
            }
            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual(set(bundle.namelist()), expected)
                self.assertIn("pack/README.md", bundle.namelist())
                self.assertIn("pack/LICENSE", bundle.namelist())
                self.assertNotIn("README.md", bundle.namelist())
                self.assertNotIn("pack-manifest.json", bundle.namelist())
                self.assertNotIn("scripts/repo-seed.py", bundle.namelist())

    def test_extracted_archive_auto_discovers_source_and_syncs_every_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            archive = tooling.build_archive(REPOSITORY_ROOT, temp_root)
            extract_root = temp_root / "extracted"
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(extract_root)
            script = extract_root / "pack/files/scripts/sync-docs.py"
            for profile in ("minimal", "library", "app", "game"):
                target = temp_root / f"target-{profile}"
                target.mkdir()
                command = [
                    sys.executable,
                    str(script),
                    "--target",
                    str(target),
                    "--profile",
                    profile,
                    "--scaffold-project-files",
                    "--scaffold-github-templates",
                    "--scaffold-editorconfig",
                ]
                result = subprocess.run(
                    command,
                    cwd=extract_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, f"{profile}: {result.stderr}")
                self.assertTrue((target / "AGENTS.md").is_file())
                self.assertTrue((target / "scripts/sync-docs.py").is_file())
                core_skills = {
                    "rs-code-review",
                    "rs-project-review",
                    "rs-repository-audit",
                    "rs-repository-bootstrap",
                    "rs-repository-upgrade",
                    "rs-issue-authoring",
                    "rs-issue-implementation",
                }
                extended_skills = {"rs-technical-design", "rs-documentation-bootstrap"}
                expected_skills = core_skills
                if profile != "minimal":
                    expected_skills |= extended_skills
                for root in (".agents/skills", ".claude/skills"):
                    actual_skills = {
                        path.parent.name
                        for path in (target / root).glob("*/SKILL.md")
                    }
                    self.assertEqual(actual_skills, expected_skills, f"{profile}: {root}")
                self.assertTrue((target / ".editorconfig").is_file())
                self.assertTrue((target / ".github/ISSUE_TEMPLATE/feature_request.yml").is_file())
                self.assertIn(
                    "<!-- Scaffolded from: docs/templates/readme.template.md -->",
                    (target / "README.md").read_text(encoding="utf-8"),
                )
                self.assertFalse((target / "LICENSE").exists())

    def test_release_builder_rejects_source_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pack = root / "pack"
            source = pack / "files/linked.md"
            source.parent.mkdir(parents=True)
            outside = root / "outside.md"
            outside.write_text("private\n", encoding="utf-8")
            try:
                source.symlink_to(outside)
            except OSError as ex:
                self.skipTest(f"Symbolic links are unavailable: {ex}")
            with self.assertRaisesRegex(ValueError, "symbolic link|outside"):
                tooling.contained_file(pack / "files", "linked.md", "Release source")

    def test_release_builder_rejects_invalid_templates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pack = root / "pack"
            source = pack / "files/docs/templates/readme.template.md"
            source.parent.mkdir(parents=True)
            source.write_text("# Missing metadata\n", encoding="utf-8")
            manifest = {
                "schema_version": 3,
                "pack_version": PACK_VERSION,
                "state_file": ".repo-seed-state.json",
                "profiles": ["minimal"],
                "assets": [
                    {
                        "path": "docs/templates/readme.template.md",
                        "type": "template",
                        "profiles": ["minimal"],
                        "scaffold_group": "project",
                        "scaffold_target": "README.md",
                    }
                ],
            }
            (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "metadata markers"):
                tooling.build_archive(root, root / "dist")

    def test_release_builder_rejects_missing_package_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pack = root / "pack"
            managed = pack / "files/AGENTS.md"
            managed.parent.mkdir(parents=True)
            managed.write_text("# Managed\n", encoding="utf-8")
            manifest = {
                "schema_version": 3,
                "pack_version": PACK_VERSION,
                "state_file": ".repo-seed-state.json",
                "profiles": ["minimal"],
                "package_files": ["README.md"],
                "assets": [
                    {"path": "AGENTS.md", "type": "managed", "profiles": ["minimal"]}
                ],
            }
            (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Package file does not exist"):
                tooling.build_archive(root, root / "dist")

    def test_cli_help_has_only_the_small_interface(self):
        result = subprocess.run(
            [sys.executable, str(SYNC_SCRIPT), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in (
            "--source",
            "--target",
            "--profile",
            "--conventions",
            "--scaffold-project-files",
            "--scaffold-github-templates",
            "--scaffold-editorconfig",
            "--scaffold",
            "--dry-run",
            "--audit",
        ):
            self.assertIn(option, result.stdout)
        for removed in ("--branch-name", "--base-branch", "--exclude", "--skip-editorconfig"):
            self.assertNotIn(removed, result.stdout)

    def test_conventions_help_names_only_supported_ids(self):
        help_text = next(action.help for action in sync.build_parser()._actions if action.dest == "conventions")
        listed = {
            item.strip()
            for id_list in re.findall(r"[a-z]+(?:,\s*[a-z]+)+", help_text)
            for item in id_list.split(",")
        }
        self.assertTrue(listed)
        self.assertLessEqual(listed, sync.known_conventions(sync.load_manifest(PACK_ROOT)))

    def test_repository_text_files_are_utf8(self):
        extensions = {".md", ".py", ".json", ".yml", ".yaml", ".template"}
        for path in REPOSITORY_ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or path.suffix not in extensions:
                continue
            with self.subTest(path=path):
                path.read_text(encoding="utf-8")

    def test_repository_markdown_links_resolve(self):
        link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
        for path in REPOSITORY_ROOT.rglob("*.md"):
            if ".git" in path.parts or "templates" in path.parts:
                continue
            content = path.read_text(encoding="utf-8")
            for raw_target in link_pattern.findall(content):
                if "://" in raw_target or raw_target.startswith("#"):
                    continue
                relative = raw_target.split("#", 1)[0]
                with self.subTest(path=path, target=relative):
                    self.assertTrue((path.parent / relative).resolve().exists())


class GitHubLabelToolTests(unittest.TestCase):
    def test_catalog_matches_issues_guidance(self):
        catalog = tooling.load_catalog(GITHUB_LABELS_CATALOG)
        names = {label["name"] for label in catalog}
        self.assertEqual(
            names,
            {
                "type: bug",
                "type: feature",
                "type: tech-debt",
                "type: chore",
            },
        )
        guidance = (PACK_ROOT / "files/.agents/guidelines/issues.md").read_text(encoding="utf-8")
        for name in names:
            self.assertIn(name, guidance)

    def test_catalog_rejects_duplicate_or_incomplete_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "labels.json"
            path.write_text(
                json.dumps({"labels": [{"name": "type: bug", "description": "x"}, {"name": "type: bug", "description": "y"}]}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                tooling.load_catalog(path)

            path.write_text(json.dumps({"labels": [{"name": "type: bug"}]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "description"):
                tooling.load_catalog(path)

    def test_main_reports_a_failed_apply_mutation_without_a_traceback(self):
        hosted = subprocess.CompletedProcess(["gh"], 0, stdout="[]", stderr="")
        failed = subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="HTTP 403")
        stderr = io.StringIO()
        with mock.patch.object(shutil, "which", return_value="gh"), mock.patch.object(
            subprocess, "run", side_effect=[hosted, failed]
        ), contextlib.redirect_stderr(stderr):
            result = tooling.main(["labels", "--apply", "--catalog", str(GITHUB_LABELS_CATALOG)])
        self.assertEqual(result, 2)
        self.assertIn("error: gh label create failed for", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_retired_priority_labels_are_reported_without_a_replacement(self):
        catalog = tooling.load_catalog(GITHUB_LABELS_CATALOG)
        hosted = [
            {"name": entry["name"], "description": entry["description"], "color": entry["color"]}
            for entry in catalog
        ] + [
            {"name": "priority: high", "description": "x", "color": "ffffff"},
            {"name": "critical", "description": "x", "color": "ffffff"},
        ]
        findings = tooling.audit(catalog, hosted)
        self.assertEqual(
            findings,
            [
                "legacy label: 'critical' is still hosted (retired, no replacement)",
                "legacy label: 'priority: high' is still hosted (retired, no replacement)",
            ],
        )
        self.assertFalse(any(entry["name"].startswith("priority:") for entry in catalog))

    def test_audit_reports_missing_drift_and_legacy_labels(self):
        catalog = [
            {"name": "type: bug", "description": "Existing behavior is incorrect.", "color": "d73a4a"},
            {"name": "type: feature", "description": "New capability.", "color": "0e8a16"},
        ]
        hosted = [
            {"name": "type: bug", "description": "wrong description", "color": "d73a4a"},
            {"name": "bug", "description": "legacy", "color": "ffffff"},
            {"name": "component: cli", "description": "project-specific", "color": "ffffff"},
        ]

        findings = tooling.audit(catalog, hosted)

        self.assertTrue(any(finding == "missing: type: feature" for finding in findings))
        self.assertTrue(any("drift: type: bug" in finding for finding in findings))
        self.assertTrue(any("legacy label: 'bug'" in finding for finding in findings))
        self.assertFalse(any("component: cli" in finding for finding in findings))

    def test_label_names_match_case_insensitively_and_apply_renames_to_the_catalog_spelling(self):
        catalog = [{"name": "type: bug", "description": "d", "color": "d73a4a"}]
        hosted = [{"name": "Type: Bug", "description": "d", "color": "d73a4a"}]
        self.assertEqual(tooling.audit(catalog, hosted), ["drift: type: bug differs from the canonical catalog"])
        done = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(tooling.subprocess, "run", return_value=done) as run:
            report = tooling.apply_catalog("gh", "o/r", catalog, hosted)
        self.assertEqual(report, ["updated: type: bug"])
        self.assertEqual(
            run.call_args.args[0],
            ["gh", "label", "edit", "Type: Bug", "--description", "d", "--name", "type: bug", "--color", "d73a4a", "--repo", "o/r"],
        )

    def test_check_exits_1_on_drift_and_0_when_clean(self):
        catalog = tooling.load_catalog(GITHUB_LABELS_CATALOG)
        for hosted, expected, output in (
            (catalog, 0, "no drift detected"),
            (catalog[1:], 1, "missing: " + catalog[0]["name"]),
        ):
            with self.subTest(expected=expected):
                out = io.StringIO()
                with mock.patch.object(tooling, "require_gh", return_value="gh"), mock.patch.object(
                    tooling, "fetch_hosted_labels", return_value=hosted
                ), contextlib.redirect_stdout(out):
                    code = tooling.main(["labels", "--check", "--catalog", str(GITHUB_LABELS_CATALOG)])
                self.assertEqual(code, expected)
                self.assertIn(output, out.getvalue())

    def test_a_possibly_truncated_label_list_is_refused(self):
        listing = json.dumps([{"name": f"l{i}", "description": "", "color": "ffffff"} for i in range(tooling.LABEL_LIST_LIMIT)])
        done = subprocess.CompletedProcess([], 0, listing, "")
        with mock.patch.object(tooling.subprocess, "run", return_value=done):
            with self.assertRaisesRegex(RuntimeError, "may be truncated"):
                tooling.fetch_hosted_labels("gh", None)

    def test_apply_creates_missing_updates_drifted_and_never_deletes(self):
        catalog = [
            {"name": "type: bug", "description": "Existing behavior is incorrect.", "color": "d73a4a"},
            {"name": "type: feature", "description": "New capability.", "color": "0e8a16"},
        ]
        hosted = [
            {"name": "type: bug", "description": "stale description", "color": "d73a4a"},
            {"name": "component: cli", "description": "project-specific", "color": "ffffff"},
            {"name": "enhancement", "description": "legacy", "color": "ffffff"},
        ]

        with mock.patch.object(tooling, "create_label") as create, mock.patch.object(
            tooling, "update_label"
        ) as update:
            report = tooling.apply_catalog("gh", None, catalog, hosted)

        create.assert_called_once_with("gh", None, catalog[1])
        update.assert_called_once_with("gh", None, catalog[0], "type: bug")
        self.assertTrue(any("created: type: feature" in line for line in report))
        self.assertTrue(any("updated: type: bug" in line for line in report))
        self.assertTrue(any("legacy label present, not removed: 'enhancement'" in line for line in report))
        self.assertFalse(any("component: cli" in line for line in report))

    def test_main_reports_a_clear_error_without_the_github_cli(self):
        with mock.patch.object(shutil, "which", return_value=None):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                result = tooling.main(["labels", "--check", "--catalog", str(GITHUB_LABELS_CATALOG)])
        self.assertEqual(result, 2)
        self.assertIn("GitHub CLI", err.getvalue())

    def test_normal_sync_does_not_require_the_github_cli_or_network(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with mock.patch.object(shutil, "which", return_value=None):
                actions = sync.synchronize(PACK_ROOT, target, "minimal")
            self.assertTrue(any(action.action == "copy" for action in actions))
            self.assertTrue((target / "AGENTS.md").is_file())


class RepositoryUpgradeScenarioTests(unittest.TestCase):
    """Representative upgrades, run the way the repository-upgrade skill directs.

    The newer pack's own sync script runs with no --profile or --conventions
    (recorded selections are reused), first as --dry-run, then for real, then
    as a repeat --dry-run.
    """

    @staticmethod
    def newer_pack(
        root: Path,
        remove: tuple[str, ...] = (),
        edit: dict[str, str] | None = None,
        reprofile: dict[str, list[str]] | None = None,
    ) -> Path:
        pack = root / "newer-pack"
        shutil.copytree(PACK_ROOT, pack, ignore=shutil.ignore_patterns("__pycache__"))
        manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
        manifest["pack_version"] = "99.0.0"
        manifest["assets"] = [a for a in manifest["assets"] if a["path"] not in remove]
        for asset in manifest["assets"]:
            if asset["path"] in (reprofile or {}):
                asset["profiles"] = reprofile[asset["path"]]
        (pack / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        for path in remove:
            (pack / "files" / path).unlink()
        for path, text in (edit or {}).items():
            (pack / "files" / path).write_text(text, encoding="utf-8")
        return pack

    @staticmethod
    def run_sync(pack: Path, target: Path, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(pack / "files/scripts/sync-docs.py"), "--source", str(pack), "--target", str(target), *extra],
            capture_output=True,
            text=True,
            check=False,
        )

    @staticmethod
    def snapshot(target: Path) -> dict[Path, bytes]:
        return {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}

    def installed(self, root: Path, profile: str = "app", conventions: str = "python") -> Path:
        target = root / "target"
        target.mkdir()
        sync.synchronize(PACK_ROOT, target, profile, conventions=frozenset(conventions.split(",")))
        return target

    def test_current_schema_upgrade_to_the_same_pack_is_a_no_op(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            before = self.snapshot(target)

            dry_run = self.run_sync(PACK_ROOT, target, "--dry-run")
            applied = self.run_sync(PACK_ROOT, target)

            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertRegex(dry_run.stdout, r"Removals: 0\. Upgrades: 0\. Managed copies: 0\.")
            self.assertEqual(before, self.snapshot(target))

    def edited_target_and_newer_pack(self, root: Path) -> tuple[Path, Path]:
        """A synced target whose AGENTS.md has a local edit, and a pack that changes only git.md."""
        target = self.installed(root, profile="app", conventions="python")
        with (target / "AGENTS.md").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("local note that the pack does not have\n")
        newer = self.newer_pack(root, edit={".agents/guidelines/git.md": "newer git guidance\n"})
        return target, newer

    def test_dry_run_labels_overwrites_that_discard_local_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, newer = self.edited_target_and_newer_pack(root)
            before = self.snapshot(target)

            dry_run = self.run_sync(newer, target, "--dry-run")

            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn("AGENTS.md (would overwrite managed copy and discard local changes)", dry_run.stdout)
            self.assertIn(".agents/guidelines/git.md (would overwrite managed copy)", dry_run.stdout)
            self.assertNotIn("--- pack/", dry_run.stdout)
            self.assertEqual(before, self.snapshot(target))

    def test_diff_shows_only_the_discarded_local_changes_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, newer = self.edited_target_and_newer_pack(root)
            before = self.snapshot(target)

            result = self.run_sync(newer, target, "--diff")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Dry run complete.", result.stdout)
            self.assertIn("--- pack/AGENTS.md", result.stdout)
            self.assertIn("+++ local/AGENTS.md", result.stdout)
            self.assertIn("+local note that the pack does not have", result.stdout)
            self.assertNotIn("pack/.agents/guidelines/git.md", result.stdout)
            self.assertEqual(before, self.snapshot(target))

    def test_a_real_sync_reports_the_local_changes_it_discarded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, newer = self.edited_target_and_newer_pack(root)

            applied = self.run_sync(newer, target)

            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertIn("AGENTS.md (overwrote managed copy and discarded local changes)", applied.stdout)
            self.assertNotIn("local note", (target / "AGENTS.md").read_text(encoding="utf-8"))

    def test_changed_managed_content_upgrades_and_keeps_recorded_selections(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root, profile="app", conventions="python")
            newer = self.newer_pack(root, edit={".agents/guidelines/git.md": "newer git guidance\n"})
            project_file = target / "docs/project/notes.md"
            project_file.parent.mkdir(parents=True, exist_ok=True)
            project_file.write_text("project notes\n", encoding="utf-8")
            before = self.snapshot(target)

            dry_run = self.run_sync(newer, target, "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn(".agents/guidelines/git.md (would overwrite managed copy)", dry_run.stdout)
            self.assertEqual(before, self.snapshot(target))

            applied = self.run_sync(newer, target)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertEqual((target / ".agents/guidelines/git.md").read_text(encoding="utf-8"), "newer git guidance\n")
            self.assertEqual(project_file.read_text(encoding="utf-8"), "project notes\n")
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["pack_version"], "99.0.0")
            self.assertEqual(state["profile"], "app")
            self.assertEqual(state["conventions"], ["python"])

            repeat = self.run_sync(newer, target, "--dry-run")
            self.assertRegex(repeat.stdout, r"Removals: 0\. Upgrades: 0\. Managed copies: 0\.")
            audit = self.run_sync(newer, target, "--audit")
            self.assertIn("no drift detected", audit.stdout)

    def test_older_state_schema_is_refused_with_the_last_converting_release_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.mkdir()
            (target / ".repo-seed-state.json").write_text(json.dumps(schema_1_state(profile="library")), encoding="utf-8")
            before = self.snapshot(target)

            for extra in (("--dry-run",), ("--conventions", "python"), ("--audit",)):
                with self.subTest(args=extra):
                    refused = self.run_sync(PACK_ROOT, target, *extra)
                    self.assertEqual(refused.returncode, 2)
                    self.assertIn("releases/tag/v5.13.2", refused.stderr)
                    self.assertEqual(before, self.snapshot(target))

    def test_assets_the_newer_pack_no_longer_selects_follow_the_ownership_rules(self):
        deselected_unchanged = "docs/templates/tsd.template.md"
        deselected_modified = "docs/templates/architecture.template.md"
        dropped_from_manifest = "docs/templates/user-guide.template.md"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root, profile="app", conventions="python")
            (target / deselected_modified).write_text("local architecture template edits\n", encoding="utf-8")
            project_readme = target / "README.md"
            project_readme.write_text("project readme\n", encoding="utf-8")
            newer = self.newer_pack(
                root,
                remove=(dropped_from_manifest,),
                reprofile={deselected_unchanged: ["game"], deselected_modified: ["game"]},
            )

            dry_run = self.run_sync(newer, target, "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn(f"remove         {deselected_unchanged}", dry_run.stdout)
            self.assertIn(f"remove         {dropped_from_manifest}", dry_run.stdout)
            self.assertTrue((target / deselected_unchanged).is_file())
            self.assertTrue((target / dropped_from_manifest).is_file())

            applied = self.run_sync(newer, target)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertFalse((target / deselected_unchanged).exists())
            self.assertEqual(
                (target / deselected_modified).read_text(encoding="utf-8"), "local architecture template edits\n"
            )
            self.assertFalse((target / dropped_from_manifest).exists())
            self.assertEqual(project_readme.read_text(encoding="utf-8"), "project readme\n")
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertIn(deselected_modified, state["tombstones"])
            self.assertNotIn(dropped_from_manifest, state["tombstones"])
            self.assertNotIn(deselected_unchanged, state["tombstones"])
            self.assertEqual(state["profile"], "app")
            self.assertEqual(state["conventions"], ["python"])

            audit = self.run_sync(newer, target, "--audit")
            self.assertIn(f"tombstone: {deselected_modified}", audit.stdout)
            self.assertNotIn(f"tombstone: {dropped_from_manifest}", audit.stdout)

    @staticmethod
    def skill_paths(pack: Path, skill: str) -> tuple[str, ...]:
        manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
        prefix = f".agents/skills/{skill}/"
        return tuple(a["path"] for a in manifest["assets"] if a["path"].startswith(prefix))

    def test_v8_retires_general_engineering_skills_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["pack_version"] = "7.0.6"
            retired = (
                ".agents/skills/rs-bug-fix/SKILL.md",
                ".agents/skills/rs-code-simplification/SKILL.md",
                ".agents/skills/rs-code-simplification/NOTICE.md",
                ".agents/skills/rs-refactor/SKILL.md",
                ".agents/skills/rs-dependency-upgrade/SKILL.md",
                ".agents/skills/rs-test-driven-development/SKILL.md",
                ".agents/skills/rs-test-driven-development/NOTICE.md",
                ".agents/skills/rs-architecture-review/SKILL.md",
                ".agents/skills/rs-architecture-review/NOTICE.md",
            )
            retired_paths = {
                path.replace(".agents/skills/", f"{surface}/skills/", 1)
                for path in retired for surface in (".agents", ".claude")
            }
            for relative in retired_paths:
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("recorded v7 content\n", encoding="utf-8")
                state["managed_files"][relative] = sync.managed_file_hash(path)
            state_path.write_text(json.dumps(state), encoding="utf-8")

            edited = ".agents/skills/rs-bug-fix/SKILL.md"
            (target / edited).write_text("local edits\n", encoding="utf-8")
            custom = target / ".claude/skills/rs-code-simplification/local.md"
            custom.write_text("unrecorded project content\n", encoding="utf-8")
            before = self.snapshot(target)

            preview = self.run_sync(PACK_ROOT, target, "--dry-run")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertEqual(self.snapshot(target), before)
            applied = self.run_sync(PACK_ROOT, target)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            for relative in retired_paths - {edited}:
                self.assertFalse((target / relative).exists(), relative)
            self.assertEqual((target / edited).read_text(encoding="utf-8"), "local edits\n")
            self.assertEqual(custom.read_text(encoding="utf-8"), "unrecorded project content\n")
            updated = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(set(updated["tombstones"]), {edited})
            self.assertFalse(retired_paths.intersection(updated["managed_files"]))
            self.assertEqual(updated["profile"], "app")
            self.assertEqual(updated["conventions"], ["python"])
            self.assertEqual(updated["pack_version"], PACK_VERSION)
            for surface in (".agents", ".claude"):
                self.assertTrue((target / surface / "skills/rs-code-review/SKILL.md").is_file())

    def test_an_obsolete_skill_is_removed_from_both_agent_surfaces(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            custom = target / ".agents/skills/my-own/SKILL.md"
            custom.parent.mkdir(parents=True)
            custom.write_text("my own skill\n", encoding="utf-8")
            claude_custom = target / ".claude/skills/my-own/SKILL.md"
            claude_custom.parent.mkdir(parents=True)
            claude_custom.write_text("my own skill\n", encoding="utf-8")
            skill_files = self.skill_paths(PACK_ROOT, "rs-repository-bootstrap")
            self.assertTrue(skill_files)
            newer = self.newer_pack(root, remove=skill_files)

            dry_run = self.run_sync(newer, target, "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            before = self.snapshot(target)
            for path in skill_files:
                generated = ".claude/skills/" + path[len(".agents/skills/") :]
                self.assertIn(f"remove         {path}", dry_run.stdout)
                self.assertIn(f"remove         {generated}", dry_run.stdout)
                self.assertTrue((target / path).is_file())
                self.assertTrue((target / generated).is_file())
            self.assertEqual(before, self.snapshot(target))

            applied = self.run_sync(newer, target)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            for path in skill_files:
                self.assertFalse((target / path).exists())
                self.assertFalse((target / (".claude/skills/" + path[len(".agents/skills/") :])).exists())
            self.assertEqual(custom.read_text(encoding="utf-8"), "my own skill\n")
            self.assertEqual(claude_custom.read_text(encoding="utf-8"), "my own skill\n")
            self.assertTrue((target / ".agents/skills/rs-repository-bootstrap").parent.joinpath("rs-code-review/SKILL.md").is_file())
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["tombstones"], {})
            self.assertFalse([p for p in state["managed_files"] if "/rs-repository-bootstrap/" in p])

            repeat = self.run_sync(newer, target, "--dry-run")
            self.assertRegex(repeat.stdout, r"Removals: 0\. Upgrades: 0\. Managed copies: 0\.")
            settled = self.snapshot(target)
            self.assertEqual(self.run_sync(newer, target).returncode, 0)
            self.assertEqual(settled, self.snapshot(target))

    def test_an_obsolete_skill_file_with_local_edits_is_preserved_and_tombstoned(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            skill_files = self.skill_paths(PACK_ROOT, "rs-repository-bootstrap")
            edited = skill_files[0]
            generated = ".claude/skills/" + edited[len(".agents/skills/") :]
            (target / edited).write_text("my edits\n", encoding="utf-8")
            newer = self.newer_pack(root, remove=skill_files)

            self.assertEqual(self.run_sync(newer, target).returncode, 0)

            self.assertEqual((target / edited).read_text(encoding="utf-8"), "my edits\n")
            self.assertFalse((target / generated).exists())
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(set(state["tombstones"]), {edited})

    def test_a_recorded_path_outside_the_pack_owned_trees_is_never_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            for relative in ("src/app.py", ".agents/project.md", "docs/project/notes.md", "README.md"):
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"{relative} content\n", encoding="utf-8")
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            for relative in ("src/app.py", ".agents/project.md", "docs/project/notes.md", "README.md"):
                state["managed_files"][relative] = sync.managed_file_hash(target / relative)
            state_path.write_text(json.dumps(state), encoding="utf-8")

            applied = self.run_sync(PACK_ROOT, target)

            self.assertEqual(applied.returncode, 0, applied.stderr)
            new_state = json.loads(state_path.read_text(encoding="utf-8"))
            for relative in ("src/app.py", ".agents/project.md", "docs/project/notes.md", "README.md"):
                self.assertEqual((target / relative).read_text(encoding="utf-8"), f"{relative} content\n")
                # A scaffold target is project-owned: kept, with no tombstone to review.
                self.assertEqual(relative in new_state["tombstones"], relative != "README.md")

    def test_unsafe_retired_paths_are_never_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            outside = root / "outside"
            outside.mkdir()
            (outside / "keep.md").write_text("outside content\n", encoding="utf-8")
            link = target / ".agents/guidelines/retired-link.md"
            directory = target / ".agents/guidelines/retired-dir.md"
            directory.mkdir()
            (directory / "inner.md").write_text("inner\n", encoding="utf-8")
            dangling = target / ".agents/guidelines/retired-dangling.md"
            try:
                link.symlink_to(outside / "keep.md")
                dangling.symlink_to("missing.md")
                (target / ".agents/skills/escape").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are not available")
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            digest = "a" * 64
            for relative in (
                ".agents/guidelines/retired-link.md",
                ".agents/guidelines/retired-dir.md",
                ".agents/guidelines/retired-dangling.md",
                ".agents/skills/escape/keep.md",
            ):
                state["managed_files"][relative] = digest
            state["managed_files"][".agents/skills/escape/keep.md"] = sync.managed_file_hash(outside / "keep.md")
            state_path.write_text(json.dumps(state), encoding="utf-8")

            applied = self.run_sync(PACK_ROOT, target)

            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertTrue(link.is_symlink())
            self.assertTrue(dangling.is_symlink())
            self.assertTrue((directory / "inner.md").is_file())
            self.assertEqual((outside / "keep.md").read_text(encoding="utf-8"), "outside content\n")
            new_state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(
                {
                    ".agents/guidelines/retired-link.md",
                    ".agents/guidelines/retired-dir.md",
                    ".agents/guidelines/retired-dangling.md",
                    ".agents/skills/escape/keep.md",
                },
                set(new_state["tombstones"]),
            )

    def test_a_retired_file_with_a_stale_tombstone_is_removed_once_it_matches_again(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root)
            skill_files = self.skill_paths(PACK_ROOT, "rs-repository-bootstrap")
            edited = skill_files[0]
            original = (target / edited).read_text(encoding="utf-8")
            (target / edited).write_text("my edits\n", encoding="utf-8")
            newer = self.newer_pack(root, remove=skill_files)
            self.assertEqual(self.run_sync(newer, target).returncode, 0)
            self.assertTrue((target / edited).is_file())

            (target / edited).write_text(original, encoding="utf-8")
            self.assertEqual(self.run_sync(newer, target).returncode, 0)

            self.assertFalse((target / edited).exists())
            state = json.loads((target / ".repo-seed-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["tombstones"], {})

    def test_a_retired_path_that_becomes_project_owned_is_left_alone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = self.installed(root, profile="app")
            scaffold_target = None
            manifest = json.loads((PACK_ROOT / "manifest.json").read_text(encoding="utf-8"))
            for asset in manifest["assets"]:
                if asset.get("scaffold_target", "").startswith("docs/project/"):
                    scaffold_target = asset["scaffold_target"]
                    break
            self.assertIsNotNone(scaffold_target)
            project_file = target / scaffold_target
            project_file.parent.mkdir(parents=True, exist_ok=True)
            project_file.write_text("project content\n", encoding="utf-8")
            state_path = target / ".repo-seed-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["managed_files"][scaffold_target] = sync.managed_file_hash(project_file)
            state_path.write_text(json.dumps(state), encoding="utf-8")

            self.assertEqual(self.run_sync(PACK_ROOT, target).returncode, 0)

            self.assertEqual(project_file.read_text(encoding="utf-8"), "project content\n")


if __name__ == "__main__":
    unittest.main()
