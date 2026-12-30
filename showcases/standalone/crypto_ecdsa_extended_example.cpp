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

// ECDSA-P256-SHA256 extended tests: flipped signature byte, import-then-verify,
// and sign-with-verify-only-key refusal. The PIT judges the printed values.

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
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

constexpr std::string_view kMessage{"Sign this message."};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CECX", "crypto ecdsa extended");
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

    // Generate key pair with full permissions (sign + verify + export).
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

    // Sign the message.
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
    Logger().LogInfo() << "Signature: " + ToHex(sig_buf.data(), actual_sig_size);

    // --- Test 1: Flip one byte of the signature and verify --- must reject.
    std::array<std::uint8_t, 128U> flipped_sig = sig_buf;
    flipped_sig[0] ^= 0x01U;

    VerifySignatureContextConfig verify_config;
    verify_config.SetAlgorithm("ECDSA-P256-SHA256")
                 .SetKey(key_guard)
                 .SetProviderType(ProviderType::kSoftware);

    auto flip_verify_result = ctx->CreateVerifySignatureContext(verify_config);
    if (!flip_verify_result.has_value())
    {
        return Fail(Logger(), "Failed to create verify context (flipped sig)");
    }
    auto& flip_verify_ctx = flip_verify_result.value();
    const auto flipped = flip_verify_ctx->SingleShot(
        {reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()},
        {flipped_sig.data(), actual_sig_size});
    if (!flipped.has_value())
    {
        return Fail(Logger(), "ECDSA flipped-byte verification call failed");
    }
    Logger().LogInfo() << std::string("Flipped-byte verification: ") + (flipped.value() ? "true" : "false");

    // --- Test 2: Export public key, import it, verify with imported key --- must accept.
    // GetExportKeySize and ExportKey may not be supported on all platforms; treat as optional.
    auto export_size_result = key_mgmt->GetExportKeySize(key_guard, FormatType::kDer);
    if (!export_size_result.has_value())
    {
        Logger().LogInfo() << "GetExportKeySize: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*export_size_result.error()));
    }
    else
    {
        const std::size_t export_size = export_size_result.value();
        Logger().LogInfo() << "Export public key size: " + std::to_string(export_size) + " bytes";

        std::array<std::uint8_t, 256U> pub_key_buf{};
        if (export_size > pub_key_buf.size())
        {
            return Fail(Logger(), "Public key export size exceeds buffer");
        }
        auto export_result = key_mgmt->ExportKey(key_guard, {pub_key_buf.data(), export_size}, FormatType::kDer);
        if (!export_result.has_value())
        {
            Logger().LogInfo() << "ExportKey: refused with error " +
                                      FormatHex32(static_cast<unsigned int>(*export_result.error()));
        }
        else
        {
            const std::size_t exported_size = export_result.value();
            Logger().LogInfo() << "Exported public key: " + ToHex(pub_key_buf.data(), exported_size);

            ImportKeyParams import_params;
            import_params.SetKeyData(pub_key_buf.data(), exported_size)
                         .SetFormat(FormatType::kDer)
                         .SetAlgorithm("ECDSA-P256-SHA256")
                         .SetPermissions(KeyOperationPermission::kVerify);
            auto imported_key_result = key_mgmt->ImportKey(import_params);
            if (!imported_key_result.has_value())
            {
                Logger().LogInfo() << "ImportKey: refused with error " +
                                          FormatHex32(static_cast<unsigned int>(*imported_key_result.error()));
            }
            else
            {
                auto imported_key = std::move(imported_key_result).value();

                VerifySignatureContextConfig import_verify_config;
                import_verify_config.SetAlgorithm("ECDSA-P256-SHA256")
                                    .SetKey(imported_key)
                                    .SetProviderType(ProviderType::kSoftware);
                auto import_verify_result = ctx->CreateVerifySignatureContext(import_verify_config);
                if (!import_verify_result.has_value())
                {
                    return Fail(Logger(), "Failed to create verify context (imported key)");
                }
                auto& import_verify_ctx = import_verify_result.value();
                const auto imported_ok = import_verify_ctx->SingleShot(
                    {reinterpret_cast<const std::uint8_t*>(kMessage.data()), kMessage.size()},
                    {sig_buf.data(), actual_sig_size});
                if (!imported_ok.has_value())
                {
                    return Fail(Logger(), "ECDSA imported-key verification call failed");
                }
                Logger().LogInfo() << std::string("Imported-key verification: ") +
                                          (imported_ok.value() ? "true" : "false");
            }
        }
    }

    // --- Test 3: Verify-only key refused for signing ---
    GenerateKeyParams verify_only_params;
    verify_only_params.SetAlgorithm("ECDSA-P256-SHA256")
                      .SetPermissions(KeyOperationPermission::kVerify);
    auto verify_only_key_result = key_mgmt->GenerateKey(verify_only_params);
    if (!verify_only_key_result.has_value())
    {
        return Fail(Logger(), "Failed to generate verify-only ECDSA key");
    }
    auto verify_only_key = std::move(verify_only_key_result).value();

    SignContextConfig bad_sign_config;
    bad_sign_config.SetAlgorithm("ECDSA-P256-SHA256")
                   .SetKey(verify_only_key)
                   .SetProviderType(ProviderType::kSoftware);
    auto bad_sign_result = ctx->CreateSignContext(bad_sign_config);
    if (bad_sign_result.has_value())
    {
        return Fail(Logger(), "Sign context created for verify-only key — permission enforcement failed");
    }
    Logger().LogInfo() << "Sign-with-verify-key: refused with error " +
                              FormatHex32(static_cast<unsigned int>(*bad_sign_result.error()));

    return 0;
}
