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

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <utility>

using namespace score::crypto;

namespace
{

constexpr std::size_t kDraws{4U};
constexpr std::size_t kDrawSize{32U};

}  // namespace

int main()
{
    auto stack_result = CreateCryptoStack();
    if (!stack_result.has_value())
    {
        std::printf("Error: Failed to create crypto stack\n");
        return 1;
    }
    auto stack = std::move(stack_result).value();

    auto ctx_result = stack->CreateCryptoContext();
    if (!ctx_result.has_value())
    {
        std::printf("Error: Failed to create crypto context\n");
        return 1;
    }
    auto ctx = std::move(ctx_result).value();

    // Only the software (OpenSSL) provider offers random generation; the default
    // provider may be one without it.
    RandomContextConfig config;
    config.SetAlgorithm("CTR-DRBG").SetProviderType(ProviderType::kSoftware);
    auto random_result = ctx->CreateRandomContext(config);
    if (!random_result.has_value())
    {
        std::printf("Error: Failed to create random context\n");
        return 1;
    }
    auto random = std::move(random_result).value();

    for (std::size_t draw_index = 0U; draw_index < kDraws; ++draw_index)
    {
        std::array<std::uint8_t, kDrawSize> draw{};
        const auto generated = random->Generate({draw.data(), draw.size()});
        if (!generated.has_value())
        {
            std::printf("Error: Generate failed\n");
            return 1;
        }
        std::printf("Random draw %zu: %zu bytes ", draw_index, generated.value());
        for (const auto byte : draw)
        {
            std::printf("%02x", byte);
        }
        std::printf("\n");
    }
    return 0;
}
