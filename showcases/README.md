# Logging App Demo

This Logging App demonstrates logging using mw::log with all log levels and configured backends (kConsole|kRemote|kFile) enabled.

For remote (DLT) logging, please refer to the following documentation:

[Remote logging](https://github.com/eclipse-score/logging/blob/main/score/datarouter/doc/guideline/dlt_capture_demo.md)

# Persistency (KVS) Showcases

[standalone/persistency.score.json](standalone/persistency.score.json) runs `kvs_tool`
against its own directory under `/data/kvs_showcase/`. Each `kvs_tool` call is a new
process, so every read reloads what earlier calls stored on disk.

| Showcase | Requirements (`feat_req__persistency__…`) | What it shows |
|----------|-------------------------------------------|---------------|
| `Persistency KVS Example` | store_data | `createtestdata` writes typed keys to `/data` |
| `Persistency KVS Store and Load` | store_data, load_data, support_datatype_value | set, list, get and remove keys |
| `Persistency KVS Snapshots` | snapshot_create, snapshot_restore | four stores keep 3 snapshots; snapshot 2 is restored |
| `Persistency KVS Default Values` | default_values, default_value_file, default_value_get, reset_to_default | defaults from [configs/kvs_0_default.json](standalone/configs/kvs_0_default.json); override, then reset |
| `Persistency KVS Integrity Check` | integrity_check | a stored file changed afterwards fails the hash check |
| `Persistency KVS Multiple Apps` | multiple_kvs, multiple_app | two `kvs_counter` (C++) processes write instances 0 and 1 concurrently; each reloads only its own counter |
| `Lifecycle-managed Persistency Recovery` ([combined/lifecycle_persistency](combined/lifecycle_persistency)) | recovery_from_reset, reset_resistant, cpp_rust | launch_manager runs `kvs_counter`; after SIGKILL the fallback run target relaunches it and it continues from the stored counter; Rust `kvs_tool` reads the C++-written KVS |

The defaults file is only loaded together with `kvs_0_default.hash` (adler32,
4 bytes big-endian), which Bazel generates from the JSON. Each showcase prints
`PASSED`; `//platform_integration_tests/persistency` asserts the output and the
files left on the target.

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
supervision. Both health-monitor apps use a 1000 ms deadline bound.
The integration test requires the signal script to start before the C++ app's
unexpected termination; a premature supervision failure must not pass as the
intended malfunction.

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
