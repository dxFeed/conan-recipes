#!/usr/bin/env python3
# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0
"""Add an upstream version to a recipe of this repository, or refresh its hashes.

    update-recipe.py <recipe> <version> [--tag TAG]
    update-recipe.py --pending

Writes the URLs and SHA-256 of the upstream archives of the tag v<version> (or TAG, such as a draft tag of a trial
run) into recipes/<recipe>/all/conandata.yml and the version into recipes/<recipe>/config.yml; the other versions
stay. The SDK hashes come from SHA256SUMS of the release; a source archive of a tag is downloaded and hashed. The C/C++
API also gets the version of the SDK that its CMakeLists.txt sets: the recipe of the SDK must have it already. Nothing
changes when the files already have the version with the same data.

--pending prints "<recipe> <version>" for every recipe whose upstream has a latest release X.Y.Z that config.yml does
not list and that is not older than the versions of the recipe. Needs PyYAML (Conan installs it).
"""

import argparse
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "dxfeed-conan-recipes-update-recipe"
SDK_RECIPE = "dxfeed-graal-native-sdk"
VERSION = re.compile(r"\d+\.\d+\.\d+")


class UpdateError(Exception):
    pass


class PrebuiltRelease:
    """Release assets <prefix>-<version>-<archive>.zip of a GitHub repository, one per platform."""

    def __init__(self, repo, asset_prefix, archives, checksums_asset="SHA256SUMS"):
        self.repo = repo
        self.asset_prefix = asset_prefix
        # version -> {os -> arch -> archive, or os -> arch -> C runtime -> archive}
        self.archives = archives
        self.checksums_asset = checksums_asset

    def conandata(self, version, tag, download):
        """The entries of the version in conandata.yml: top key -> entry."""
        base = f"https://github.com/{self.repo}/releases/download/{tag}/"
        sums = parse_sha256sums(download(base + self.checksums_asset, want_bytes=True)[1].decode())
        if not sums:
            raise UpdateError(f"{self.checksums_asset} of the release has no checksums")

        def entry(archive):
            name = f"{self.asset_prefix}-{version}-{archive}.zip"
            if name not in sums:
                raise UpdateError(f"{name} is not in {self.checksums_asset} of the release")
            return {"url": base + name, "sha256": sums[name]}

        def walk(node):
            return {key: walk(value) for key, value in node.items()} if isinstance(node, dict) else entry(node)

        return {"sources": walk(self.archives(version))}


class GitHubSource:
    """The source archive of a GitHub tag v<version>."""

    def __init__(self, repo):
        self.repo = repo

    def conandata(self, version, tag, download):
        return self.download_source(tag, download)[0]

    def download_source(self, tag, download, want_bytes=False):
        url = f"https://github.com/{self.repo}/archive/{tag}.tar.gz"
        sha256, archive = download(url, want_bytes=want_bytes)
        return {"sources": {"url": url, "sha256": sha256}}, archive


class CxxApiSource(GitHubSource):
    """The source archive of the C/C++ API, with the version of the SDK from its CMakeLists.txt."""

    def conandata(self, version, tag, download):
        entries, archive = self.download_source(tag, download, want_bytes=True)
        return {**entries, "graal-native-sdk": sdk_version_of(archive)}


def sdk_archives(version):
    """The archives of the SDK by platform. The SDK has no macOS x86_64 since 4.0.0."""
    macos = {"armv8": "aarch64-osx"}
    if version_key(version) < (4, 0, 0):
        macos = {"x86_64": "x86_64-osx", **macos}
    return {
        "Windows": {"x86_64": {"dynamic": "amd64-windows", "static": "amd64-windows-static-crt"}},
        "Linux": {"x86_64": "amd64-linux", "armv8": "aarch64-linux"},
        "Macos": macos,
    }


RECIPES = {
    "dxfeed-graal-cxx-api": CxxApiSource("dxFeed/dxfeed-graal-cxx-api"),
    SDK_RECIPE: PrebuiltRelease("dxFeed/dxfeed-graal-native-sdk", "graal-native-sdk", sdk_archives),
    "ttldtor-bits": GitHubSource("ttldtor/bits"),
    "ttldtor-config": GitHubSource("ttldtor/config"),
}


def sdk_version_of(archive):
    """The default version of the SDK in the CMakeLists.txt at the root of a source archive (tar.gz) of the API."""
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            names = [name for name in tar.getnames() if re.fullmatch(r"[^/]+/CMakeLists\.txt", name)]
            text = tar.extractfile(names[0]).read().decode("utf-8") if names else ""
    except (tarfile.TarError, OSError, EOFError) as e:
        raise UpdateError(f"the source archive of the API: {e}") from e
    versions = set(re.findall(r'^\s*set\(DXFEED_GRAAL_NATIVE_SDK_VERSION "(\d+\.\d+\.\d+)"', text, re.MULTILINE))
    if len(versions) != 1:
        raise UpdateError("CMakeLists.txt of the API does not set one DXFEED_GRAAL_NATIVE_SDK_VERSION X.Y.Z, "
                          f"found: {', '.join(sorted(versions)) or 'none'}")
    return versions.pop()


def parse_sha256sums(text):
    sums = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and re.fullmatch(r"[0-9A-Fa-f]{64}", parts[0]):
            name = parts[1].lstrip("*")
            sums[name[2:] if name.startswith("./") else name] = parts[0].lower()
    return sums


def download(url, want_bytes=False):
    """Returns (sha256, bytes or None) of the file at url."""
    print(f"download {url}", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    sha256, chunks = hashlib.sha256(), []
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            while chunk := response.read(1 << 20):
                sha256.update(chunk)
                if want_bytes:
                    chunks.append(chunk)
    except urllib.error.HTTPError as e:
        raise UpdateError(f"{url}: HTTP {e.code}; is the version released?") from e
    except urllib.error.URLError as e:
        raise UpdateError(f"{url}: {e.reason}") from e
    return sha256.hexdigest(), b"".join(chunks) if want_bytes else None


def latest_release(repo):
    """The tag of the latest release of a GitHub repository (not a draft or a pre-release), or None without one."""
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)["tag_name"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise UpdateError(f"the latest release of {repo}: HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise UpdateError(f"the latest release of {repo}: {e.reason}") from e


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def newest_first(versions):
    return sorted(versions, key=version_key, reverse=True)


def pending(latest=latest_release, root=ROOT):
    """[(recipe, version)]: the latest upstream releases that the recipes do not publish yet.

    A release older than a version of the recipe is not pending: a recipe can start at a version that is not released
    yet (sources of a commit in conandata.yml) while the latest release is an older one it does not build.
    """
    result = []
    for recipe in sorted(RECIPES):
        tag = latest(RECIPES[recipe].repo)
        # The recipes download the tag v<version>: another tag is not a version of them.
        if not tag or not tag.startswith("v") or not VERSION.fullmatch(tag[1:]):
            continue
        version = tag[1:]
        recipe_dir = root / "recipes" / recipe
        published = load_yaml(recipe_dir / "config.yml", "versions")
        known = set(published) | set(load_yaml(recipe_dir / "all" / "conandata.yml", "sources"))
        if version not in published and all(version_key(version) >= version_key(v) for v in known):
            result.append((recipe, version))
    return result


def dump_yaml(data, indent=0):
    """The YAML of nested dicts of strings in the style of the recipes: versions and values with digits quoted."""
    lines = []
    for key, value in data.items():
        key = f'"{key}"' if key[:1].isdigit() else key
        if isinstance(value, dict):
            lines.append(f"{' ' * indent}{key}:")
            lines.append(dump_yaml(value, indent + 2))
        else:
            value = value if re.fullmatch(r"[A-Za-z_]+", value) else f'"{value}"'
            lines.append(f"{' ' * indent}{key}: {value}")
    return "\n".join(lines)


def load_yaml(path, top_key):
    return load_yaml_file(path).get(top_key, {})


def load_yaml_file(path):
    """top key -> version -> value"""
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}
    return {top: {str(version): value for version, value in (entries or {}).items()} for top, entries in data.items()}


def update(recipe, version, download_file=download, root=ROOT, tag=None):
    """Returns True when the recipe changed. tag: the upstream tag (v<version> by default)."""
    if recipe not in RECIPES:
        raise UpdateError(f"unknown recipe {recipe}; known: {', '.join(sorted(RECIPES))}")
    if not VERSION.fullmatch(version):
        raise UpdateError(f"version {version} is not X.Y.Z")
    recipe_dir = root / "recipes" / recipe
    config_path, conandata_path = recipe_dir / "config.yml", recipe_dir / "all" / "conandata.yml"

    versions = load_yaml(config_path, "versions")
    conandata = load_yaml_file(conandata_path)
    versions.setdefault(version, {"folder": "all"})
    for key, entry in RECIPES[recipe].conandata(version, tag or f"v{version}", download_file).items():
        conandata.setdefault(key, {})[version] = entry
    sdk_version = conandata.get("graal-native-sdk", {}).get(version)
    if sdk_version and sdk_version not in load_yaml(root / "recipes" / SDK_RECIPE / "config.yml", "versions"):
        raise UpdateError(f"{recipe} {version} needs {SDK_RECIPE} {sdk_version}, which has no recipe yet: "
                          "add it first (the daily run adds only the latest release)")

    new_config = dump_yaml({"versions": {v: versions[v] for v in newest_first(versions)}}) + "\n"
    new_conandata = dump_yaml({key: {v: entries[v] for v in newest_first(entries)}
                               for key, entries in conandata.items()}) + "\n"
    old_config = config_path.read_text(encoding="utf-8") if config_path.is_file() else ""
    old_conandata = conandata_path.read_text(encoding="utf-8") if conandata_path.is_file() else ""
    if new_config == old_config and new_conandata == old_conandata:
        print(f"{recipe} {version}: up to date")
        return False

    conandata_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(new_config, encoding="utf-8", newline="\n")
    conandata_path.write_text(new_conandata, encoding="utf-8", newline="\n")
    print(f"{recipe} {version}: updated")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recipe", nargs="?", choices=sorted(RECIPES))
    parser.add_argument("version", nargs="?", help="upstream version X.Y.Z")
    parser.add_argument("--tag", help="the upstream tag of the archives (default: v<version>)")
    parser.add_argument("--pending", action="store_true", help="print the latest upstream releases to add")
    args = parser.parse_args(argv)
    if args.pending == bool(args.recipe or args.version or args.tag) or (not args.pending and not args.version):
        parser.error("give <recipe> <version> [--tag TAG], or --pending alone")
    try:
        if args.pending:
            for recipe, version in pending():
                print(recipe, version)
        else:
            update(args.recipe, args.version, tag=args.tag)
    except UpdateError as e:
        # On GitHub Actions, an annotation on the page of the run. Not to stdout, which --pending uses for its result.
        print(f"{'::error::' if os.environ.get('GITHUB_ACTIONS') else 'error: '}{e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
