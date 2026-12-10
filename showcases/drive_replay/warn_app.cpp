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

// Forward collision warning: consumes the drive frames via mw::com, drops frames that are too old
// (score_time steady clock), takes its thresholds from the config daemon (score_config_management),
// computes the time to collision, is supervised by the health monitor, keeps its counters in the
// persistency KVS and chains every warning into a SHA-256 evidence chain computed by the crypto
// daemon (score_crypto).
// SIGUSR1 injects a fault: the processing loop hangs and stops sending heartbeats.

#include "showcases/drive_replay/drive_data.h"
#include "showcases/drive_replay/viz_link.h"

#include "score/config_management/config_provider/code/config_provider/builder/details/config_provider_builder_impl.h"
#include "score/crypto/config/hash_context_config.hpp"
#include "score/crypto/contexts/i_hash_context.hpp"
#include "score/crypto/crypto_stack_factory.hpp"
#include "score/kvs/kvs_builder.h"
#include "score/mw/com/runtime.h"
#include "score/mw/log/logger.h"
#include "score/string_manipulation/arguments/arguments.h"
#include "score/time/steady_time/src/steady_clock.h"
#include "score/time/system_time/src/system_clock.h"
#include <score/health_monitor/health_monitor.h>
#include <score/health_monitor/health_monitor_builder.h>
#include <score/health_monitor/heartbeat_monitor.h>
#include <score/health_monitor/heartbeat_monitor_builder.h>
#include <score/health_monitor/tag.h>
#include <score/health_monitor/time_range.h>
#include <score/mw/lifecycle/report_running.h>
#include <score/stop_token.hpp>
#include <score/vector.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <variant>
#include <vector>

namespace
{

using namespace score::showcases::drive_replay;
using namespace std::chrono_literals;

constexpr auto kCycle{50ms};
constexpr auto kMonitorCycle{10ms};
constexpr auto kMinHeartbeatGap{20ms};
constexpr double kDefaultWarningTtcS{3.0};
constexpr double kDefaultCriticalTtcS{2.0};
constexpr double kMinClosingSpeedMps{0.1};
constexpr double kNoCollisionTtcS{99.0};
constexpr std::uint64_t kSummaryEveryFrames{10U};
constexpr double kLoggedTtcCapS{10.0};
constexpr std::int64_t kMaxFrameAgeNs{200'000'000};
constexpr double kNsPerMs{1'000'000.0};
constexpr const char* kDefaultKvsDir{"/tmp/drive_replay/kvs/"};

constexpr std::string_view kFcwParameterSet{"fcw"};
constexpr std::string_view kBufferSizeReportPath{"etc/buffer_size_report.json"};
constexpr auto kConfigTimeout{1500ms};

constexpr auto kCryptoTimeout{200ms};
constexpr std::size_t kSha256Size{32U};
constexpr std::size_t kLoggedDigestChars{16U};
const std::string kEvidenceGenesis(2U * kSha256Size, '0');

volatile std::sig_atomic_t g_stop_requested{0};
volatile std::sig_atomic_t g_hang_requested{0};

extern "C" void HandleSignal(int signal)
{
    if (signal == SIGUSR1)
    {
        g_hang_requested = 1;
    }
    else
    {
        g_stop_requested = 1;
    }
}

enum class WarningLevel : std::uint8_t
{
    kNone = 0U,
    kWarning = 1U,
    kCritical = 2U,
};

const char* LevelName(const WarningLevel level)
{
    switch (level)
    {
        case WarningLevel::kWarning:
            return "WARNING";
        case WarningLevel::kCritical:
            return "CRITICAL";
        case WarningLevel::kNone:
        default:
            return "OK";
    }
}

std::string Fixed(const double value, const int decimals)
{
    std::array<char, 32U> buffer{};
    static_cast<void>(std::snprintf(buffer.data(), buffer.size(), "%.*f", decimals, value));
    return std::string{buffer.data()};
}

std::int64_t ReadCounter(const score::kvs::Kvs& kvs, const std::string_view key)
{
    const auto value = kvs.GetValue(key);
    if (value.has_value() && (value->GetType() == score::kvs::KvsValue::Type::kI64))
    {
        return std::get<std::int64_t>(value->GetValue());
    }
    return 0;
}

void WriteCounter(score::kvs::Kvs& kvs, const std::string_view key, const std::int64_t counter)
{
    static_cast<void>(kvs.SetValue(key, score::kvs::KvsValue{counter}));
    static_cast<void>(kvs.Flush());
}

std::string ReadString(const score::kvs::Kvs& kvs, const std::string_view key)
{
    const auto value = kvs.GetValue(key);
    if (value.has_value() && (value->GetType() == score::kvs::KvsValue::Type::kString))
    {
        return std::get<std::string>(value->GetValue());
    }
    return std::string{};
}

std::string UtcTime(const std::int64_t unix_ms)
{
    const auto seconds = static_cast<std::time_t>(unix_ms / 1000);
    std::tm utc{};
    std::array<char, 40U> buffer{};
    if ((gmtime_r(&seconds, &utc) == nullptr) ||
        (std::strftime(buffer.data(), buffer.size(), "%Y-%m-%dT%H:%M:%S", &utc) == 0U))
    {
        return "unknown";
    }
    std::array<char, 8U> millis{};
    static_cast<void>(std::snprintf(millis.data(), millis.size(), ".%03lldZ", static_cast<long long>(unix_ms % 1000)));
    return std::string{buffer.data()} + millis.data();
}

struct Thresholds
{
    double warning_ttc_s;
    double critical_ttc_s;
};

// Port of the config daemon's service in configs/mw_com_config.json.
struct FcwConfigProviderPort
{
    static constexpr const char* Get()
    {
        return "score/showcases/drive_replay/FcwConfigProvider";
    }
};

// Reads the warning thresholds (parameter set "fcw") from the config daemon of score_config_management.
std::optional<Thresholds> LoadThresholds(score::mw::log::Logger& logger)
{
    score::cpp::stop_source stop_source{};
    score::config_management::config_provider::ConfigProviderBuilderImpl<FcwConfigProviderPort> builder{};
    builder.WithBufferSizeReportPath(kBufferSizeReportPath);
    score::cpp::pmr::vector<std::string_view> parameter_sets{};
    parameter_sets.emplace_back(kFcwParameterSet);
    const auto provider = builder.WithConnectionTimeout(kConfigTimeout)
                              .WithRequiredParameterSets(std::move(parameter_sets))
                              .Build(stop_source.get_token());
    if (provider == nullptr)
    {
        logger.LogWarn() << "no config provider for the config daemon";
        return std::nullopt;
    }
    const auto parameter_set = provider->GetParameterSet(kFcwParameterSet, kConfigTimeout);
    if (!parameter_set.has_value())
    {
        logger.LogWarn() << "parameter set '" + std::string{kFcwParameterSet} +
                                "' not available from the config daemon: " +
                                std::string{parameter_set.error().Message()};
        return std::nullopt;
    }
    const auto warning_ms = parameter_set.value()->GetParameterAs<std::int32_t>("warning_ttc_ms");
    const auto critical_ms = parameter_set.value()->GetParameterAs<std::int32_t>("critical_ttc_ms");
    if (!warning_ms.has_value() || !critical_ms.has_value() || (critical_ms.value() <= 0) ||
        (warning_ms.value() <= critical_ms.value()))
    {
        logger.LogWarn() << "parameter set '" + std::string{kFcwParameterSet} +
                                "' needs 0 < critical_ttc_ms < warning_ttc_ms";
        return std::nullopt;
    }
    return Thresholds{warning_ms.value() / 1000.0, critical_ms.value() / 1000.0};
}

// Opens a SHA-256 context on the crypto daemon of score_crypto; nullptr if the daemon is not reachable.
std::unique_ptr<score::crypto::IHashContext> OpenSha256(score::mw::log::Logger& logger)
{
    score::crypto::CryptoStackConfig stack_config{};
    stack_config.SetDefaultOperationTimeout(kCryptoTimeout);
    auto stack = score::crypto::CreateCryptoStack(stack_config);
    if (!stack.has_value())
    {
        logger.LogWarn() << "crypto daemon not reachable: " + std::string{stack.error().Message()};
        return nullptr;
    }
    auto context = stack.value()->CreateCryptoContext();
    if (!context.has_value())
    {
        logger.LogWarn() << "no crypto context: " + std::string{context.error().Message()};
        return nullptr;
    }
    score::crypto::HashContextConfig hash_config{};
    hash_config.SetAlgorithm(std::string{"SHA256"});
    auto hash = context.value()->CreateHashContext(hash_config);
    if (!hash.has_value())
    {
        logger.LogWarn() << "no SHA-256 context: " + std::string{hash.error().Message()};
        return nullptr;
    }
    return std::move(hash).value();
}

// New head of the evidence chain: SHA-256 over the previous head and the record.
std::optional<std::string> ChainRecord(score::crypto::IHashContext& sha256,
                                       const std::string& head,
                                       const std::string& record)
{
    const std::string chained = head + "|" + record;
    const std::vector<std::uint8_t> input(chained.begin(), chained.end());
    std::array<std::uint8_t, kSha256Size> digest{};
    const auto written = sha256.SingleShot({input.data(), input.size()}, {digest.data(), digest.size()});
    if (!written.has_value() || (written.value() != digest.size()))
    {
        return std::nullopt;
    }
    std::string hex{};
    for (const auto byte : digest)
    {
        std::array<char, 3U> pair{};
        static_cast<void>(std::snprintf(pair.data(), pair.size(), "%02x", static_cast<unsigned int>(byte)));
        hex += pair.data();
    }
    return hex;
}

std::optional<DriveDataProxy> ConnectToDriveData(score::mw::log::Logger& logger)
{
    auto instance_specifier = score::mw::com::InstanceSpecifier::Create(std::string{kDriveDataInstance});
    if (!instance_specifier.has_value())
    {
        logger.LogError() << "invalid instance specifier";
        return std::nullopt;
    }
    bool waiting_reported{false};
    while (g_stop_requested == 0)
    {
        auto handles = DriveDataProxy::FindService(instance_specifier.value());
        if (handles.has_value() && !handles->empty())
        {
            auto proxy = DriveDataProxy::Create(handles->front());
            if (proxy.has_value())
            {
                return std::move(proxy).value();
            }
        }
        if (!waiting_reported)
        {
            logger.LogInfo() << "waiting for service " + std::string{kDriveDataInstance};
            waiting_reported = true;
        }
        std::this_thread::sleep_for(kCycle);
    }
    return std::nullopt;
}

}  // namespace

int main(int argc, const char* argv[])
{
    std::signal(SIGTERM, HandleSignal);
    std::signal(SIGINT, HandleSignal);
    std::signal(SIGUSR1, HandleSignal);

    score::mw::com::runtime::InitializeRuntime(score::string_manipulation::GetArguments(argc, argv));
    auto& logger = score::mw::log::CreateLogger("FCW", "forward collision warning");
    const VizLink viz{};

    const char* kvs_dir = std::getenv("DRIVE_KVS_DIR");
    auto kvs_result = score::kvs::KvsBuilder(0)
                          .Defaults(score::kvs::KvsDefaults::kOptional)
                          .KvsLoad(score::kvs::KvsLoad::kOptional)
                          .WorkingDir((kvs_dir != nullptr) ? kvs_dir : kDefaultKvsDir)
                          .Build();
    if (!kvs_result.has_value())
    {
        logger.LogError() << "cannot open persistency KVS";
        return 1;
    }
    const auto kvs_instance = std::move(kvs_result).value();
    auto& kvs = *kvs_instance;
    const std::int64_t start_count = ReadCounter(kvs, "start_count") + 1;
    std::int64_t warn_count = ReadCounter(kvs, "warn_count");
    std::int64_t last_warning_unix_ms = ReadCounter(kvs, "last_warning_unix_ms");
    std::string evidence_head = ReadString(kvs, "evidence_head");
    WriteCounter(kvs, "start_count", start_count);
    logger.LogInfo() << "started (start #" + std::to_string(start_count) +
                            "), restored warn_count=" + std::to_string(warn_count) +
                            " from persistency (last warning: " +
                            ((warn_count > 0) ? UtcTime(last_warning_unix_ms) : std::string{"none"}) +
                            ", evidence chain head: " +
                            (evidence_head.empty() ? std::string{"none"}
                                                   : evidence_head.substr(0U, kLoggedDigestChars)) +
                            ")";

    const auto configured_thresholds = LoadThresholds(logger);
    const Thresholds thresholds =
        configured_thresholds.value_or(Thresholds{kDefaultWarningTtcS, kDefaultCriticalTtcS});
    const std::string threshold_text = "warning below TTC " + Fixed(thresholds.warning_ttc_s, 1) +
                                       " s, critical below TTC " + Fixed(thresholds.critical_ttc_s, 1) + " s";
    if (configured_thresholds.has_value())
    {
        logger.LogInfo() << "thresholds from config daemon (parameter set " + std::string{kFcwParameterSet} +
                                "): " + threshold_text;
    }
    else
    {
        logger.LogWarn() << "config daemon not available, built-in thresholds: " + threshold_text;
    }

    const auto sha256 = OpenSha256(logger);
    if (sha256 != nullptr)
    {
        logger.LogInfo() << "connected to the crypto daemon, warnings are chained with SHA-256";
    }
    const auto steady_clock = score::time::SteadyClock::GetInstance();
    const auto system_clock = score::time::SystemClock::GetInstance();

    auto proxy = ConnectToDriveData(logger);
    if (!proxy.has_value())
    {
        return (g_stop_requested != 0) ? 0 : 4;
    }
    if (!proxy->frame_.Subscribe(4U).has_value())
    {
        logger.LogError() << "cannot subscribe to drive frames";
        return 5;
    }
    logger.LogInfo() << "connected to " + std::string{kDriveDataInstance} + " via mw::com, subscribed to frames";

    const score::health_monitor::MonitorTag monitor_tag{"fcw_cycle"};
    // Heartbeat range minimum must exceed half the internal cycle; the supervisor cycle must be a multiple of it.
    // Allow time for KVS flushes and scheduling delays without treating them as a hang.
    auto health_monitor_result =
        score::health_monitor::HealthMonitorBuilder{}
            .AddHeartbeatMonitor(monitor_tag,
                                 score::health_monitor::HeartbeatMonitorBuilder{
                                     score::health_monitor::TimeRange{10ms, 2000ms}})
            .WithInternalProcessingCycle(kMonitorCycle)
            .WithSupervisorApiCycle(kCycle)
            .Build();
    if (!health_monitor_result.has_value())
    {
        logger.LogError() << "cannot build health monitor";
        return 2;
    }
    const auto health_monitor = std::move(health_monitor_result).value();
    auto heartbeat_result = health_monitor->GetHeartbeatMonitor(monitor_tag);
    if (!heartbeat_result.has_value())
    {
        logger.LogError() << "cannot get heartbeat monitor";
        return 3;
    }
    const auto heartbeat = std::move(heartbeat_result).value();
    if (!health_monitor->Start().has_value())
    {
        logger.LogError() << "cannot start health monitor";
        return 4;
    }
    score::mw::lifecycle::report_running();
    logger.LogInfo() << "supervised by health monitor: heartbeat every 50 ms, tolerance 2000 ms";

    WarningLevel level{WarningLevel::kNone};
    double episode_min_ttc_s{kNoCollisionTtcS};
    std::optional<std::uint64_t> last_sequence{};
    std::int64_t max_frame_age_ns{0};
    bool stale{false};
    auto next_cycle = std::chrono::steady_clock::now();
    auto last_heartbeat = next_cycle;
    while ((g_stop_requested == 0) && (g_hang_requested == 0))
    {
        next_cycle += kCycle;
        const auto now = std::chrono::steady_clock::now();
        if (next_cycle < now)
        {
            // Running late: skip the missed cycles, a burst of heartbeats would be reported as TooEarly.
            next_cycle = now;
        }
        std::this_thread::sleep_until(std::max(next_cycle, last_heartbeat + kMinHeartbeatGap));
        heartbeat->Heartbeat();
        last_heartbeat = std::chrono::steady_clock::now();

        std::optional<DriveFrame> frame{};
        static_cast<void>(proxy->frame_.GetNewSamples(
            [&frame](score::mw::com::SamplePtr<DriveFrame> sample) noexcept {
                frame = *sample;
            },
            4U));

        if (frame.has_value())
        {
            const std::int64_t age_ns = steady_clock.Now().TimePointNs().count() - frame->publish_steady_ns;
            if (age_ns > kMaxFrameAgeNs)
            {
                if (!stale)
                {
                    logger.LogWarn() << "frame #" + std::to_string(frame->sequence) + " is " +
                                            Fixed(static_cast<double>(age_ns) / kNsPerMs, 0) +
                                            " ms old (limit " + Fixed(static_cast<double>(kMaxFrameAgeNs) / kNsPerMs, 0) +
                                            " ms), stale frames are not used";
                    stale = true;
                }
                frame.reset();
            }
            else
            {
                stale = false;
                max_frame_age_ns = std::max(max_frame_age_ns, age_ns);
            }
        }

        if (frame.has_value())
        {
            const auto sequence = frame->sequence;
            if (!last_sequence.has_value())
            {
                logger.LogInfo() << "first frame #" + std::to_string(sequence) + " received";
            }
            else if (sequence > (*last_sequence + 4U))
            {
                logger.LogWarn() << "frames #" + std::to_string(*last_sequence + 1U) + "..#" +
                                        std::to_string(sequence - 1U) + " missed";
            }
            last_sequence = sequence;

            const double gap_m = frame->lead_position_m - frame->ego_position_m - kVehicleLengthM;
            const double closing_mps = frame->ego_speed_mps - frame->lead_speed_mps;
            const double ttc_s =
                (closing_mps > kMinClosingSpeedMps) ? std::min(gap_m / closing_mps, kNoCollisionTtcS) : kNoCollisionTtcS;
            const WarningLevel new_level = (ttc_s < thresholds.critical_ttc_s)  ? WarningLevel::kCritical
                                           : (ttc_s < thresholds.warning_ttc_s) ? WarningLevel::kWarning
                                                                                : WarningLevel::kNone;
            episode_min_ttc_s = std::min(episode_min_ttc_s, ttc_s);

            if (new_level != level)
            {
                const std::string situation = "TTC " + Fixed(ttc_s, 1) + " s, gap " + Fixed(gap_m, 1) + " m";
                if ((level == WarningLevel::kNone) && (new_level != WarningLevel::kNone))
                {
                    ++warn_count;
                    last_warning_unix_ms = system_clock.Now().TimePointNs().count() / 1'000'000;
                    const std::string record = "warning #" + std::to_string(warn_count) + ", frame #" +
                                               std::to_string(sequence) + ", " + UtcTime(last_warning_unix_ms) +
                                               ", " + situation;
                    std::optional<std::string> new_head{};
                    if (sha256 != nullptr)
                    {
                        new_head = ChainRecord(*sha256,
                                               evidence_head.empty() ? kEvidenceGenesis : evidence_head,
                                               record);
                    }
                    static_cast<void>(kvs.SetValue("warn_count", score::kvs::KvsValue{warn_count}));
                    static_cast<void>(
                        kvs.SetValue("last_warning_unix_ms", score::kvs::KvsValue{last_warning_unix_ms}));
                    if (new_head.has_value())
                    {
                        evidence_head = new_head.value();
                        static_cast<void>(kvs.SetValue("evidence_head", score::kvs::KvsValue{evidence_head}));
                    }
                    static_cast<void>(kvs.Flush());
                    logger.LogWarn() << "frame #" + std::to_string(sequence) + ": FORWARD COLLISION WARNING - " +
                                            situation + " (warning #" + std::to_string(warn_count) + ", persisted)";
                    if (new_head.has_value())
                    {
                        logger.LogInfo() << "warning #" + std::to_string(warn_count) + " at " +
                                                UtcTime(last_warning_unix_ms) + " appended to the evidence chain, SHA-256 " +
                                                evidence_head.substr(0U, kLoggedDigestChars);
                    }
                    else if (sha256 != nullptr)
                    {
                        logger.LogWarn() << "warning #" + std::to_string(warn_count) +
                                                " not appended to the evidence chain, the crypto daemon did not answer";
                    }
                }
                if (new_level == WarningLevel::kCritical)
                {
                    logger.LogWarn() << "frame #" + std::to_string(sequence) + ": CRITICAL, brake now! " + situation;
                }
                if (new_level == WarningLevel::kNone)
                {
                    logger.LogInfo() << "frame #" + std::to_string(sequence) + ": situation resolved (min TTC " +
                                            Fixed(episode_min_ttc_s, 2) + " s)";
                    episode_min_ttc_s = kNoCollisionTtcS;
                }
                level = new_level;
            }
            if ((sequence % kSummaryEveryFrames) == 0U)
            {
                logger.LogInfo() << "frame #" + std::to_string(sequence) + " processed: gap " + Fixed(gap_m, 1) +
                                        " m, closing " + Fixed(closing_mps, 1) + " m/s, TTC " +
                                        Fixed(std::min(ttc_s, kLoggedTtcCapS), 1) + " s, " + LevelName(level) +
                                        ", frame age max " +
                                        Fixed(static_cast<double>(max_frame_age_ns) / kNsPerMs, 1) + " ms";
                max_frame_age_ns = 0;
            }
            logger.LogDebug() << "frame #" + std::to_string(sequence) + " TTC " + Fixed(ttc_s, 2);

            viz.Send("{\"src\":\"FCW\",\"type\":\"warn\",\"seq\":" + std::to_string(sequence) +
                     ",\"ttc\":" + Fixed(ttc_s, 3) + ",\"gap\":" + Fixed(gap_m, 3) +
                     ",\"closing\":" + Fixed(closing_mps, 3) + ",\"level\":\"" + LevelName(level) +
                     "\",\"level_id\":" + std::to_string(static_cast<int>(level)) +
                     ",\"warn_count\":" + std::to_string(warn_count) +
                     ",\"start_count\":" + std::to_string(start_count) + "}");
        }
    }

    if (g_hang_requested != 0)
    {
        logger.LogError() << "FAULT INJECTED: processing loop hangs, no more heartbeats to the health monitor";
        while (g_stop_requested == 0)
        {
            std::this_thread::sleep_for(100ms);
        }
    }

    proxy->frame_.Unsubscribe();
    logger.LogInfo() << "stopped by launch manager";
    return 0;
}
