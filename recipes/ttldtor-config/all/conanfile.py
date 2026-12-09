# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

import os

from conan import ConanFile
from conan.tools.build import check_min_cppstd
from conan.tools.files import copy, get
from conan.tools.layout import basic_layout

required_conan_version = ">=2.2"


class TtldtorConfigConan(ConanFile):
    name = "ttldtor-config"
    description = "Header-only C++20 library that reads configuration from INI files and environment variables."
    license = "BSL-1.0"
    url = "https://github.com/dxFeed/conan-recipes"
    homepage = "https://github.com/ttldtor/config"
    topics = ("configuration", "ini", "environment", "header-only")
    package_type = "header-library"
    settings = "os", "arch", "compiler", "build_type"
    no_copy_source = True

    def layout(self):
        basic_layout(self, src_folder="src")

    def package_id(self):
        self.info.clear()

    def validate(self):
        check_min_cppstd(self, 20)

    def source(self):
        get(self, **self.conan_data["sources"][self.version], strip_root=True)

    def package(self):
        copy(self, "LICENSE.txt", self.source_folder, os.path.join(self.package_folder, "licenses"))
        copy(self, "*.hpp", os.path.join(self.source_folder, "include"), os.path.join(self.package_folder, "include"))

    def package_info(self):
        # The names of the CMake package of the library itself.
        self.cpp_info.set_property("cmake_file_name", "config")
        self.cpp_info.set_property("cmake_target_name", "config::config")
        self.cpp_info.bindirs = []
        self.cpp_info.libdirs = []
