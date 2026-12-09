// Copyright (c) 2026 Devexperts LLC.
// SPDX-License-Identifier: MPL-2.0

#include <bits/bits.hpp>

#include <cstdio>

int main() {
    using namespace org::ttldtor;

    static_assert(bits::sal(1, 3) == 8);
    if (bits::sar(-8, 1) != -4) {
        std::puts("bits::sar failed");
        return 1;
    }
    std::puts("bits: ok");
    return 0;
}
