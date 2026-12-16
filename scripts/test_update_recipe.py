#!/usr/bin/env python3
# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0
"""Offline tests of update-recipe.py: python3 -m unittest discover -s scripts"""

import contextlib
import hashlib
import importlib.util
import io
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

_spec = importlib.util.spec_from_file_location("update_recipe", Path(__file__).with_name("update-recipe.py"))
ur = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ur)

TESTDATA = Path(__file__).with_name("testdata")
SDK = "dxfeed-graal-native-sdk"
SDK_ARCHIVES = ["amd64-windows", "amd64-windows-static-crt", "amd64-linux", "aarch64-linux", "x86_64-osx",
                "aarch64-osx"]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sdk_sums(version, archives=SDK_ARCHIVES, salt=""):
    names = [f"graal-native-sdk-{version}-{archive}.zip" for archive in archives]
    # Other assets of the release are listed too and must be ignored.
    names += [f"graal-native-sdk-{version}-amd64-linux-oracle.zip", f"DxFeed.Graal.Native.{version}.nupkg"]
    return "".join(f"{sha(salt + name)}  {name}\n" for name in names)


def fake_download(files):
    """files: url suffix -> bytes"""
    requested = []

    def download(url, want_bytes=False):
        requested.append(url)
        for suffix, data in files.items():
            if url.endswith(suffix):
                return hashlib.sha256(data).hexdigest(), data if want_bytes else None
        raise ur.UpdateError(f"{url}: HTTP 404; is the version released?")

    download.requested = requested
    return download


class UpdateRecipeTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def copy_recipe(self, recipe, live=False):
        # A frozen copy by default, so that version bumps of the live recipes keep these tests green.
        source = ur.ROOT / "recipes" if live else TESTDATA / "recipes"
        shutil.copytree(source / recipe, self.root / "recipes" / recipe)

    def read(self, recipe, name):
        path = self.root / "recipes" / recipe / ("config.yml" if name == "config" else "all/conandata.yml")
        return path.read_text(encoding="utf-8")

    def test_the_release_replaces_the_commit_and_publishes_the_version(self):
        recipe = "dxfeed-graal-cxx-api"
        (self.root / "recipes" / recipe / "all").mkdir(parents=True)
        (self.root / "recipes" / recipe / "config.yml").write_text("versions: {}\n", encoding="utf-8")
        (self.root / "recipes" / recipe / "all" / "conandata.yml").write_text(
            'sources:\n  "9.2.0":\n    url: "https://github.com/dxFeed/dxfeed-graal-cxx-api/archive/48d20bfe.tar.gz"\n'
            '    sha256: "00"\n', encoding="utf-8")
        download = fake_download({"/archive/v9.2.0.tar.gz": b"tag"})
        self.assertTrue(ur.update(recipe, "9.2.0", download_file=download, root=self.root))
        self.assertEqual(yaml.safe_load(self.read(recipe, "config")), {"versions": {"9.2.0": {"folder": "all"}}})
        self.assertEqual(yaml.safe_load(self.read(recipe, "conandata")), {"sources": {"9.2.0": {
            "url": "https://github.com/dxFeed/dxfeed-graal-cxx-api/archive/v9.2.0.tar.gz",
            "sha256": hashlib.sha256(b"tag").hexdigest()}}})

    def test_the_committed_sdk_hashes_are_reproduced_unchanged(self):
        self.copy_recipe(SDK, live=True)
        if "3.20.0" not in yaml.safe_load(self.read(SDK, "config"))["versions"]:
            self.skipTest("SDK 3.20.0 is no longer in the recipe")
        sums = (TESTDATA / "SHA256SUMS-3.20.0").read_bytes()
        download = fake_download({"/v3.20.0/SHA256SUMS": sums})
        self.assertFalse(ur.update(SDK, "3.20.0", download_file=download, root=self.root))
        self.assertEqual(download.requested, [
            "https://github.com/dxFeed/dxfeed-graal-native-sdk/releases/download/v3.20.0/SHA256SUMS"])

    def test_a_new_sdk_version_goes_first_and_keeps_the_old_one(self):
        self.copy_recipe(SDK)
        download = fake_download({"/v3.21.0/SHA256SUMS": sdk_sums("3.21.0").encode()})
        self.assertTrue(ur.update(SDK, "3.21.0", download_file=download, root=self.root))

        config = yaml.safe_load(self.read(SDK, "config"))
        self.assertEqual(list(config["versions"]), ["3.21.0", "3.20.0"])
        sources = yaml.safe_load(self.read(SDK, "conandata"))["sources"]
        self.assertEqual(list(sources), ["3.21.0", "3.20.0"])
        static = sources["3.21.0"]["Windows"]["x86_64"]["static"]
        self.assertEqual(static["url"], "https://github.com/dxFeed/dxfeed-graal-native-sdk/releases/download/"
                                        "v3.21.0/graal-native-sdk-3.21.0-amd64-windows-static-crt.zip")
        self.assertEqual(static["sha256"], sha("graal-native-sdk-3.21.0-amd64-windows-static-crt.zip"))
        self.assertEqual(sources["3.21.0"]["Linux"]["armv8"]["sha256"], sha("graal-native-sdk-3.21.0-aarch64-linux.zip"))

        # Idempotent: the second run changes nothing.
        self.assertFalse(ur.update(SDK, "3.21.0", download_file=download, root=self.root))

    def test_new_hashes_of_the_same_version_replace_the_old_ones(self):
        self.copy_recipe(SDK)
        download = fake_download({"/v3.20.0/SHA256SUMS": sdk_sums("3.20.0", salt="rebuilt").encode()})
        self.assertTrue(ur.update(SDK, "3.20.0", download_file=download, root=self.root))
        sources = yaml.safe_load(self.read(SDK, "conandata"))["sources"]
        self.assertEqual(list(sources), ["3.20.0"])
        self.assertEqual(sources["3.20.0"]["Macos"]["x86_64"]["sha256"],
                         sha("rebuiltgraal-native-sdk-3.20.0-x86_64-osx.zip"))

    def test_an_archive_missing_from_the_checksums_fails_without_changes(self):
        self.copy_recipe(SDK)
        before = self.read(SDK, "conandata")
        download = fake_download({"/v3.21.0/SHA256SUMS": sdk_sums("3.21.0", SDK_ARCHIVES[:-1]).encode()})
        with self.assertRaisesRegex(ur.UpdateError, "aarch64-osx.zip is not in SHA256SUMS"):
            ur.update(SDK, "3.21.0", download_file=download, root=self.root)
        self.assertEqual(self.read(SDK, "conandata"), before)

    def test_an_unreleased_version_fails(self):
        self.copy_recipe(SDK)
        with self.assertRaisesRegex(ur.UpdateError, "HTTP 404"):
            ur.update(SDK, "9.9.9", download_file=fake_download({}), root=self.root)

    def test_a_source_recipe_hashes_the_tag_archive(self):
        self.copy_recipe("ttldtor-bits")
        download = fake_download({"/ttldtor/bits/archive/v1.1.0.tar.gz": b"bits 1.1.0"})
        self.assertTrue(ur.update("ttldtor-bits", "1.1.0", download_file=download, root=self.root))
        self.assertEqual(self.read("ttldtor-bits", "conandata"), (
            'sources:\n'
            '  "1.1.0":\n'
            '    url: "https://github.com/ttldtor/bits/archive/v1.1.0.tar.gz"\n'
            f'    sha256: "{hashlib.sha256(b"bits 1.1.0").hexdigest()}"\n'
            '  "1.0.0":\n'
            '    url: "https://github.com/ttldtor/bits/archive/v1.0.0.tar.gz"\n'
            '    sha256: "133fca2fbc158b19e1b5210c000dd759b1de56162fee5e2d5b0f8c0691801bf0"\n'))
        self.assertEqual(self.read("ttldtor-bits", "config"), (
            'versions:\n'
            '  "1.1.0":\n'
            '    folder: all\n'
            '  "1.0.0":\n'
            '    folder: all\n'))

    def test_sha256sums_formats(self):
        digest = sha("x")
        self.assertEqual(ur.parse_sha256sums(
            f"{digest}  a.zip\n"
            f"{digest.upper()} *b.zip\n"
            f"{digest}  ./c.zip\n"
            "not-a-hash  d.zip\n"
            f"{digest}  e.zip trailing\n"), {"a.zip": digest, "b.zip": digest, "c.zip": digest})

    def test_versions_sort_by_number_not_by_text(self):
        self.assertEqual(ur.newest_first(["1.9.0", "1.10.0", "1.2.3"]), ["1.10.0", "1.9.0", "1.2.3"])

    def test_bad_arguments(self):
        with self.assertRaisesRegex(ur.UpdateError, "not X.Y.Z"):
            ur.update(SDK, "v3.20.0", download_file=fake_download({}), root=self.root)
        with self.assertRaisesRegex(ur.UpdateError, "unknown recipe"):
            ur.update("fmt", "1.0.0", download_file=fake_download({}), root=self.root)

    def test_a_draft_tag_gives_the_archives_of_the_version(self):
        recipe = "ttldtor-bits"
        self.copy_recipe(recipe)
        download = fake_download({"/archive/v9.9.9-draft2.tar.gz": b"draft"})
        self.assertTrue(ur.update(recipe, "9.9.9", download_file=download, root=self.root, tag="v9.9.9-draft2"))
        self.assertEqual(yaml.safe_load(self.read(recipe, "conandata"))["sources"]["9.9.9"]["url"],
                         "https://github.com/ttldtor/bits/archive/v9.9.9-draft2.tar.gz")

    def write_recipe(self, recipe, published, sources):
        (self.root / "recipes" / recipe / "all").mkdir(parents=True)
        config = {"versions": {v: {"folder": "all"} for v in published}}
        (self.root / "recipes" / recipe / "config.yml").write_text(yaml.safe_dump(config), encoding="utf-8")
        conandata = {"sources": {v: {"url": "u", "sha256": "00"} for v in sources}}
        (self.root / "recipes" / recipe / "all" / "conandata.yml").write_text(yaml.safe_dump(conandata),
                                                                              encoding="utf-8")

    def test_pending_releases(self):
        self.write_recipe("dxfeed-graal-native-sdk", ["3.20.0"], ["3.20.0"])
        # Not published, starts at 9.2.0 from a commit.
        self.write_recipe("dxfeed-graal-cxx-api", [], ["9.2.0"])
        self.write_recipe("ttldtor-config", ["1.0.3"], ["1.0.3"])
        self.write_recipe("ttldtor-bits", ["1.0.0"], ["1.0.0"])

        def latest(releases):
            return lambda repo: releases.get(repo)

        repos = {"dxfeed-graal-native-sdk": "dxFeed/dxfeed-graal-native-sdk",
                 "dxfeed-graal-cxx-api": "dxFeed/dxfeed-graal-cxx-api", "ttldtor-config": "ttldtor/config",
                 "ttldtor-bits": "ttldtor/bits"}
        current = {repos["dxfeed-graal-native-sdk"]: "v3.20.0", repos["dxfeed-graal-cxx-api"]: "v9.1.0",
                   repos["ttldtor-config"]: "v1.0.3"}
        # The releases are in the recipes; 9.1.0 is older than the first version of the C/C++ API recipe; bits has
        # no release.
        self.assertEqual(ur.pending(latest(current), root=self.root), [])
        newer = dict(current)
        # A tag without v is not a version of the recipes: they download v<version>.
        newer.update({repos["dxfeed-graal-native-sdk"]: "v3.21.0", repos["dxfeed-graal-cxx-api"]: "v9.2.0",
                      repos["ttldtor-config"]: "v1.0.4", repos["ttldtor-bits"]: "1.0.1"})
        self.assertEqual(ur.pending(latest(newer), root=self.root),
                         [("dxfeed-graal-cxx-api", "9.2.0"), ("dxfeed-graal-native-sdk", "3.21.0"),
                          ("ttldtor-config", "1.0.4")])

    def test_command_line(self):
        for argv in ([], [SDK], ["--pending", SDK, "3.20.0"], ["--tag", "v1"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                ur.main(argv)


if __name__ == "__main__":
    unittest.main()
