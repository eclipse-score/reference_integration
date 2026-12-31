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

// AES-256-CBC with varying plaintext lengths (0, 16, 17 bytes) and a corrupted-
// ciphertext negative test. Prints raw values; the PIT judges them.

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
#include <utility>

using namespace score::crypto;
using crypto_showcase::Fail;
using crypto_showcase::FormatHex32;
using crypto_showcase::ToHex;

namespace
{

constexpr std::array<std::uint8_t, 16U> kIv{};

// 16-byte plaintext: exactly one AES block.
constexpr std::array<std::uint8_t, 16U> kPlain16{
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f};

// 17-byte plaintext: one block + one byte.
constexpr std::array<std::uint8_t, 17U> kPlain17{
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f,
    0x10};

score::mw::log::Logger& Logger()
{
    static auto& logger = score::mw::log::CreateLogger("CACL", "crypto aes-cbc lengths");
    return logger;
}

bool EncryptDecryptRoundTrip(ICryptoContext& ctx,
                             const CryptoResourceId& key,
                             const char* label,
                             const std::uint8_t* plain_data,
                             std::size_t plain_size)
{
    CipherContextConfig enc_config;
    enc_config.SetAlgorithm("AES-256-CBC")
              .SetKey(key)
              .SetDirection(CipherDirection::kEncrypt)
              .SetProviderType(ProviderType::kSoftware);
    auto enc_result = ctx.CreateCipherContext(enc_config);
    if (!enc_result.has_value())
    {
        return static_cast<bool>(Fail(Logger(), "Failed to create cipher context (encrypt)"));
    }
    auto& enc = enc_result.value();

    std::array<std::uint8_t, 64U> ct_buf{};
    const auto enc_out = enc->SingleShot(
        score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
        {plain_data, plain_size},
        {ct_buf.data(), ct_buf.size()});
    if (!enc_out.has_value())
    {
        return static_cast<bool>(Fail(Logger(), "AES-256-CBC encryption failed"));
    }
    const std::size_t ct_size = enc_out.value();

    CipherContextConfig dec_config;
    dec_config.SetAlgorithm("AES-256-CBC")
              .SetKey(key)
              .SetDirection(CipherDirection::kDecrypt)
              .SetProviderType(ProviderType::kSoftware);
    auto dec_result = ctx.CreateCipherContext(dec_config);
    if (!dec_result.has_value())
    {
        return static_cast<bool>(Fail(Logger(), "Failed to create cipher context (decrypt)"));
    }
    auto& dec = dec_result.value();

    std::array<std::uint8_t, 64U> pt_buf{};
    const auto dec_out = dec->SingleShot(
        score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
        {ct_buf.data(), ct_size},
        {pt_buf.data(), pt_buf.size()});
    if (!dec_out.has_value())
    {
        return static_cast<bool>(Fail(Logger(), "AES-256-CBC decryption failed"));
    }
    const std::size_t pt_size = dec_out.value();

    const bool match = (pt_size == plain_size) &&
                       (plain_size == 0U || std::memcmp(pt_buf.data(), plain_data, plain_size) == 0);

    Logger().LogInfo() << std::string(label) + " plaintext size: " + std::to_string(plain_size);
    Logger().LogInfo() << std::string(label) + " ciphertext size: " + std::to_string(ct_size);
    Logger().LogInfo() << std::string(label) + " round-trip: " + (match ? "true" : "false");
    if (plain_size > 0U)
    {
        Logger().LogInfo() << std::string(label) + " plaintext: " + ToHex(plain_data, plain_size);
        Logger().LogInfo() << std::string(label) + " decrypted: " + ToHex(pt_buf.data(), pt_size);
    }
    return match;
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

    bool all_ok = true;
    all_ok &= EncryptDecryptRoundTrip(*ctx, key_guard, "Empty", kPlain16.data(), 0U);
    all_ok &= EncryptDecryptRoundTrip(*ctx, key_guard, "Block", kPlain16.data(), kPlain16.size());
    all_ok &= EncryptDecryptRoundTrip(*ctx, key_guard, "Block+1", kPlain17.data(), kPlain17.size());

    // --- Negative: decrypting a bit-flipped ciphertext should produce wrong output ---
    {
        CipherContextConfig enc_neg_config;
        enc_neg_config.SetAlgorithm("AES-256-CBC")
                      .SetKey(key_guard)
                      .SetDirection(CipherDirection::kEncrypt)
                      .SetProviderType(ProviderType::kSoftware);
        auto enc_neg_result = ctx->CreateCipherContext(enc_neg_config);
        if (!enc_neg_result.has_value())
        {
            return Fail(Logger(), "Failed to create cipher context for corruption test");
        }
        auto& enc_neg = enc_neg_result.value();

        std::array<std::uint8_t, 64U> ct_neg{};
        const auto enc_neg_out = enc_neg->SingleShot(
            score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
            {kPlain16.data(), kPlain16.size()},
            {ct_neg.data(), ct_neg.size()});
        if (!enc_neg_out.has_value())
        {
            return Fail(Logger(), "Encryption failed in corruption test");
        }
        const std::size_t ct_neg_size = enc_neg_out.value();

        ct_neg[0] ^= 0xFFU;  // flip first byte of ciphertext

        CipherContextConfig dec_neg_config;
        dec_neg_config.SetAlgorithm("AES-256-CBC")
                      .SetKey(key_guard)
                      .SetDirection(CipherDirection::kDecrypt)
                      .SetProviderType(ProviderType::kSoftware);
        auto dec_neg_result = ctx->CreateCipherContext(dec_neg_config);
        if (!dec_neg_result.has_value())
        {
            return Fail(Logger(), "Failed to create cipher context for corruption test (decrypt)");
        }
        auto& dec_neg = dec_neg_result.value();

        std::array<std::uint8_t, 64U> pt_neg{};
        const auto dec_neg_out = dec_neg->SingleShot(
            score::cpp::span<const std::uint8_t>{kIv.data(), kIv.size()},
            {ct_neg.data(), ct_neg_size},
            {pt_neg.data(), pt_neg.size()});
        if (!dec_neg_out.has_value())
        {
            // Padding validation failure is a valid negative outcome
            Logger().LogInfo() << "Corrupted ciphertext: decryption refused with error " +
                                      FormatHex32(static_cast<unsigned int>(*dec_neg_out.error()));
        }
        else
        {
            const bool match =
                (dec_neg_out.value() == kPlain16.size()) &&
                (std::memcmp(pt_neg.data(), kPlain16.data(), kPlain16.size()) == 0);
            Logger().LogInfo() << "Corrupted ciphertext match: " + std::string(match ? "true" : "false");
        }
    }

    return all_ok ? 0 : 1;
}
