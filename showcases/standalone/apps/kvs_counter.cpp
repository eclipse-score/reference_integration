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

// Persistency showcase app: opens one KVS instance (C++ API), reloads the stored
// "counter", then increments and flushes it <iterations> times.
// Usage: kvs_counter <dir> <instance_id> <iterations> <interval_ms>
// <iterations> 0 means run until killed.

#include "score/kvs/kvs.h"
#include "score/kvs/kvs_builder.h"

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>
#include <variant>

namespace
{
constexpr const char* kKey{"counter"};

int Fail(const std::string& tag, const std::string& what)
{
    std::cout << tag << " FAILED: " << what << std::endl;
    return EXIT_FAILURE;
}
}  // namespace

int main(int argc, char** argv)
{
    if (argc != 5)
    {
        std::cout << "usage: kvs_counter <dir> <instance_id> <iterations> <interval_ms>" << std::endl;
        return EXIT_FAILURE;
    }
    const std::string dir{argv[1]};
    const std::size_t instance{std::stoul(argv[2])};
    const long iterations{std::stol(argv[3])};
    const auto interval{std::chrono::milliseconds{std::stol(argv[4])}};
    const std::string tag{"[kvs_counter instance=" + std::to_string(instance) + "]"};

    auto built{score::kvs::KvsBuilder{instance}
                   .WorkingDir(dir)
                   .Defaults(score::kvs::KvsDefaults::kIgnored)
                   .KvsLoad(score::kvs::KvsLoad::kOptional)
                   .Build()};
    if (!built.has_value())
    {
        return Fail(tag, "open KVS");
    }
    auto& kvs{**built};

    std::int32_t counter{0};
    const auto exists{kvs.KeyExists(kKey)};
    if (exists.has_value() && *exists)
    {
        const auto value{kvs.GetValue(kKey)};
        if (!value.has_value() || value->GetType() != score::kvs::KvsValue::Type::kI32)
        {
            return Fail(tag, "read stored counter");
        }
        counter = std::get<std::int32_t>(value->GetValue());
    }
    std::cout << tag << " loaded counter=" << counter << std::endl;

    for (long i{0}; (iterations == 0) || (i < iterations); ++i)
    {
        ++counter;
        if (!kvs.SetValue(kKey, score::kvs::KvsValue{counter}).has_value() || !kvs.Flush().has_value())
        {
            return Fail(tag, "store counter");
        }
        std::cout << tag << " stored counter=" << counter << std::endl;
        std::this_thread::sleep_for(interval);
    }
    std::cout << tag << " done counter=" << counter << std::endl;
    return EXIT_SUCCESS;
}
