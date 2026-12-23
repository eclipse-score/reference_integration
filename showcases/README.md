# Logging App Demo

This Logging App demonstrates logging using mw::log with all log levels and configured backends (kConsole|kRemote|kFile) enabled.

For remote (DLT) logging, please refer to the following documentation:

[Remote logging](https://github.com/eclipse-score/logging/blob/main/score/datarouter/doc/guideline/dlt_capture_demo.md)

# Drive Replay Demo

A scripted highway drive into a forward collision warning, supervised by the launch
manager: a hanging or crashing warning function is detected, the system falls back to a
degraded mode and recovers, visible step by step in the DLT log. The warning function
takes its thresholds from the config daemon, checks the age of the frames with the
score_time steady clock and chains its warnings with SHA-256 from the crypto daemon. See
[drive_replay/README.md](drive_replay/README.md).

# Simple Lifecycle Demo

The [simple lifecycle showcase](simple_lifecycle/simple_lifecycle.score.json)
uses SIGUSR1 to stop C++ heartbeat reporting, after which the launch manager
kills the app and enters its fallback run target. SIGTERM then shuts down the
launch manager.

Its [configuration](simple_lifecycle/configs/launch_manager_config.json) allows
1-30 heartbeats per 1000 ms window and tolerates one failed window. The apps
normally report every 50 ms (about 20 heartbeats per window). This gives QEMU
scheduling delays more headroom than a 100 ms window without disabling
supervision. Both health-monitor apps use a 1500 ms deadline bound.
The integration test requires the signal script to start before the C++ app's
unexpected termination; a premature supervision failure must not pass as the
intended malfunction.

# Communication Feature Showcases

[standalone/comm_tutorial.score.json](standalone/comm_tutorial.score.json) runs
the C++ mw::com tutorial chapters as one showcase per communication feature.
Each chapter's apps and configs are installed under
`/showcases/data/comm_tutorial/<case>/` (every chapter names its binaries
`provider_app`/`consumer_app`, so they cannot share `/showcases/bin`).
[patches/communication/004-expose-cpp-tutorial-showcases.patch](../patches/communication/004-expose-cpp-tutorial-showcases.patch)
makes the tutorial targets visible to this repository.

| Showcase                                           | Feature                                          | Source                          |
|----------------------------------------------------|--------------------------------------------------|---------------------------------|
| `Communication Method Call Example`                | method, request-driven, bi-directional           | tutorial ch. 8                  |
| `Communication Event Callback Example`             | data notifications (receive handler)             | tutorial ch. 5                  |
| `Communication Field Notification Example`         | fields with update notification                  | tutorial ch. 7                  |
| `Communication Access Control Example`             | ACL per service instance, producer and consumer  | tutorial ch. 10, own configs    |
| `Communication Multi Language Example`             | C++ provider, Rust consumer                      | own provider, Rust ch. 4        |
| `Communication Multiple Service Instances Example` | multiple service instances                       | tutorial ch. 3                  |
| `Communication Queue Sizing Example`               | configurable queues (sample slots)               | tutorial ch. 6                  |
| `Communication Queue Overflow Example`             | configurable queues, rejected oversubscription   | tutorial ch. 6                  |
| `Communication Tracing Example`                    | tracing enabled in `mw_com_config.json`          | tutorial ch. 1, own configs     |

Most tutorial apps run until SIGINT/SIGTERM, but the CLI waits for every app,
so [standalone/com_run_bounded.sh](standalone/com_run_bounded.sh) stops each
one with SIGTERM after a fixed time (and kills it 5 s later if needed). With
`--expect-output <text>` an app passes if it printed `<text>`, however it
ended. This is used for the consumers that access control or slot overflow
must reject; the tutorial consumer rejected by slot overflow does not exit
after SIGTERM.

Notes:

- The showcases run as root, so the access control configs grant uid 0. The
  rejected consumer accepts only provider uid 777, so `allowedProvider` refuses
  the provider. `allowedConsumer` cannot be shown failing here, because root
  bypasses the shared-memory ACLs; that needs the separate uids of tutorial
  ch. 10.
- The multi-language provider
  ([standalone/apps/com_vehicle_provider.cpp](standalone/apps/com_vehicle_provider.cpp))
  uses the same C++ binding of the Vehicle interface (`vehicle_gen.h`) that the
  Rust tutorial apps use through the FFI bridge, with the Rust tutorial config.
- In the tracing showcase mw::com reads the trace filter and sets up the trace
  points of the `message` event (`numberOfIpcTracingSlots` enables tracing for
  the event). The images have no trace daemon to collect the trace, so this
  shows tracing being configured, not a recorded trace.
- The field showcase runs for about 30 s: the provider of tutorial ch. 7 waits
  20 s before its first field update.
- Tutorial ch. 9 (field `Get()`/`Set()`) is not included: its consumer calls
  `Get()` from within an event receive handler, and that call fails with
  `Resource temporarily unavailable`, so it shows no working getter or setter.
- Tutorial ch. 11 (`InstanceIdentifier` passed at runtime) is not included: in
  about one run in three, provider and consumer deadlock (a provider timer
  thread connects back to the consumer while the consumer waits in a method
  call that the provider cannot serve), so the showcase is not reliable.

# S-CORE Platform Run

`/showcases/bin/cli --examples 'S-CORE Platform Run'` starts the launch manager
with [platform_run/launch_manager_config.json](platform_run/launch_manager_config.json).
It starts the datarouter, the platform info service and the config daemon,
then the test applications one after another; each must exit with code 0.
Once all have, the launch manager reaches the run target `PlatformRun` and the
run prints `S-CORE platform run: PASSED`, otherwise `FAILED` (at the latest
after 60 s).

All processes log via mw::log to the console and as DLT through the datarouter
(UDP multicast `239.255.42.99:3490`). The launch manager logs at debug level to
DLT ([platform_run/logging.json](platform_run/logging.json)), including every
process start and termination.

## Config management

The platform deploys the config daemon (`//deploy/config_management`). In the
platform run the launch manager keeps it running as a platform daemon, with
[platform_run/logging_config_daemon.json](platform_run/logging_config_daemon.json)
as its mw::log configuration (app id `CFGD`).

`/showcases/bin/cli --examples 'Config Management Daemon Example'` runs the
deployed daemon on its own: it loads the demo parameters from
`/usr/bin/config_management/etc/demo_parameters.json`, offers them over mw::com
and is stopped with SIGTERM after 10 s. The test
`//platform_integration_tests/config_management` runs this showcase and checks
that the daemon offered its config provider service and loaded the parameters.
The `[Lifecycle client] FD 111 is invalid for kRunning report` error line is
expected there, as the daemon runs without the launch manager.

## Platform integration test

`//platform_integration_tests/platform_run` (Linux x86_64) records the DLT
traffic while the showcase runs; CI uploads it as artifact
`platform-run-dlt-<sha>`. The test requires the `PASSED` line on the console,
no `FAILED` line, and in the DLT trace:

| App id / context | Expected payload                                                            |
|------------------|-----------------------------------------------------------------------------|
| `DR` / `DFLT`    | `successfully completed initialization`                                     |
| `CFGD` / `App`   | `ConfigDaemon:: Run InternalConfigProviderService offered`                  |
| `CFGD` / `DemJ`  | `DemoJson:: Run - Demo parameters loaded`                                   |
| `EXA` / `DFLT`   | `Logging Application DoLogging`                                             |
| `LGGG` / `LOGG`  | `DLT generator finished`                                                    |
| `PINC` / `PINF`  | `platform_info_consumer: S-CORE version check passed`                       |
| `LM` / `LM`      | `Completed the request for Run Target PlatformRun`                          |
| `LM` / `LM`      | per test application: `Component: <app> pid: <n> is ready` and `Component: <app> pid: <n> terminated while starting (expected)` |

It fails on any launch manager warning in the trace (`terminated while … (unexpected)`,
`Problem discovered`, `did not meet its ready condition`).

To add a check, extend `EXPECTED_DLT` or `FORBIDDEN_DLT` in
[test_platform_run.py](../platform_integration_tests/platform_run/test_platform_run.py).
To add a test application, add it to `launch_manager_config.json`, to the
`PlatformRun` run target and to `TEST_APPS`.
