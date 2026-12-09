// Copyright (c) 2026 Devexperts LLC.
// SPDX-License-Identifier: MPL-2.0

#include <config/config.hpp>

#include <cstdio>

int main() {
    const org::ttldtor::config::Config config{};
    (void)config;
    std::puts("config: ok");
    return 0;
}
