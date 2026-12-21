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

// Draws random bytes from the crypto daemon's CTR-DRBG and prints every draw in
// hex. It judges nothing itself: the platform integration test checks the draws.

#include "score/crypto/config/random_context_config.hpp"
#include "score/crypto/contexts/i_random_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
#include "score/mw/log/logger.h"
#include "showcases/standalone/crypto_showcase_helpers.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::ToHex;

namespace
{

constexpr std::size_t kDraws{4U};
constexpr std::size_t kDrawSize{32U};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CRNG", "crypto rng");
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

    // CTR-DRBG requires the software (OpenSSL) provider; the default may lack it.
    RandomContextConfig config;
    config.SetAlgorithm("CTR-DRBG").SetProviderType(ProviderType::kSoftware);
    auto random_result = ctx->CreateRandomContext(config);
    if (!random_result.has_value())
    {
        return Fail(Logger(), "Failed to create random context");
    }
    auto random = std::move(random_result).value();

    for (std::size_t draw_index = 0U; draw_index < kDraws; ++draw_index)
    {
        std::array<std::uint8_t, kDrawSize> draw{};
        const auto generated = random->Generate({draw.data(), draw.size()});
        if (!generated.has_value())
        {
            return Fail(Logger(), "Generate failed");
        }
        Logger().LogInfo() << "Random draw " + std::to_string(draw_index) + ": " +
                                  std::to_string(generated.value()) + " bytes " +
                                  ToHex(draw.data(), draw.size());
    }
    return 0;
}
