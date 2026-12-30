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

// HMAC-SHA256 streaming MAC with multi-chunk Update and Verify() method.
// Prints raw values; the PIT judges them.

#include "score/crypto/config/key_management_context_config.hpp"
#include "score/crypto/config/key_operation_params.hpp"
#include "score/crypto/config/mac_context_config.hpp"
#include "score/crypto/contexts/i_key_management_context.hpp"
#include "score/crypto/contexts/i_mac_context.hpp"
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
#include <string_view>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

constexpr std::string_view kChunk1{"Hello, "};
constexpr std::string_view kChunk2{"World!"};
constexpr std::string_view kChunk2Wrong{"WRONG!"};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CMCV", "crypto mac verify");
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

    // Generate ephemeral HMAC-SHA256 key.
    KeyManagementContextConfig key_mgmt_config;
    key_mgmt_config.SetProviderType(ProviderType::kSoftware);
    auto key_mgmt_result = ctx->CreateKeyManagementContext(key_mgmt_config);
    if (!key_mgmt_result.has_value())
    {
        return Fail(Logger(), "Failed to create key management context");
    }
    auto key_mgmt = std::move(key_mgmt_result).value();

    GenerateKeyParams gen_params;
    gen_params.SetAlgorithm("HMAC-SHA256").SetPermissions(KeyOperationPermission::kMac);
    auto key_result = key_mgmt->GenerateKey(gen_params);
    if (!key_result.has_value())
    {
        return Fail(Logger(), "Failed to generate HMAC key");
    }
    auto key = std::move(key_result).value();

    // --- Streaming MAC: Init -> Update(chunk1) -> Update(chunk2) -> Finalize ---
    MacContextConfig mac_config;
    mac_config.SetAlgorithm("HMAC-SHA256")
              .SetKey(key)
              .SetProviderType(ProviderType::kSoftware);
    auto mac_result = ctx->CreateMacContext(mac_config);
    if (!mac_result.has_value())
    {
        return Fail(Logger(), "Failed to create MAC context");
    }
    auto& mac = mac_result.value();

    const std::size_t mac_size = mac->GetMacSize();
    Logger().LogInfo() << "MAC size: " + std::to_string(mac_size) + " bytes";

    if (!mac->Init().has_value())
    {
        return Fail(Logger(), "MAC Init failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk1.data()), kChunk1.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk1 failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk2.data()), kChunk2.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk2 failed");
    }

    std::array<std::uint8_t, 32U> tag{};
    auto finalize_result = mac->Finalize({tag.data(), tag.size()});
    if (!finalize_result.has_value())
    {
        return Fail(Logger(), "MAC Finalize failed");
    }
    Logger().LogInfo() << "Streaming MAC tag: " + ToHex(tag.data(), finalize_result.value());

    // --- Verify correct: same chunks -> Verify(tag) -> true ---
    if (!mac->Reset().has_value())
    {
        return Fail(Logger(), "MAC Reset failed");
    }
    if (!mac->Init().has_value())
    {
        return Fail(Logger(), "MAC Init (verify correct) failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk1.data()), kChunk1.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk1 (verify correct) failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk2.data()), kChunk2.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk2 (verify correct) failed");
    }
    auto verify_ok = mac->Verify({tag.data(), tag.size()});
    if (!verify_ok.has_value())
    {
        Logger().LogInfo() << "Correct MAC Verify: error " + FormatHex32(static_cast<unsigned int>(*verify_ok.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("Correct MAC Verify: ") + (verify_ok.value() ? "true" : "false");
    }

    // --- Verify wrong: chunk1 + wrong chunk -> Verify(tag) -> false ---
    if (!mac->Reset().has_value())
    {
        return Fail(Logger(), "MAC Reset (verify wrong) failed");
    }
    if (!mac->Init().has_value())
    {
        return Fail(Logger(), "MAC Init (verify wrong) failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk1.data()), kChunk1.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk1 (verify wrong) failed");
    }
    if (!mac->Update({reinterpret_cast<const std::uint8_t*>(kChunk2Wrong.data()), kChunk2Wrong.size()}).has_value())
    {
        return Fail(Logger(), "MAC Update chunk2wrong (verify wrong) failed");
    }
    auto verify_bad = mac->Verify({tag.data(), tag.size()});
    if (!verify_bad.has_value())
    {
        Logger().LogInfo() << "Wrong MAC Verify: error " + FormatHex32(static_cast<unsigned int>(*verify_bad.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("Wrong MAC Verify: ") + (verify_bad.value() ? "true" : "false");
    }

    return 0;
}
