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

// ECDSA-P256-SHA256 sign and verify showcase. Prints raw true/false results;
// the integration test judges them.

#include "score/crypto/config/key_management_context_config.hpp"
#include "score/crypto/config/key_operation_params.hpp"
#include "score/crypto/config/sign_context_config.hpp"
#include "score/crypto/config/verify_signature_context_config.hpp"
#include "score/crypto/contexts/i_key_management_context.hpp"
#include "score/crypto/contexts/i_sign_context.hpp"
#include "score/crypto/contexts/i_verify_signature_context.hpp"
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
using crypto_showcase::ToHex;

namespace
{

constexpr std::string_view kMessage{"Sign this message."};
constexpr std::string_view kTamperedMessage{"Sign THIS message."};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CECS", "crypto ecdsa");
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

    GenerateKeyParams key_params;
    key_params.SetAlgorithm("ECDSA-P256-SHA256")
              .SetPermissions(KeyOperationPermission::kAll)
              .SetPublicKeyPermissions(KeyOperationPermission::kAll);
    auto key_guard_result = key_mgmt->GenerateKey(key_params);
    if (!key_guard_result.has_value())
    {
        return Fail(Logger(), "Failed to generate ECDSA-P256-SHA256 key pair");
    }
    auto key_guard = std::move(key_guard_result).value();

    SignContextConfig sign_config;
    sign_config.SetAlgorithm("ECDSA-P256-SHA256")
               .SetKey(key_guard)
               .SetProviderType(ProviderType::kSoftware);
    auto sign_result = ctx->CreateSignContext(sign_config);
    if (!sign_result.has_value())
    {
        return Fail(Logger(), "Failed to create sign context");
    }
    auto& sign_ctx = sign_result.value();

    const std::size_t sig_size = sign_ctx->GetSignatureSize();
    std::array<std::uint8_t, 128U> sig_buf{};
    if (sig_size > sig_buf.size())
    {
        return Fail(Logger(), "Signature size exceeds buffer");
    }
    const auto sign_out = sign_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()},
        {sig_buf.data(), sig_size});
    if (!sign_out.has_value())
    {
        return Fail(Logger(), "ECDSA signing failed");
    }
    const std::size_t actual_sig_size = sign_out.value();

    Logger().LogInfo() << "Signature size: " + std::to_string(actual_sig_size) + " bytes";
    Logger().LogInfo() << "Signature: " + ToHex(sig_buf.data(), actual_sig_size);

    VerifySignatureContextConfig verify_config;
    verify_config.SetAlgorithm("ECDSA-P256-SHA256")
                 .SetKey(key_guard)
                 .SetProviderType(ProviderType::kSoftware);

    // Verify with the original message — must succeed.
    auto verify_result = ctx->CreateVerifySignatureContext(verify_config);
    if (!verify_result.has_value())
    {
        return Fail(Logger(), "Failed to create verify context");
    }
    auto& verify_ctx = verify_result.value();
    const auto valid = verify_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()},
        {sig_buf.data(), actual_sig_size});
    if (!valid.has_value())
    {
        return Fail(Logger(), "ECDSA verification call failed");
    }
    Logger().LogInfo() << std::string("Valid verification: ") + (valid.value() ? "true" : "false");

    // Verify with a tampered message — must reject.
    auto verify2_result = ctx->CreateVerifySignatureContext(verify_config);
    if (!verify2_result.has_value())
    {
        return Fail(Logger(), "Failed to create second verify context");
    }
    auto& verify2_ctx = verify2_result.value();
    const auto tampered = verify2_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kTamperedMessage.data()), kTamperedMessage.size()},
        {sig_buf.data(), actual_sig_size});
    // Mismatch is a false verdict; a missing value means an unexpected infrastructure failure.
    if (!tampered.has_value())
    {
        return Fail(Logger(), "ECDSA tampered verification call failed");
    }
    Logger().LogInfo() << std::string("Tampered verification: ") + (tampered.value() ? "true" : "false");

    // Negative case: verification with a different key pair must reject the signature.
    GenerateKeyParams key2_params;
    key2_params.SetAlgorithm("ECDSA-P256-SHA256")
              .SetPermissions(KeyOperationPermission::kAll)
              .SetPublicKeyPermissions(KeyOperationPermission::kAll);
    auto key2_guard_result = key_mgmt->GenerateKey(key2_params);
    if (!key2_guard_result.has_value())
    {
        return Fail(Logger(), "Failed to generate second ECDSA-P256-SHA256 key pair");
    }
    auto key2_guard = std::move(key2_guard_result).value();

    VerifySignatureContextConfig wrong_key_config;
    wrong_key_config.SetAlgorithm("ECDSA-P256-SHA256")
                   .SetKey(key2_guard)
                   .SetProviderType(ProviderType::kSoftware);
    auto wrong_key_verify_result = ctx->CreateVerifySignatureContext(wrong_key_config);
    if (!wrong_key_verify_result.has_value())
    {
        return Fail(Logger(), "Failed to create verify context (wrong key)");
    }
    auto& wrong_key_verify_ctx = wrong_key_verify_result.value();
    // Mismatch is a false verdict; a missing value means an unexpected infrastructure failure.
    const auto wrong_key = wrong_key_verify_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()},
        {sig_buf.data(), actual_sig_size});
    if (!wrong_key.has_value())
    {
        return Fail(Logger(), "ECDSA wrong-key verification call failed");
    }
    Logger().LogInfo() << std::string("Wrong-key verification: ") + (wrong_key.value() ? "true" : "false");

    return (valid.value() && !tampered.value() && !wrong_key.value()) ? 0 : 1;
}
