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

// Key persistence: generate, persist to slot, load, use, clear, and verify
// the cleared slot refuses a load. Prints raw values; the PIT judges them.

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

constexpr std::string_view kMessage{"Persistence test payload"};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CKPS", "crypto key persistence");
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

    KeyManagementContextConfig key_mgmt_config;
    key_mgmt_config.SetProviderType(ProviderType::kSoftware);
    auto key_mgmt_result = ctx->CreateKeyManagementContext(key_mgmt_config);
    if (!key_mgmt_result.has_value())
    {
        return Fail(Logger(), "Failed to create key management context");
    }
    auto key_mgmt = std::move(key_mgmt_result).value();

    // Resolve the writable slot configured in the daemon.
    auto slot = ctx->ResolveResource("persist_test", ResourceType::kKeySlot);
    if (!slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve key slot 'persist_test'");
    }

    // Generate an ephemeral HMAC key.
    GenerateKeyParams gen_params;
    gen_params.SetAlgorithm("HMAC-SHA256").SetPermissions(KeyOperationPermission::kMac);
    auto ephemeral_key = key_mgmt->GenerateKey(gen_params);
    if (!ephemeral_key.has_value())
    {
        return Fail(Logger(), "Failed to generate ephemeral HMAC key");
    }

    // Compute HMAC with the ephemeral key.
    MacContextConfig mac_config;
    mac_config.SetAlgorithm("HMAC-SHA256")
              .SetKey(ephemeral_key.value())
              .SetProviderType(ProviderType::kSoftware);
    auto mac_result = ctx->CreateMacContext(mac_config);
    if (!mac_result.has_value())
    {
        return Fail(Logger(), "Failed to create MAC context (ephemeral key)");
    }
    auto& mac = mac_result.value();
    std::array<std::uint8_t, 32U> tag{};
    if (!mac->Init().has_value() ||
        !mac->Update({reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()}).has_value() ||
        !mac->Finalize({tag.data(), tag.size()}).has_value())
    {
        return Fail(Logger(), "HMAC with ephemeral key failed");
    }
    Logger().LogInfo() << "Ephemeral key HMAC: " + ToHex(tag.data(), tag.size());

    // Persist the ephemeral key to the slot.
    auto persist_result = key_mgmt->PersistKey(slot.value(), ephemeral_key.value());
    if (!persist_result.has_value())
    {
        Logger().LogInfo() << "PersistKey: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*persist_result.error()));
        return 0;
    }
    Logger().LogInfo() << "PersistKey: success";

    // Load from the slot and compute HMAC — must match the ephemeral key's HMAC.
    auto loaded_key = key_mgmt->LoadKey(slot.value());
    if (!loaded_key.has_value())
    {
        return Fail(Logger(), "Failed to load key from persisted slot");
    }
    MacContextConfig loaded_mac_config;
    loaded_mac_config.SetAlgorithm("HMAC-SHA256")
                     .SetKey(loaded_key.value())
                     .SetProviderType(ProviderType::kSoftware);
    auto loaded_mac_result = ctx->CreateMacContext(loaded_mac_config);
    if (!loaded_mac_result.has_value())
    {
        return Fail(Logger(), "Failed to create MAC context (loaded key)");
    }
    auto& loaded_mac = loaded_mac_result.value();
    std::array<std::uint8_t, 32U> loaded_tag{};
    if (!loaded_mac->Init().has_value() ||
        !loaded_mac->Update({reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()}).has_value() ||
        !loaded_mac->Finalize({loaded_tag.data(), loaded_tag.size()}).has_value())
    {
        return Fail(Logger(), "HMAC with loaded key failed");
    }
    Logger().LogInfo() << "Loaded key HMAC: " + ToHex(loaded_tag.data(), loaded_tag.size());

    // Clear the slot.
    auto clear_result = key_mgmt->ClearKey(slot.value());
    if (!clear_result.has_value())
    {
        Logger().LogInfo() << "ClearKey: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*clear_result.error()));
        return 0;
    }
    Logger().LogInfo() << "ClearKey: success";

    // Try to load from the cleared slot — must fail.
    auto cleared_load = key_mgmt->LoadKey(slot.value());
    if (cleared_load.has_value())
    {
        Logger().LogInfo() << "Cleared slot LoadKey: unexpectedly succeeded";
    }
    else
    {
        Logger().LogInfo() << "Cleared slot LoadKey: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*cleared_load.error()));
    }

    return 0;
}
