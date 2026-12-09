# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

cmake_minimum_required(VERSION 3.21)
project(test_package LANGUAGES CXX)

find_package(config CONFIG REQUIRED)

add_executable(${PROJECT_NAME} test_package.cpp)
target_link_libraries(${PROJECT_NAME} PRIVATE config::config)
target_compile_features(${PROJECT_NAME} PRIVATE cxx_std_20)
