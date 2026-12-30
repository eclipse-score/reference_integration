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

// Key slot queries: GetKeySlotInfo on occupied and empty slots, and persist
// to an already-occupied slot. Prints raw values; the PIT judges them.

#include "score/crypto/config/key_management_context_config.hpp"
#include "score/crypto/config/key_operation_params.hpp"
#include "score/crypto/contexts/i_key_management_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
#include "score/crypto/types/key.hpp"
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
    static auto& logger = score::mw::log::CreateLogger("CKSQ", "crypto key slot queries");
    return logger;
}

const char* SlotStateStr(KeySlotState state)
{
    switch (state)
    {
        case KeySlotState::kEmpty:
            return "empty";
        case KeySlotState::kOccupied:
            return "occupied";
        case KeySlotState::kLocked:
            return "locked";
        default:
            return "unknown";
    }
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

    // --- Query an occupied slot (hmac_rfc4231 is provisioned with key material) ---
    auto occupied_slot = ctx->ResolveResource("hmac_rfc4231", ResourceType::kKeySlot);
    if (!occupied_slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve slot 'hmac_rfc4231'");
    }

    auto occupied_info = key_mgmt->GetKeySlotInfo(occupied_slot.value());
    if (!occupied_info.has_value())
    {
        Logger().LogInfo() << "Occupied slot info: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*occupied_info.error()));
    }
    else
    {
        const auto& info = occupied_info.value();
        Logger().LogInfo() << std::string("Occupied slot state: ") + SlotStateStr(info.state);
        Logger().LogInfo() << "Occupied slot algorithm: " + std::string(info.algorithm.data());
    }

    // --- Query a no-op slot (hmac_rfc4231_no_mac has key but no allowed operations) ---
    auto nomac_slot = ctx->ResolveResource("hmac_rfc4231_no_mac", ResourceType::kKeySlot);
    if (!nomac_slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve slot 'hmac_rfc4231_no_mac'");
    }

    auto nomac_info = key_mgmt->GetKeySlotInfo(nomac_slot.value());
    if (!nomac_info.has_value())
    {
        Logger().LogInfo() << "No-MAC slot info: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*nomac_info.error()));
    }
    else
    {
        const auto& info = nomac_info.value();
        Logger().LogInfo() << std::string("No-MAC slot state: ") + SlotStateStr(info.state);
        Logger().LogInfo() << "No-MAC slot algorithm: " + std::string(info.algorithm.data());
    }

    // --- Persist to an already-occupied slot -> expect kKeySlotOccupied or similar error ---
    GenerateKeyParams gen_params;
    gen_params.SetAlgorithm("HMAC-SHA256").SetPermissions(KeyOperationPermission::kMac);
    auto ephemeral_key = key_mgmt->GenerateKey(gen_params);
    if (!ephemeral_key.has_value())
    {
        return Fail(Logger(), "Failed to generate ephemeral HMAC key");
    }

    auto persist_occupied = key_mgmt->PersistKey(occupied_slot.value(), ephemeral_key.value());
    if (persist_occupied.has_value())
    {
        Logger().LogInfo() << "Persist to occupied slot: unexpectedly succeeded";
    }
    else
    {
        Logger().LogInfo() << "Persist to occupied slot: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*persist_occupied.error()));
    }

    // --- Negative: GetKeySlotInfo on a slot cleared to kEmpty ---
    auto persist_slot = ctx->ResolveResource("persist_test", ResourceType::kKeySlot);
    if (!persist_slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve slot 'persist_test'");
    }

    // Clear the slot to reach kEmpty; it may already be empty from a prior run, which is acceptable.
    auto clear_result = key_mgmt->ClearKey(persist_slot.value());
    if (!clear_result.has_value())
    {
        Logger().LogInfo() << "Clear for empty query: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*clear_result.error()));
    }

    // Query state unconditionally — the slot must be empty whether or not ClearKey succeeded.
    auto empty_info = key_mgmt->GetKeySlotInfo(persist_slot.value());
    if (!empty_info.has_value())
    {
        Logger().LogInfo() << "Empty slot info: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*empty_info.error()));
    }
    else
    {
        Logger().LogInfo() << std::string("Empty slot state: ") + SlotStateStr(empty_info.value().state);
    }

    return 0;
}
