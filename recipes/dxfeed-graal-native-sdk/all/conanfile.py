# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

import os

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.files import copy, get

required_conan_version = ">=2.2"


class DxFeedGraalNativeSdkConan(ConanFile):
    name = "dxfeed-graal-native-sdk"
    description = "dxFeed Graal Native SDK: the C API of the dxFeed Java API, built with GraalVM Native Image."
    license = "MPL-2.0"
    url = "https://github.com/dxFeed/conan-recipes"
    homepage = "https://github.com/dxFeed/dxfeed-graal-native-sdk"
    topics = ("dxfeed", "market-data", "graalvm", "pre-built")
    package_type = "shared-library"
    settings = "os", "arch", "compiler", "build_type"

    def _windows_runtime(self, settings):
        # The SDK DLL comes in two builds: with the dynamic and with the static C runtime.
        return "static" if str(settings.get_safe("compiler.runtime")) == "static" else "dynamic"

    def _archive(self, settings):
        archives = self.conan_data["sources"][self.version].get(str(settings.os), {})
        archive = archives.get(str(settings.arch))
        if archive and settings.os == "Windows":
            archive = archive[self._windows_runtime(settings)]
        return archive

    def validate(self):
        if self._archive(self.settings) is None:
            sources = self.conan_data["sources"][self.version]
            builds = ", ".join(f"{name} {arch}" for name, archives in sources.items() for arch in archives)
            message = (f"{self.ref} has no build for {self.settings.os} {self.settings.arch}; "
                       f"there are builds for {builds}")
            if self.settings.os == "Macos" and self.settings.arch == "x86_64":
                message += ". The last versions for Intel Macs are 3.21.x"
            raise ConanInvalidConfiguration(message)
        if self.settings.os == "Windows" and self.settings.get_safe("compiler.runtime") is None:
            raise ConanInvalidConfiguration(f"{self.ref} on Windows needs an MSVC-compatible compiler (msvc, clang-cl)")

    def package_id(self):
        # The same pre-built library serves every build type and compiler version; on Windows the C runtime
        # (dynamic or static) picks the build of the SDK.
        del self.info.settings.build_type
        if self.info.settings.os == "Windows":
            for name in ("version", "update", "cppstd", "cstd", "runtime_type", "toolset"):
                self.info.settings.rm_safe(f"compiler.{name}")
        else:
            del self.info.settings.compiler

    def build(self):
        get(self, **self._archive(self.settings), destination=self.source_folder)

    def package(self):
        copy(self, "LICENSE", self.source_folder, os.path.join(self.package_folder, "licenses"))
        copy(self, "*.h", self.source_folder, os.path.join(self.package_folder, "include", "dxfeed-graal-native-sdk"),
             keep_path=False)
        if self.settings.os == "Windows":
            copy(self, "DxFeedGraalNativeSdk.dll", self.source_folder, os.path.join(self.package_folder, "bin"))
            copy(self, "DxFeedGraalNativeSdk.lib", self.source_folder, os.path.join(self.package_folder, "lib"))
        elif self.settings.os == "Macos":
            copy(self, "libDxFeedGraalNativeSdk.dylib", self.source_folder, os.path.join(self.package_folder, "lib"))
        else:
            copy(self, "libDxFeedGraalNativeSdk.so", self.source_folder, os.path.join(self.package_folder, "lib"))

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "dxfeed-graal-native-sdk")
        self.cpp_info.set_property("cmake_target_name", "DxFeedGraalNativeSdk")
        self.cpp_info.includedirs = ["include/dxfeed-graal-native-sdk"]
        self.cpp_info.libs = ["DxFeedGraalNativeSdk"]
        if self.settings.os == "Linux":
            # The Linux library has no SONAME: link it by name, not by its path in the Conan cache.
            self.cpp_info.set_property("nosoname", True)
