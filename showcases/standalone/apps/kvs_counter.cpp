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

// Persistency showcase app: opens one or more KVS instances (C++ API), reloads the stored
// "counter" of each, then increments and flushes every counter <iterations> times.
// Usage: kvs_counter <dir> <instance_id>[,<instance_id>...] <iterations> <interval_ms> [--wait-after-flush]
// <iterations> 0 means run until killed.
// After the last flush it writes one marker <dir>/kvs_counter_<instance_id>.done per instance and exits, or with
// --wait-after-flush writes kvs_counter_<instance_id>.ready and waits to be killed.

#include "score/kvs/kvs.h"
#include "score/kvs/kvs_builder.h"

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <variant>
#include <vector>

namespace
{
constexpr const char* kKey{"counter"};

struct Instance
{
    std::string id;
    std::string tag;
    std::shared_ptr<score::kvs::Kvs> kvs;
    std::int32_t counter;
};

int Fail(const std::string& tag, const std::string& what)
{
    std::cout << tag << " FAILED: " << what << std::endl;
    return EXIT_FAILURE;
}

bool WriteMarker(const std::string& path, const std::int32_t counter)
{
    std::ofstream marker{path};
    marker << counter << std::endl;
    marker.close();
    return !marker.fail();
}
}  // namespace

int main(int argc, char** argv)
{
    if ((argc != 5) && (argc != 6))
    {
        std::cout << "usage: kvs_counter <dir> <instance_id>[,<instance_id>...] <iterations> <interval_ms> "
                     "[--wait-after-flush]"
                  << std::endl;
        return EXIT_FAILURE;
    }
    const std::string dir{argv[1]};
    const long iterations{std::stol(argv[3])};
    const auto interval{std::chrono::milliseconds{std::stol(argv[4])}};
    const bool wait_after_flush{argc == 6};
    if (wait_after_flush && ((std::string{argv[5]} != "--wait-after-flush") || (iterations <= 0)))
    {
        return Fail("[kvs_counter]", "--wait-after-flush requires a positive iteration count");
    }

    // All instances stay open together until the process ends.
    std::vector<Instance> instances;
    std::istringstream ids{argv[2]};
    for (std::string id; std::getline(ids, id, ',');)
    {
        const std::string tag{"[kvs_counter instance=" + id + "]"};
        auto built{score::kvs::KvsBuilder{std::stoul(id)}
                       .WorkingDir(dir)
                       .Defaults(score::kvs::KvsDefaults::kIgnored)
                       .KvsLoad(score::kvs::KvsLoad::kOptional)
                       .Build()};
        if (!built.has_value())
        {
            return Fail(tag, "open KVS");
        }
        instances.push_back(Instance{id, tag, std::move(*built), 0});
    }

    for (auto& instance : instances)
    {
        const auto exists{instance.kvs->KeyExists(kKey)};
        if (!exists.has_value())
        {
            return Fail(instance.tag, "check stored counter");
        }
        if (*exists)
        {
            const auto value{instance.kvs->GetValue(kKey)};
            if (!value.has_value() || value->GetType() != score::kvs::KvsValue::Type::kI32)
            {
                return Fail(instance.tag, "read stored counter");
            }
            instance.counter = std::get<std::int32_t>(value->GetValue());
        }
        std::cout << instance.tag << " loaded counter=" << instance.counter << std::endl;
    }

    for (long i{0}; (iterations == 0) || (i < iterations); ++i)
    {
        for (auto& instance : instances)
        {
            ++instance.counter;
            if (!instance.kvs->SetValue(kKey, score::kvs::KvsValue{instance.counter}).has_value() ||
                !instance.kvs->Flush().has_value())
            {
                return Fail(instance.tag, "store counter");
            }
            std::cout << instance.tag << " stored counter=" << instance.counter << std::endl;
        }
        std::this_thread::sleep_for(interval);
    }

    for (const auto& instance : instances)
    {
        std::cout << instance.tag << " done counter=" << instance.counter << std::endl;
        const std::string marker_path{dir + "/kvs_counter_" + instance.id};
        if (!WriteMarker(marker_path + (wait_after_flush ? ".ready" : ".done"), instance.counter))
        {
            return Fail(instance.tag, "write completion marker");
        }
        if (wait_after_flush)
        {
            std::cout << instance.tag << " checkpoint ready" << std::endl;
        }
    }
    while (wait_after_flush)
    {
        std::this_thread::sleep_for(std::chrono::seconds{1});
    }
    return EXIT_SUCCESS;
}
