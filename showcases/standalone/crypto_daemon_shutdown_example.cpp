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

// Connects to the daemon, hashes successfully, kills the daemon, then tries
// another hash to exercise the error path. Prints raw values; the PIT judges.

#include "score/crypto/config/hash_context_config.hpp"
#include "score/crypto/contexts/i_hash_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
#include "score/mw/log/logger.h"
#include "showcases/standalone/crypto_showcase_helpers.hpp"

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <string_view>
#include <thread>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

constexpr std::string_view kInput{"Hello, World!"};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CDSD", "crypto daemon shutdown");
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

    // Pre-shutdown: hash must succeed.
    HashContextConfig hash_config;
    hash_config.SetAlgorithm("SHA256").SetProviderType(ProviderType::kSoftware);
    auto hash_result = ctx->CreateHashContext(hash_config);
    if (!hash_result.has_value())
    {
        return Fail(Logger(), "Failed to create hash context (pre-shutdown)");
    }
    auto& hash_ctx = hash_result.value();
    std::array<std::uint8_t, 32U> digest{};
    const auto hash_out = hash_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kInput.data()), kInput.size()},
        {digest.data(), digest.size()});
    if (!hash_out.has_value())
    {
        return Fail(Logger(), "SHA-256 hash failed (pre-shutdown)");
    }
    Logger().LogInfo() << "Pre-shutdown SHA-256: " + ToHex(digest.data(), hash_out.value());

    // Kill the daemon.
    // NOLINTNEXTLINE(cert-env33-c) — showcase deliberately kills the daemon to test the error path.
    const int signal_rc = std::system("/showcases/bin/lifecycle_signal.sh crypto_daemon SIGTERM");
    if (signal_rc != 0)
    {
        Logger().LogWarn() << "lifecycle_signal.sh returned " + std::to_string(signal_rc) +
                                  "; daemon may still be alive — post-shutdown hash may succeed";
    }
    std::this_thread::sleep_for(std::chrono::seconds(2));

    // Post-shutdown: creating or using a hash context should fail.
    auto hash2_result = ctx->CreateHashContext(hash_config);
    if (!hash2_result.has_value())
    {
        Logger().LogInfo() << "Post-shutdown hash context: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*hash2_result.error()));
    }
    else
    {
        auto& hash2_ctx = hash2_result.value();
        std::array<std::uint8_t, 32U> digest2{};
        const auto hash2_out = hash2_ctx->SingleShot(
            {reinterpret_cast<const std::uint8_t*>(kInput.data()), kInput.size()},
            {digest2.data(), digest2.size()});
        if (!hash2_out.has_value())
        {
            Logger().LogInfo() << "Post-shutdown hash: refused with error " +
                                      FormatHex32(static_cast<unsigned int>(*hash2_out.error()));
        }
        else
        {
            Logger().LogInfo() << "Post-shutdown hash: unexpectedly succeeded " +
                                      ToHex(digest2.data(), hash2_out.value());
        }
    }

    return 0;
}
