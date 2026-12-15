# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

import os

from conan import ConanFile
from conan.tools.build import can_run
from conan.tools.cmake import CMake, CMakeToolchain, cmake_layout


class TestPackageConan(ConanFile):
    settings = "os", "arch", "compiler", "build_type"
    generators = "CMakeDeps", "VirtualRunEnv"
    test_type = "explicit"

    def requirements(self):
        self.requires(self.tested_reference_str)

    def layout(self):
        cmake_layout(self)

    def generate(self):
        options = self.dependencies["dxfeed-graal-cxx-api"].options
        tc = CMakeToolchain(self)
        tc.cache_variables["TEST_SHARED"] = bool(options.shared)
        tc.cache_variables["TEST_C_API"] = bool(options.with_c_api)
        tc.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def test(self):
        if can_run(self):
            self.run(os.path.join(self.cpp.build.bindir, "test_package"), env="conanrun")
            if self.dependencies["dxfeed-graal-cxx-api"].options.with_c_api:
                self.run(os.path.join(self.cpp.build.bindir, "test_package_c"), env="conanrun")
