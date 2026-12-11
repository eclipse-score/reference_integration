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

/// @brief Attempts to connect to the crypto daemon with a 2-second timeout.
///
/// The showcase DEMONSTRATES that IPC connection failures are propagated as
/// errors.  When the daemon is absent the connection times out and the error
/// message is printed; the binary then exits 0 so the showcase CLI marks the
/// example as successful (i.e. the demonstration succeeded).  Exit 1 means
/// the daemon was reachable when it should not have been.

#include "score/crypto/crypto_stack_factory.hpp"

#include <chrono>
#include <iostream>

using namespace score::crypto;

int main()
{
    auto config = CryptoStackConfig{}.SetDefaultOperationTimeout(std::chrono::seconds{2});
    auto stack_result = CreateCryptoStack(config);
    if (!stack_result.has_value())
    {
        std::cout << "Error: Failed to create crypto stack" << std::endl;
        return 0;
    }
    std::cout << "Error: Crypto stack connected when no daemon was expected" << std::endl;
    return 1;
}
