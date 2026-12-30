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

// Queries algorithm and system capabilities from the daemon. Prints support
// flags and provider counts; the PIT judges them.

#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
#include "score/mw/log/logger.h"
#include "showcases/standalone/crypto_showcase_helpers.hpp"

#include <string>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;

namespace
{

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CQRY", "crypto query capabilities");
    return logger;
}

}  // namespace

int main()
{
    auto stack_result = CreateCryptoStack();
    if (!stack_result.has_value())
    {
        return Fail(Logger(), "Failed to create crypto stack");
    }
    auto stack = std::move(stack_result).value();

    auto ctx_result = stack->CreateCryptoContext();
    if (!ctx_result.has_value())
    {
        return Fail(Logger(), "Failed to create crypto context");
    }
    auto ctx = std::move(ctx_result).value();

    // --- Query a known-supported algorithm ---
    auto hmac_caps = ctx->QueryCapabilities("HMAC-SHA256");
    if (!hmac_caps.has_value())
    {
        Logger().LogInfo() << "HMAC-SHA256 query: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*hmac_caps.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("HMAC-SHA256 supported: ") + (hmac_caps.value().supported ? "true" : "false");
    }

    auto aes_caps = ctx->QueryCapabilities("AES-256-CBC");
    if (!aes_caps.has_value())
    {
        Logger().LogInfo() << "AES-256-CBC query: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*aes_caps.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("AES-256-CBC supported: ") + (aes_caps.value().supported ? "true" : "false");
    }

    auto ecdsa_caps = ctx->QueryCapabilities("ECDSA-P256-SHA256");
    if (!ecdsa_caps.has_value())
    {
        Logger().LogInfo() << "ECDSA-P256-SHA256 query: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*ecdsa_caps.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("ECDSA-P256-SHA256 supported: ") +
                                  (ecdsa_caps.value().supported ? "true" : "false");
    }

    // --- Query an unsupported algorithm ---
    auto bogus_caps = ctx->QueryCapabilities("BOGUS-ALGO-999");
    if (!bogus_caps.has_value())
    {
        Logger().LogInfo() << "BOGUS-ALGO-999 query: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*bogus_caps.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("BOGUS-ALGO-999 supported: ") +
                                  (bogus_caps.value().supported ? "true" : "false");
    }

    // --- Query system-wide capabilities ---
    auto sys_caps = ctx->QueryCapabilities();
    if (!sys_caps.has_value())
    {
        Logger().LogInfo() << "System capabilities: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*sys_caps.error()));
    }
    else
    {
        const auto& caps = sys_caps.value();
        Logger().LogInfo() << "System provider count: " + std::to_string(caps.provider_count);
        Logger().LogInfo() << "System algorithm count: " + std::to_string(caps.algorithm_count);
        for (std::size_t i = 0U; i < caps.provider_count; ++i)
        {
            Logger().LogInfo() << "Provider " + std::to_string(i) + ": " +
                                      std::string(caps.providers[i].name.data());
        }
    }

    return 0;
}
