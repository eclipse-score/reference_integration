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

// AES-256-CBC round-trip and NIST SP 800-38A F.2.5 KAT. Prints raw hex values;
// the integration test judges them.

#include "score/crypto/config/cipher_context_config.hpp"
#include "score/crypto/config/key_management_context_config.hpp"
#include "score/crypto/config/key_operation_params.hpp"
#include "score/crypto/contexts/i_cipher_context.hpp"
#include "score/crypto/contexts/i_key_management_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
#include "score/mw/log/logger.h"
#include "showcases/standalone/crypto_showcase_helpers.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
#include <string_view>
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

constexpr std::string_view kPlaintext{"Hello, AES-CBC!"};
// All-zeros IV for the ephemeral round-trip; a real application uses a random IV.
constexpr std::array<std::uint8_t, 16U> kIv{};

// NIST SP 800-38A F.2.5 AES-256-CBC test vector.
// Key is provisioned in the 'aes_cbc_nist' slot by the daemon.
constexpr std::array<std::uint8_t, 16U> kNistPlaintext{
    0x6b, 0xc1, 0xbe, 0xe2, 0x2e, 0x40, 0x9f, 0x96,
    0xe9, 0x3d, 0x7e, 0x11, 0x73, 0x93, 0x17, 0x2a};
constexpr std::array<std::uint8_t, 16U> kNistIv{
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CAES", "crypto aes-cbc");
    return logger;
}

void PrintHex(const char* label, const std::uint8_t* data, std::size_t size)
{
    Logger().LogInfo() << std::string(label) + ": " + ToHex(data, size);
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
    key_params.SetAlgorithm("AES-256-CBC").SetPermissions(KeyOperationPermission::kAll);
    auto key_guard_result = key_mgmt->GenerateKey(key_params);
    if (!key_guard_result.has_value())
    {
        return Fail(Logger(), "Failed to generate AES-256-CBC key");
    }
    auto key_guard = std::move(key_guard_result).value();

    // Encrypt.
    CipherContextConfig enc_config;
    enc_config.SetAlgorithm("AES-256-CBC")
              .SetKey(key_guard)
              .SetDirection(CipherDirection::kEncrypt)
              .SetProviderType(ProviderType::kSoftware);
    auto enc_result = ctx->CreateCipherContext(enc_config);
    if (!enc_result.has_value())
    {
        return Fail(Logger(), "Failed to create cipher context (encrypt)");
    }
    auto& enc = enc_result.value();

    std::array<std::uint8_t, 64U> ciphertext_buf{};
    const auto enc_out = enc->SingleShot(
        score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
        {reinterpret_cast<const std::uint8_t*>(kPlaintext.data()), kPlaintext.size()},
        {ciphertext_buf.data(), ciphertext_buf.size()});
    if (!enc_out.has_value())
    {
        return Fail(Logger(), "AES-256-CBC encryption failed");
    }
    const std::size_t ciphertext_size = enc_out.value();

    // Decrypt.
    CipherContextConfig dec_config;
    dec_config.SetAlgorithm("AES-256-CBC")
              .SetKey(key_guard)
              .SetDirection(CipherDirection::kDecrypt)
              .SetProviderType(ProviderType::kSoftware);
    auto dec_result = ctx->CreateCipherContext(dec_config);
    if (!dec_result.has_value())
    {
        return Fail(Logger(), "Failed to create cipher context (decrypt)");
    }
    auto& dec = dec_result.value();

    std::array<std::uint8_t, 64U> decrypted_buf{};
    const auto dec_out = dec->SingleShot(
        score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
        {ciphertext_buf.data(), ciphertext_size},
        {decrypted_buf.data(), decrypted_buf.size()});
    if (!dec_out.has_value())
    {
        return Fail(Logger(), "AES-256-CBC decryption failed");
    }
    const std::size_t decrypted_size = dec_out.value();

    PrintHex("Plaintext", reinterpret_cast<const std::uint8_t*>(kPlaintext.data()), kPlaintext.size());
    Logger().LogInfo() << "Ciphertext size: " + std::to_string(ciphertext_size) + " bytes";
    PrintHex("Ciphertext", ciphertext_buf.data(), ciphertext_size);
    PrintHex("Decrypted", decrypted_buf.data(), decrypted_size);

    const bool round_trip_ok =
        decrypted_size == kPlaintext.size() &&
        std::memcmp(decrypted_buf.data(), kPlaintext.data(), kPlaintext.size()) == 0;

    // Permission enforcement: an encrypt-only key must not create a decrypt context.
    GenerateKeyParams enc_only_params;
    enc_only_params.SetAlgorithm("AES-256-CBC").SetPermissions(KeyOperationPermission::kEncrypt);
    auto enc_only_result = key_mgmt->GenerateKey(enc_only_params);
    if (!enc_only_result.has_value())
    {
        return Fail(Logger(), "Failed to generate encrypt-only AES-256-CBC key");
    }
    auto enc_only_guard = std::move(enc_only_result).value();

    CipherContextConfig wrong_perm_config;
    wrong_perm_config.SetAlgorithm("AES-256-CBC")
                     .SetKey(enc_only_guard)
                     .SetDirection(CipherDirection::kDecrypt)
                     .SetProviderType(ProviderType::kSoftware);
    auto wrong_perm_result = ctx->CreateCipherContext(wrong_perm_config);
    if (wrong_perm_result.has_value())
    {
        return Fail(Logger(), "Decrypt context created for encrypt-only key — permission enforcement failed");
    }
    Logger().LogInfo() << "Encrypt-only key decrypt context: refused with error " +
                              FormatHex32(static_cast<unsigned int>(*wrong_perm_result.error()));

    // NIST SP 800-38A F.2.5 known-answer test: provisioned key, non-zero IV, exact expected ciphertext.
    // With PKCS#7 padding the 16-byte plaintext expands to 32 bytes → 2 ciphertext blocks.
    auto nist_slot = ctx->ResolveResource("aes_cbc_nist", ResourceType::kKeySlot);
    if (!nist_slot.has_value())
    {
        return Fail(Logger(), "Failed to resolve NIST AES-256-CBC key slot");
    }
    auto nist_key = key_mgmt->LoadKey(nist_slot.value());
    if (!nist_key.has_value())
    {
        return Fail(Logger(), "Failed to load NIST AES-256-CBC key");
    }

    CipherContextConfig nist_enc_config;
    nist_enc_config.SetAlgorithm("AES-256-CBC")
                   .SetKey(nist_key.value())
                   .SetDirection(CipherDirection::kEncrypt)
                   .SetProviderType(ProviderType::kSoftware);
    auto nist_enc_result = ctx->CreateCipherContext(nist_enc_config);
    if (!nist_enc_result.has_value())
    {
        return Fail(Logger(), "Failed to create NIST AES-256-CBC cipher context");
    }
    auto& nist_enc = nist_enc_result.value();

    std::array<std::uint8_t, 64U> nist_ct_buf{};
    const auto nist_enc_out = nist_enc->SingleShot(
        score::cpp::span<const std::uint8_t>{kNistIv.data(), kNistIv.size()},
        {kNistPlaintext.data(), kNistPlaintext.size()},
        {nist_ct_buf.data(), nist_ct_buf.size()});
    if (!nist_enc_out.has_value())
    {
        return Fail(Logger(), "NIST AES-256-CBC encryption failed");
    }
    PrintHex("NIST ciphertext", nist_ct_buf.data(), nist_enc_out.value());

    return round_trip_ok ? 0 : 1;
}
