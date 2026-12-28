# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

import os

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.build import check_min_cppstd, stdcpp_library
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import copy, get, rmdir

required_conan_version = ">=2.2"


class DxFeedGraalCxxApiConan(ConanFile):
    name = "dxfeed-graal-cxx-api"
    description = "dxFeed Graal C/C++ API: the C++ and C API of dxFeed market data over the dxFeed Graal Native SDK."
    license = "MPL-2.0"
    url = "https://github.com/dxFeed/conan-recipes"
    homepage = "https://github.com/dxFeed/dxfeed-graal-cxx-api"
    topics = ("dxfeed", "market-data", "trading", "finance")
    package_type = "library"
    settings = "os", "arch", "compiler", "build_type"
    # No fPIC: the static library is always built position-independent.
    options = {"shared": [True, False], "with_c_api": [True, False]}
    default_options = {
        "shared": False,
        "with_c_api": False,
        # The library uses the header-only part of date; the time zone library would bring libcurl.
        "date/*:header_only": True,
    }

    def _static_runtime(self):
        return self.settings.os == "Windows" and str(self.settings.get_safe("compiler.runtime")) == "static"

    def layout(self):
        cmake_layout(self, src_folder="src")

    def requirements(self):
        # The SDK that the version was released with: a newer one can deprecate functions the version still uses.
        self.requires(f"dxfeed-graal-native-sdk/{self.conan_data['graal-native-sdk'][self.version]}")
        self.requires("fmt/12.1.0")
        self.requires("utfcpp/3.2.3")
        self.requires("date/3.0.1")
        self.requires("range-v3/0.12.0")
        self.requires("ttldtor-config/1.0.3")
        self.requires("ttldtor-bits/1.0.0")

    def validate(self):
        check_min_cppstd(self, 20)
        if self.options.shared and self._static_runtime():
            raise ConanInvalidConfiguration(
                f"{self.ref}: the static C runtime (compiler.runtime=static) builds only the static library; "
                "use shared=False")

    def source(self):
        get(self, **self.conan_data["sources"][self.version], strip_root=True)

    def generate(self):
        tc = CMakeToolchain(self)
        tc.cache_variables["DXFCXX_USE_INSTALLED_DXFEED_GRAAL_NATIVE_SDK"] = True
        tc.cache_variables["DXFCXX_USE_SYSTEM_DEPENDENCIES"] = True
        tc.cache_variables["DXFCXX_BUILD_SHARED_LIBRARY"] = bool(self.options.shared)
        tc.cache_variables["DXFCXX_BUILD_STATIC_LIBRARY"] = not self.options.shared
        tc.cache_variables["DXFCXX_BUILD_C_API"] = bool(self.options.with_c_api)
        tc.cache_variables["DXFCXX_LINK_STATIC_RUNTIME"] = self._static_runtime()
        tc.cache_variables["DXFCXX_NODEFAULTLIB"] = False
        tc.cache_variables["DXFCXX_FEATURE_STACKTRACE"] = False
        tc.cache_variables["DXFCXX_BUILD_UNIT_TESTS"] = False
        tc.cache_variables["DXFCXX_BUILD_SAMPLES"] = False
        tc.cache_variables["DXFCXX_BUILD_TOOLS"] = False
        tc.cache_variables["DXFCXX_BUILD_DOC"] = False
        tc.cache_variables["DXFCXX_INSTALL"] = True
        tc.cache_variables["DXFCXX_INSTALL_SAMPLES"] = False
        tc.cache_variables["DXFCXX_INSTALL_TOOLS"] = False
        tc.cache_variables["DXFCXX_INSTALL_DOCDIR"] = "share/doc/dxfeed-graal-cxx-api"
        tc.generate()
        CMakeDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        cmake = CMake(self)
        cmake.install()
        for license_file in ("LICENSE", "THIRD_PARTY_LICENSES.md"):
            copy(self, license_file, self.source_folder, os.path.join(self.package_folder, "licenses"))
        # package_info() describes the targets; the CMake package of the library itself is not used.
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))

    def package_info(self):
        # The names of the CMake package of the library: find_package(dxFeedGraalCxxApi) and its targets. A package has
        # one kind of library, dxfcxx::dxfcxx (shared) or dxfcxx::static, plus dxfcxx::dxfc or dxfcxx::dxfc_static.
        self.cpp_info.set_property("cmake_file_name", "dxFeedGraalCxxApi")
        self.cpp_info.set_property("cmake_target_name", "dxfcxx::dxFeedGraalCxxApi")
        shared = bool(self.options.shared)
        suffix = "" if shared else "_static"
        system_libs = ["pthread", "m"] if self.settings.os in ("Linux", "FreeBSD") else []

        cxx = self.cpp_info.components["cxx"]
        cxx.set_property("cmake_target_name", "dxfcxx::dxfcxx" if shared else "dxfcxx::static")
        cxx.libs = [f"dxFeedGraalCxxApi{suffix}"]
        cxx.requires = ["dxfeed-graal-native-sdk::dxfeed-graal-native-sdk", "fmt::fmt", "utfcpp::utfcpp",
                        "date::date", "range-v3::range-v3", "ttldtor-config::ttldtor-config",
                        "ttldtor-bits::ttldtor-bits"]
        cxx.system_libs = list(system_libs)
        if shared:
            # dllimport (MSVC) or default visibility for the users of the shared library.
            cxx.defines = ["DXFCPP_USE_DLLS"]

        if self.options.with_c_api:
            c = self.cpp_info.components["c"]
            c.set_property("cmake_target_name", f"dxfcxx::dxfc{suffix}")
            c.libs = [f"dxFeedGraalCApi{suffix}"]
            if shared:
                # The shared C API has the C++ library inside; it needs only the SDK library.
                c.requires = ["dxfeed-graal-native-sdk::dxfeed-graal-native-sdk"]
            else:
                # A C program links the C++ library and its standard library too.
                c.requires = ["cxx"]
                c.system_libs = list(system_libs)
                if stdcpp_library(self):
                    c.system_libs.append(stdcpp_library(self))
