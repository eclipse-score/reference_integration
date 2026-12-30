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
#include "score/mw/log/logger.h"

#include <charconv>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <fstream>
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

// Log line text is built as one string: mw::log puts a space between streamed arguments, and the showcase
// checks match "counter=<n>" exactly.
const score::mw::log::Logger& Log()
{
    static const score::mw::log::Logger logger{"KVSC"};
    return logger;
}

struct Instance
{
    std::string id;
    std::string tag;
    std::shared_ptr<score::kvs::Kvs> kvs;
    std::int32_t counter;
};

int Fail(const std::string& tag, const std::string& what)
{
    Log().LogError() << (tag + " FAILED: " + what);
    return EXIT_FAILURE;
}

// Parses a whole decimal argument; false on any other text or overflow, so a bad argument prints the usage.
template <typename T>
bool ParseNumber(const std::string& text, T& value)
{
    const auto* const end{text.data() + text.size()};
    const auto result{std::from_chars(text.data(), end, value)};
    return !text.empty() && (result.ec == std::errc{}) && (result.ptr == end);
}

int Usage()
{
    Log().LogError() << "usage: kvs_counter <dir> <instance_id>[,<instance_id>...] <iterations> <interval_ms> "
                        "[--wait-after-flush]";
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
        return Usage();
    }
    const std::string dir{argv[1]};
    long iterations{0};
    long interval_ms{0};
    if (!ParseNumber(argv[3], iterations) || !ParseNumber(argv[4], interval_ms) || (iterations < 0) ||
        (interval_ms < 0))
    {
        return Usage();
    }
    const auto interval{std::chrono::milliseconds{interval_ms}};
    const bool wait_after_flush{argc == 6};
    if (wait_after_flush && (std::string{argv[5]} != "--wait-after-flush"))
    {
        return Usage();
    }
    if (wait_after_flush && (iterations <= 0))
    {
        return Fail("[kvs_counter]", "--wait-after-flush requires a positive iteration count");
    }

    // All instances stay open together until the process ends.
    std::vector<Instance> instances;
    std::istringstream ids{argv[2]};
    for (std::string id; std::getline(ids, id, ',');)
    {
        const std::string tag{"[kvs_counter instance=" + id + "]"};
        std::size_t instance_id{0};
        if (!ParseNumber(id, instance_id))
        {
            return Usage();
        }
        auto built{score::kvs::KvsBuilder{instance_id}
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
    if (instances.empty())
    {
        return Usage();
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
        Log().LogInfo() << (instance.tag + " loaded counter=" + std::to_string(instance.counter));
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
            Log().LogInfo() << (instance.tag + " stored counter=" + std::to_string(instance.counter));
        }
        std::this_thread::sleep_for(interval);
    }

    for (const auto& instance : instances)
    {
        Log().LogInfo() << (instance.tag + " done counter=" + std::to_string(instance.counter));
        const std::string marker_path{dir + "/kvs_counter_" + instance.id};
        if (!WriteMarker(marker_path + (wait_after_flush ? ".ready" : ".done"), instance.counter))
        {
            return Fail(instance.tag, "write completion marker");
        }
        if (wait_after_flush)
        {
            Log().LogInfo() << (instance.tag + " checkpoint ready");
        }
    }
    while (wait_after_flush)
    {
        std::this_thread::sleep_for(std::chrono::seconds{1});
    }
    return EXIT_SUCCESS;
}
