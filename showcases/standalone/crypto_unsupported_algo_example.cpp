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

// Requests unsupported algorithms and prints the error codes the daemon returns.
// The PIT judges the printed values.

#include "score/crypto/config/hash_context_config.hpp"
#include "score/crypto/config/key_management_context_config.hpp"
#include "score/crypto/config/key_operation_params.hpp"
#include "score/crypto/contexts/i_hash_context.hpp"
#include "score/crypto/contexts/i_key_management_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/crypto/i_crypto_context.hpp"
#include "score/crypto/i_crypto_stack.hpp"
#include "score/crypto/types/common.hpp"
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
    static auto& logger = score::mw::log::CreateLogger("CUNS", "crypto unsupported algo");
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

    // Unsupported hash algorithm.
    HashContextConfig bad_hash_config;
    bad_hash_config.SetAlgorithm("BOGUS-HASH-512")
                   .SetProviderType(ProviderType::kSoftware);
    auto bad_hash_result = ctx->CreateHashContext(bad_hash_config);
    if (bad_hash_result.has_value())
    {
        Logger().LogInfo() << "Unsupported hash: unexpectedly created";
    }
    else
    {
        Logger().LogInfo() << "Unsupported hash: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*bad_hash_result.error()));
    }

    // Unsupported key generation algorithm.
    KeyManagementContextConfig key_mgmt_config;
    key_mgmt_config.SetProviderType(ProviderType::kSoftware);
    auto key_mgmt_result = ctx->CreateKeyManagementContext(key_mgmt_config);
    if (!key_mgmt_result.has_value())
    {
        return Fail(Logger(), "Failed to create key management context");
    }
    auto key_mgmt = std::move(key_mgmt_result).value();

    GenerateKeyParams bad_gen_params;
    bad_gen_params.SetAlgorithm("BOGUS-256").SetPermissions(KeyOperationPermission::kAll);
    auto bad_gen_result = key_mgmt->GenerateKey(bad_gen_params);
    if (bad_gen_result.has_value())
    {
        Logger().LogInfo() << "Unsupported keygen: unexpectedly created";
    }
    else
    {
        Logger().LogInfo() << "Unsupported keygen: refused with error " +
                                  FormatHex32(static_cast<unsigned int>(*bad_gen_result.error()));
    }

    return 0;
}
