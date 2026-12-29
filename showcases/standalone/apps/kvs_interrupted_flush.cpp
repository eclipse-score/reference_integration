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

// Persistency test app: stores "counter" in KVS instance 0 and is killed by SIGKILL inside Flush(),
// after the given number of file renames. Flush() moves files only by renaming them, so the renames
// are the points where the files on disk change. With more renames than Flush() makes, it completes.
// Usage: kvs_interrupted_flush <dir> <counter> <renames_before_kill>

#include "score/kvs/kvs.h"
#include "score/kvs/kvs_builder.h"
#include "score/os/stdio.h"
#include "score/os/stdio_impl.h"

#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <string>

namespace
{
// Forwards to the OS, but kills the process instead of making the rename after the allowed ones.
class KillingStdio final : public score::os::Stdio
{
  public:
    explicit KillingStdio(const long renames_before_kill) : remaining_{renames_before_kill} {}

    score::cpp::expected_blank<score::os::Error> rename(const char* const oldname,
                                                        const char* const newname) const noexcept override
    {
        if (remaining_ == 0)
        {
            std::cout << "[kvs_interrupted_flush] killed before rename to " << newname << std::endl;
            static_cast<void>(std::raise(SIGKILL));
        }
        --remaining_;
        return os_.rename(oldname, newname);
    }
    score::cpp::expected<FILE*, score::os::Error> fopen(const char* const filename,
                                                        const char* const mode) const noexcept override
    {
        return os_.fopen(filename, mode);
    }
    score::cpp::expected_blank<score::os::Error> fclose(FILE* const stream) const noexcept override
    {
        return os_.fclose(stream);
    }
    score::cpp::expected_blank<score::os::Error> remove(const char* const pathname) const noexcept override
    {
        return os_.remove(pathname);
    }
    score::cpp::expected<FILE*, score::os::Error> popen(const char* const filename,
                                                        const char* const mode) const noexcept override
    {
        return os_.popen(filename, mode);
    }
    score::cpp::expected<std::int32_t, score::os::Error> pclose(FILE* const stream) const noexcept override
    {
        return os_.pclose(stream);
    }
    score::cpp::expected<std::int32_t, score::os::Error> fileno(FILE* const stream) const noexcept override
    {
        return os_.fileno(stream);
    }

  private:
    score::os::StdioImpl os_{};
    mutable long remaining_;
};

int Fail(const std::string& what)
{
    std::cout << "[kvs_interrupted_flush] FAILED: " << what << std::endl;
    return EXIT_FAILURE;
}
}  // namespace

int main(int argc, char** argv)
{
    if (argc != 4)
    {
        return Fail("usage: kvs_interrupted_flush <dir> <counter> <renames_before_kill>");
    }
    const auto counter{static_cast<std::int32_t>(std::stol(argv[2]))};
    auto built{score::kvs::KvsBuilder{0U}
                   .WorkingDir(argv[1])
                   .Defaults(score::kvs::KvsDefaults::kIgnored)
                   .KvsLoad(score::kvs::KvsLoad::kRequired)
                   .Build()};
    if (!built.has_value() || !(*built)->SetValue("counter", score::kvs::KvsValue{counter}).has_value())
    {
        return Fail("open KVS and set counter");
    }

    score::os::MockGuard<KillingStdio, score::os::Stdio> killer{std::stol(argv[3])};
    if (!(*built)->Flush().has_value())
    {
        return Fail("flush");
    }
    std::cout << "[kvs_interrupted_flush] flush completed" << std::endl;
    return EXIT_SUCCESS;
}
