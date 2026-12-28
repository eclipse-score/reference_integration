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

#ifndef SHOWCASES_STANDALONE_CRYPTO_SHOWCASE_HELPERS_HPP
#define SHOWCASES_STANDALONE_CRYPTO_SHOWCASE_HELPERS_HPP

#include "score/mw/log/logger.h"

#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <string>

namespace crypto_showcase
{

inline std::string ToHex(const std::uint8_t* data, std::size_t size)
{
    static const char kHex[] = "0123456789abcdef";
    std::string result;
    result.reserve(size * 2U);
    for (std::size_t i = 0U; i < size; ++i)
    {
        result += kHex[(data[i] >> 4U) & 0x0FU];
        result += kHex[data[i] & 0x0FU];
    }
    return result;
}

inline std::string FormatHex32(unsigned int value)
{
    std::ostringstream oss;
    oss << "0x" << std::hex << std::setfill('0') << std::setw(8) << value;
    return oss.str();
}

inline int Fail(score::mw::log::Logger& logger, const char* step)
{
    logger.LogError() << std::string("Error: ") + step;
    return 1;
}

}  // namespace crypto_showcase

#endif  // SHOWCASES_STANDALONE_CRYPTO_SHOWCASE_HELPERS_HPP
