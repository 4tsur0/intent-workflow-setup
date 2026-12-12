"""Report the harness launchers visible to this service without running them."""

from configparser import ConfigParser, Error as ConfigError
from email.parser import BytesHeaderParser
from hashlib import sha256
from itertools import islice
import json
import os
from pathlib import Path
import re
import stat
import time


_COMMANDS = (
    ("claude-code", "claude"),
    ("opencode", "opencode"),
    ("codex", "codex"),
    ("hermes", "hermes"),
    ("antigravity", "agy"),
)
_NPM = {
    "claude-code": ("@anthropic-ai/claude-code",),
    "opencode": ("@opencode/cli", "opencode-ai"),
    "codex": ("@openai/codex",),
}
_PACKAGE = {"claude-code": {"claude", "claude-code"}, "codex": {"codex"},
            "antigravity": {"agy", "antigravity", "antigravity-cli"},
            "opencode": {"opencode", "opencode-v2"}, "hermes": {"hermes-agent"}}
_VERSION = re.compile(r"v?[0-9]+(?:\.[0-9]+){1,3}(?:[-+_][0-9A-Za-z][0-9A-Za-z.+_-]*)?")
_MAX_METADATA = 128 * 1024


def _version(value: object) -> str | None:
    if isinstance(value, str) and len(value) <= 64 and _VERSION.fullmatch(value):
        return value.removeprefix("v")
    return None


def _metadata(path: Path) -> bytes:
    # O_NONBLOCK also protects the open from a FIFO substituted before fstat.
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            info = os.fstat(stream.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_size <= _MAX_METADATA:
                data = stream.read(_MAX_METADATA + 1)
                if len(data) <= _MAX_METADATA:
                    return data
    except OSError:
        pass
    return b""


def _directories(path: Path, maximum: int):
    try:
        with os.scandir(path) as entries:
            yield from (Path(item.path) for item in islice(entries, maximum) if item.is_dir(follow_symlinks=False))
    except OSError:
        return


def _launcher(command: str, directories: tuple[Path, ...]) -> tuple[Path, os.stat_result] | None:
    for directory in directories:
        try:
            candidate = directory / command
            resolved = candidate.resolve(strict=True)
            info = resolved.stat()
            if stat.S_ISREG(info.st_mode) and os.access(candidate, os.X_OK, effective_ids=True):
                return resolved, info
        except (OSError, RuntimeError, ValueError):
            continue
    return None


def _npm_version(harness: str, command: str, executable: Path) -> str | None:
    owners = _NPM.get(harness, ())
    for package in executable.parents[:3]:
        for name in owners:
            parts = name.split("/")
            if tuple(package.parts[-len(parts) - 1:]) != ("node_modules", *parts):
                continue
            try:
                document = json.loads(_metadata(package / "package.json"))
                if not isinstance(document, dict) or document.get("name") != name:
                    continue
                bins = document.get("bin")
                entry = bins.get(command) if isinstance(bins, dict) else bins
                if not isinstance(entry, str) or not entry or len(entry) > 512:
                    continue
                relative = Path(entry)
                if relative.is_absolute() or ".." in relative.parts or package / relative != executable:
                    continue
                return _version(document.get("version"))
            except (ValueError, RecursionError):
                continue
    return None


def _hermes_version(executable: Path) -> str | None:
    if executable.name != "hermes" or executable.parent.name != "bin":
        return None
    versions = set()
    for runtime in _directories(executable.parents[1] / "lib", 32):
        if not re.fullmatch(r"python3\.[0-9]{1,2}", runtime.name):
            continue
        package_dirs = _directories(runtime / "site-packages", 2048)
        for package in package_dirs:
            if not re.fullmatch(r"hermes_agent-[0-9A-Za-z.+_-]{1,64}\.dist-info", package.name):
                continue
            try:
                scripts = ConfigParser(interpolation=None)
                scripts.read_string(_metadata(package / "entry_points.txt").decode())
                if scripts.get("console_scripts", "hermes", fallback=None) != "hermes_cli.main:main":
                    continue
                headers = BytesHeaderParser().parsebytes(_metadata(package / "METADATA"))
                directory_version = package.name.removeprefix("hermes_agent-").removesuffix(".dist-info")
                version = _version(directory_version)
                if (version and headers.get_all("Name") == ["hermes-agent"]
                        and headers.get_all("Version") == [directory_version]):
                    versions.add(version)
            except (UnicodeError, ConfigError):
                continue
    return next(iter(versions)) if len(versions) == 1 else None


def _version_observation(harness: str, command: str, executable: Path) -> tuple[str | None, str | None]:
    version = _npm_version(harness, command, executable)
    if version:
        return version, "npm-manifest"
    if harness == "hermes":
        version = _hermes_version(executable)
        if version:
            return version, "python-distribution"
    parts = executable.parts
    if (command == "codex" and executable.name == "codex"
            and parts[-7:-3] == (".codex", "packages", "standalone", "releases")
            and executable.parent.name == "bin"):
        release = re.sub(r"-(?:aarch64|x86_64)-(?:apple-darwin|unknown-linux-(?:gnu|musl))$",
                         "", parts[-3])
        version = _version(release)
        if version:
            return version, "codex-standalone-layout"
    names = _PACKAGE[harness]
    if executable.stem == command:
        for index in range(1, len(parts) - 3):
            layout, package, declared_version = parts[index:index + 3]
            brew = layout in {"Cellar", "Caskroom"} and package in names
            mise = layout == "installs" and parts[index - 1] == "mise" and package in names | {command}
            version = _version(declared_version)
            if version and (brew or mise):
                return version, "mise-install-layout" if mise else "homebrew-layout"
    if harness == "claude-code" and parts[-5:-1] == (".local", "share", "claude", "versions"):
        version = _version(executable.name)
        if version:
            return version, "claude-native-layout"
    return None, None


def observe_versions(tools):
    observations = {}
    for harness, command in _COMMANDS:
        if command not in ("claude", "codex", "agy"):
            continue
        location = tools.get(command)
        version, source = None, None
        if location:
            try:
                launcher = Path(location).resolve(strict=True)
                if launcher.is_file():
                    version, source = _version_observation(harness, command, launcher)
            except (OSError, RuntimeError, ValueError):
                pass
        observations[command] = {
            "version": version,
            "source": source,
            "status": "observed" if version else ("unknown" if location else "not_found"),
        }
    return observations


def inventory(*, path: str | None = None, clock=time.time) -> dict:
    """Report bounded observations of the service's absolute PATH entries.

    The generation identifies this metadata snapshot. It grants no launch authority.
    """
    if path is None:
        path = os.environ.get("PATH", os.defpath)
    entries = path.split(os.pathsep, 128)[:128]
    directories = tuple(dict.fromkeys(Path(entry) for entry in entries
                                      if entry.startswith(os.sep) and len(entry) <= 4096))
    harnesses = []
    identities = []
    for harness, command in _COMMANDS:
        launcher = _launcher(command, directories)
        version, source = (None, None)
        if launcher is not None:
            executable, info = launcher
            version, source = _version_observation(harness, command, executable)
            identities.append((harness, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
        harnesses.append({
            "id": harness, "command": command, "availability": "found" if launcher else "not_found",
            "version": version, "version_source": source,
            "verification": {"activation": "unverified", "models": "unverified", "child_enforcement": "unverified"},
        })
    generation = sha256(json.dumps([harnesses, identities], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {
        "schema_version": 1, "origin": "local-path-metadata", "observed_at": int(clock()),
        "generation": generation, "harnesses": harnesses,
    }


if __name__ == "__main__":
    print(json.dumps(inventory(), ensure_ascii=False, indent=2))
