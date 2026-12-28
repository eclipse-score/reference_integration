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

// Exercises the key management of the crypto daemon and prints what the daemon
// returned at each step. It judges nothing itself: the platform integration
// test checks the printed values against the deployment it ships.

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
#include <optional>
#include <string>
#include <string_view>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

// RFC 4231 test case 1 data; the deployment provisions that test case's key.
constexpr std::string_view kMessage{"Hi There"};

using HmacSha256Tag = std::array<std::uint8_t, 32U>;

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CKMG", "crypto key management");
    return logger;
}

MacContextConfig HmacSha256Config(const CryptoResourceId& key)
{
    MacContextConfig config;
    config.SetAlgorithm("HMAC-SHA256").SetKey(key).SetProviderType(ProviderType::kSoftware);
    return config;
}

std::optional<HmacSha256Tag> ComputeHmacSha256(ICryptoContext& ctx, const CryptoResourceId& key)
{
    auto mac_result = ctx.CreateMacContext(HmacSha256Config(key));
    if (!mac_result.has_value())
    {
        return std::nullopt;
    }
    auto& mac = mac_result.value();
    HmacSha256Tag tag{};
    if (!mac->Init().has_value() ||
        !mac->Update({reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()}).has_value() ||
        !mac->Finalize({tag.data(), tag.size()}).has_value())
    {
        return std::nullopt;
    }
    return tag;
}

void PrintTag(const char* label, const HmacSha256Tag& tag)
{
    Logger().LogInfo() << std::string(label) + ": " + ToHex(tag.data(), tag.size());
}

template <typename Context>
void PrintMacContextOutcome(const char* label, const score::Result<Context>& result)
{
    if (result.has_value())
    {
        Logger().LogInfo() << std::string(label) + ": created";
        return;
    }
    Logger().LogInfo() << std::string(label) + ": refused with error " +
                              FormatHex32(static_cast<unsigned int>(*result.error()));
}

template <typename T>
void PrintResolveOutcome(const char* label, const score::Result<T>& result)
{
    if (result.has_value())
    {
        Logger().LogInfo() << std::string(label) + ": resolved";
    }
    else
    {
        Logger().LogInfo() << std::string(label) + ": refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*result.error()));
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

    // 1. Provisioned key: loaded by application resource name; material stays in the daemon.
    auto slot = ctx->ResolveResource("hmac_rfc4231", ResourceType::kKeySlot);
    if (!slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve key slot 'hmac_rfc4231'");
    }
    auto provisioned_key = key_mgmt->LoadKey(slot.value());
    if (!provisioned_key.has_value())
    {
        return Fail(Logger(), "Failed to load key from slot 'hmac_rfc4231'");
    }
    const auto provisioned_tag = ComputeHmacSha256(*ctx, provisioned_key.value());
    if (!provisioned_tag.has_value())
    {
        return Fail(Logger(), "HMAC-SHA256 with the provisioned key failed");
    }
    PrintTag("Provisioned key HMAC-SHA256", provisioned_tag.value());

    // 1b. Uid policy: uid=1000 mapping refused from uid=0; no-mapping resource also refused.
    PrintResolveOutcome("Other-app resource",
                        ctx->ResolveResource("hmac_rfc4231_other_app", ResourceType::kKeySlot));
    PrintResolveOutcome("Unmapped resource",
                        ctx->ResolveResource("not_mapped", ResourceType::kKeySlot));

    // 2. The same key material through a slot that grants no operations.
    auto no_mac_slot = ctx->ResolveResource("hmac_rfc4231_no_mac", ResourceType::kKeySlot);
    if (!no_mac_slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve key slot 'hmac_rfc4231_no_mac'");
    }
    auto no_mac_key = key_mgmt->LoadKey(no_mac_slot.value());
    if (!no_mac_key.has_value())
    {
        return Fail(Logger(), "Failed to load key from slot 'hmac_rfc4231_no_mac'");
    }
    PrintMacContextOutcome("No-MAC key MAC context",
                           ctx->CreateMacContext(HmacSha256Config(no_mac_key.value())));

    // 3. Generated keys: two independent keys produce different HMACs; key 1 is then released.
    GenerateKeyParams generate_params;
    generate_params.SetAlgorithm("HMAC-SHA256").SetPermissions(KeyOperationPermission::kMac);

    auto generated_key = key_mgmt->GenerateKey(generate_params);
    if (!generated_key.has_value())
    {
        return Fail(Logger(), "Failed to generate an HMAC-SHA256 key");
    }
    const CryptoResourceId generated_id = generated_key.value().Id();
    const auto generated_tag = ComputeHmacSha256(*ctx, generated_id);
    if (!generated_tag.has_value())
    {
        return Fail(Logger(), "HMAC-SHA256 with the generated key failed");
    }
    PrintTag("Generated key HMAC-SHA256", generated_tag.value());

    auto generated_key_2 = key_mgmt->GenerateKey(generate_params);
    if (!generated_key_2.has_value())
    {
        return Fail(Logger(), "Failed to generate a second HMAC-SHA256 key");
    }
    const auto generated_tag_2 = ComputeHmacSha256(*ctx, generated_key_2.value());
    if (!generated_tag_2.has_value())
    {
        return Fail(Logger(), "HMAC-SHA256 with the second generated key failed");
    }
    PrintTag("Generated key 2 HMAC-SHA256", generated_tag_2.value());

    if (!generated_key.value().Release().has_value())
    {
        return Fail(Logger(), "Failed to release the generated key");
    }
    PrintMacContextOutcome("Released key MAC context", ctx->CreateMacContext(HmacSha256Config(generated_id)));
    return 0;
}
