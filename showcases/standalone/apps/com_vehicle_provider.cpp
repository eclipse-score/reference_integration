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

// C++ provider of the Vehicle interface used by the Rust mw::com tutorial.
//
// It uses the very same C++ binding (vehicle_gen.h) that the Rust tutorial apps
// drive through the FFI bridge, so the Rust tutorial consumer (chapter 4) can
// consume what this C++ provider sends. It mirrors the Rust producer of chapter 3:
// it offers "/Vehicle/Service1/Instance", sends a fixed number of "left_tire"
// samples once per second with increasing pressure, then stops offering.

#include "score/mw/com/doc/tutorial/rust/common/com-api-gen/vehicle_gen.h"
#include "score/mw/com/runtime.h"
#include "score/mw/com/types.h"
#include "score/string_manipulation/arguments/arguments.h"

#include <chrono>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>

namespace
{
constexpr auto kInstanceSpecifier = "/Vehicle/Service1/Instance";
// The Rust consumer polls 5 times, once per second, after a 1 s start delay;
// sending 8 samples keeps the service offered for its whole receive window.
constexpr std::size_t kSampleCount{8U};
constexpr float kInitialTirePressure{5.0F};
constexpr std::chrono::milliseconds kSendInterval{1000};
}  // namespace

int main(int argc, const char* argv[])
{
    // Takes --service_instance_manifest <path> like the other tutorial apps.
    score::mw::com::runtime::InitializeRuntime(score::string_manipulation::GetArguments(argc, argv));

    auto instance_specifier = score::mw::com::InstanceSpecifier::Create(std::string{kInstanceSpecifier});
    if (!instance_specifier.has_value())
    {
        std::cerr << "Failed to create InstanceSpecifier " << kInstanceSpecifier << std::endl;
        return EXIT_FAILURE;
    }

    auto skeleton_result = score::mw::com::VehicleSkeleton::Create(instance_specifier.value());
    if (!skeleton_result.has_value())
    {
        std::cerr << "Failed to create VehicleSkeleton: " << skeleton_result.error() << std::endl;
        return EXIT_FAILURE;
    }
    auto skeleton = std::move(skeleton_result).value();

    const auto offer_result = skeleton.OfferService();
    if (!offer_result.has_value())
    {
        std::cerr << "Failed to offer the Vehicle service: " << offer_result.error() << std::endl;
        return EXIT_FAILURE;
    }
    std::cout << "C++ provider offered the Vehicle service" << std::endl;

    std::size_t sent{0U};
    for (std::size_t i = 0U; i < kSampleCount; ++i)
    {
        auto sample = skeleton.left_tire.Allocate();
        if (!sample.has_value())
        {
            std::cerr << "Failed to allocate a left_tire sample: " << sample.error() << std::endl;
        }
        else
        {
            const float pressure = kInitialTirePressure + static_cast<float>(i);
            sample.value()->pressure = pressure;
            const auto send_result = skeleton.left_tire.Send(std::move(sample).value());
            if (!send_result.has_value())
            {
                std::cerr << "Failed to send a left_tire sample: " << send_result.error() << std::endl;
            }
            else
            {
                ++sent;
                std::cout << "C++ provider sent tire pressure " << pressure << std::endl;
            }
        }
        std::this_thread::sleep_for(kSendInterval);
    }

    skeleton.StopOfferService();
    std::cout << "C++ provider stopped offering after sending " << sent << " samples" << std::endl;
    return (sent == kSampleCount) ? EXIT_SUCCESS : EXIT_FAILURE;
}
