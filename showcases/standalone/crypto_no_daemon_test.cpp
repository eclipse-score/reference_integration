/********************************************************************************
 * Copyright (c) 2026 Contributors to the Eclipse Foundation
 *
 * See the NOTICE file(s) distributed with this work for additional
 * information regarding copyright ownership.
 *
 * This program and the accompanying materials are made available under the
 * terms of the Apache License Version 2.0 which is available at
 * https://www.apache.org/licenses/LICENSE-2.0
 *
 * SPDX-License-Identifier: Apache-2.0
 ********************************************************************************/

// Attempts to connect to the crypto daemon with a 2-second timeout.
// Prints the connection failure error code and elapsed time, then exits 0.
// Exit 1 means the daemon was reachable when it should not have been.

#include "score/crypto/crypto_stack_factory.hpp"

#include <chrono>
#include <cstdio>

using namespace score::crypto;

int main()
{
    auto config = CryptoStackConfig{}.SetDefaultOperationTimeout(std::chrono::seconds{2});
    const auto start = std::chrono::steady_clock::now();
    auto stack_result = CreateCryptoStack(config);
    const auto elapsed_ms =
        std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();

    if (!stack_result.has_value())
    {
        std::printf("Error: Failed to create crypto stack: 0x%08x\n",
                    static_cast<unsigned>(*stack_result.error()));
        std::printf("Elapsed: %lld ms\n", static_cast<long long>(elapsed_ms));
        return 0;
    }
    std::printf("Error: Crypto stack connected when no daemon was expected\n");
    return 1;
}
