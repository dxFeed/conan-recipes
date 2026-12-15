# Copyright (c) 2026 Devexperts LLC.
# SPDX-License-Identifier: MPL-2.0

cmake_minimum_required(VERSION 3.21)
project(test_package LANGUAGES C CXX)

find_package(dxFeedGraalCxxApi CONFIG REQUIRED)

# The target of each kind, and only that one.
if (TEST_SHARED)
    set(cxx_target dxfcxx::dxfcxx)
    set(c_target dxfcxx::dxfc)
    set(other_targets dxfcxx::static dxfcxx::dxfc_static)
else ()
    set(cxx_target dxfcxx::static)
    set(c_target dxfcxx::dxfc_static)
    set(other_targets dxfcxx::dxfcxx dxfcxx::dxfc)
endif ()
if (NOT TEST_C_API)
    list(APPEND other_targets ${c_target})
endif ()
foreach (target ${other_targets})
    if (TARGET ${target})
        message(FATAL_ERROR "the package has ${target}")
    endif ()
endforeach ()

add_executable(${PROJECT_NAME} test_package.cpp)
target_link_libraries(${PROJECT_NAME} PRIVATE ${cxx_target})
target_compile_features(${PROJECT_NAME} PRIVATE cxx_std_20)

if (TEST_C_API)
    add_executable(${PROJECT_NAME}_c test_package.c)
    target_link_libraries(${PROJECT_NAME}_c PRIVATE ${c_target})
endif ()
