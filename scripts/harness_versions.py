"""Read launcher metadata without starting a runtime."""

import json
import os
from pathlib import Path
import re
import stat

HARNESSES = ("claude", "codex", "agy")
PACKAGE_NAMES = {
    "claude": {"claude", "claude-code"},
    "codex": {"codex"},
    "agy": {"agy", "antigravity", "antigravity-cli"},
}
NPM_PACKAGES = {
    "claude": "@anthropic-ai/claude-code",
    "codex": "@openai/codex",
}
MAX_MANIFEST_BYTES = 128 * 1024
VERSION = re.compile(r"v?[0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9][A-Za-z0-9.+_-]*)?")


def _version(value):
    if isinstance(value, str) and len(value) <= 64 and VERSION.fullmatch(value):
        return value.removeprefix("v")
    return None


def _manifest(path):
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return {}
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            file = os.fstat(stream.fileno())
            if not stat.S_ISREG(file.st_mode) or file.st_size > MAX_MANIFEST_BYTES:
                return {}
            data = stream.read(MAX_MANIFEST_BYTES + 1)
        if len(data) <= MAX_MANIFEST_BYTES:
            document = json.loads(data)
            if isinstance(document, dict):
                return document
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def _npm_version(command, launcher):
    owner = NPM_PACKAGES.get(command)
    if not owner:
        return None
    suffix = ("node_modules", *owner.split("/"))
    for package in launcher.parents[:3]:
        if package.parts[-len(suffix):] != suffix:
            continue
        document = _manifest(package / "package.json")
        bins = document.get("bin")
        entry = bins.get(command) if isinstance(bins, dict) else bins
        if document.get("name") != owner or not isinstance(entry, str) or not entry:
            continue
        relative = Path(entry)
        if not relative.is_absolute() and ".." not in relative.parts and package / relative == launcher:
            return _version(document.get("version"))
    return None


def _installed_version(command, launcher):
    version = _npm_version(command, launcher)
    if version:
        return version, "npm-manifest"

    parts = launcher.parts
    if command == "claude" and parts[-5:-1] == (".local", "share", "claude", "versions"):
        version = _version(launcher.name)
        if version:
            return version, "claude-native-layout"
    if (command == "codex" and launcher.name == "codex"
            and parts[-7:-3] == (".codex", "packages", "standalone", "releases")
            and launcher.parent.name == "bin"):
        # The standalone release directory also contains a target triple.
        release = re.sub(r"-(?:aarch64|x86_64)-(?:apple-darwin|unknown-linux-(?:gnu|musl))$",
                         "", parts[-3])
        version = _version(release)
        if version:
            return version, "codex-standalone-layout"

    if launcher.stem == command:
        for index in range(1, len(parts) - 3):
            layout, package, declared_version = parts[index:index + 3]
            if package not in PACKAGE_NAMES[command]:
                continue
            version = _version(declared_version)
            if version and layout in ("Cellar", "Caskroom"):
                return version, "homebrew-layout"
            if version and layout == "installs" and parts[index - 1] == "mise":
                return version, "mise-install-layout"
    return None, None


def observe_versions(tools):
    observations = {}
    for command in HARNESSES:
        location = tools.get(command)
        version, source = None, None
        if location:
            try:
                launcher = Path(location).resolve(strict=True)
                if launcher.is_file():
                    version, source = _installed_version(command, launcher)
            except (OSError, RuntimeError, ValueError):
                pass
        observations[command] = {
            "version": version,
            "source": source,
            "status": "observed" if version else ("unknown" if location else "not_found"),
        }
    return observations
