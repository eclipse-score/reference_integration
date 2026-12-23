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

// Persistency showcase app: one process holds KVS instances 0 and 1 open at the same time. Both
// store the same key; instance 0 is incremented by 1 and instance 1 by 10 per run.
// Usage: kvs_multi_store <dir>

#include "score/kvs/kvs.h"
#include "score/kvs/kvs_builder.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <variant>

namespace
{
constexpr const char* kKey{"counter"};

auto Open(const std::string& dir, const std::size_t instance)
{
    return score::kvs::KvsBuilder{instance}
        .WorkingDir(dir)
        .Defaults(score::kvs::KvsDefaults::kIgnored)
        .KvsLoad(score::kvs::KvsLoad::kOptional)
        .Build();
}

// Reads the counter, a missing one is 0. Returns false on a read error.
bool Read(const score::kvs::Kvs& kvs, std::int32_t& counter)
{
    counter = 0;
    const auto exists{kvs.KeyExists(kKey)};
    if (!exists.has_value() || !*exists)
    {
        return exists.has_value();
    }
    const auto value{kvs.GetValue(kKey)};
    if (!value.has_value() || (value->GetType() != score::kvs::KvsValue::Type::kI32))
    {
        return false;
    }
    counter = std::get<std::int32_t>(value->GetValue());
    return true;
}

int Fail(const std::string& what)
{
    std::cout << "[kvs_multi_store] FAILED: " << what << std::endl;
    return EXIT_FAILURE;
}
}  // namespace

int main(int argc, char** argv)
{
    if (argc != 2)
    {
        return Fail("usage: kvs_multi_store <dir>");
    }
    auto first{Open(argv[1], 0U)};
    auto second{Open(argv[1], 1U)};
    if (!first.has_value() || !second.has_value())
    {
        return Fail("open both instances");
    }
    const std::array<score::kvs::Kvs*, 2U> stores{&**first, &**second};
    const std::array<std::int32_t, 2U> steps{1, 10};
    std::array<std::int32_t, 2U> expected{};

    for (std::size_t i{0U}; i < stores.size(); ++i)
    {
        if (!Read(*stores[i], expected[i]))
        {
            return Fail("read stored counter");
        }
        std::cout << "[kvs_multi_store instance=" << i << "] loaded counter=" << expected[i] << std::endl;
        expected[i] += steps[i];
    }
    // Set both before flushing either, so both instances have pending changes at the same time.
    for (std::size_t i{0U}; i < stores.size(); ++i)
    {
        if (!stores[i]->SetValue(kKey, score::kvs::KvsValue{expected[i]}).has_value())
        {
            return Fail("set counter");
        }
    }
    for (std::size_t i{0U}; i < stores.size(); ++i)
    {
        std::int32_t counter{0};
        if (!stores[i]->Flush().has_value() || !Read(*stores[i], counter) || (counter != expected[i]))
        {
            return Fail("store counter of instance " + std::to_string(i));
        }
        std::cout << "[kvs_multi_store instance=" << i << "] stored counter=" << counter << std::endl;
    }
    return EXIT_SUCCESS;
}
