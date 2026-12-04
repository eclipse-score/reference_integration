# Drive Replay Demo

A scripted 40 s highway lap is replayed into a forward collision warning (FCW). All
processes are started and supervised by the S-CORE launch manager; if the FCW hangs or
crashes, the system falls back to a degraded mode and recovers. The FCW takes its
thresholds from the config daemon, drops frames that are too old and chains every
warning into a SHA-256 evidence chain computed by the crypto daemon. Every step is
visible in the DLT log.

https://github.com/user-attachments/assets/7df67adf-c0b0-4d43-af41-b17c786aed3c

*Video (53 s): how the S-CORE modules work together, recorded from a real run.*

## Architecture

```mermaid
flowchart LR
    subgraph target["Target: Raspberry Pi / Linux x86_64"]
        LM["<b>launch_manager</b><br/>score_lifecycle<br/>DLT: LM"]
        subgraph apps["Run Target Drive"]
            RP["<b>replay_app</b><br/>scripted drive<br/>DLT: RPLY"]
            FCW["<b>warn_app</b><br/>forward collision warning<br/>DLT: FCW"]
            SM["<b>drive_state_manager</b><br/>State Manager<br/>DLT: DSM"]
        end
        KVS[("<b>KVS</b><br/>score_persistency")]
        CFG["<b>config_daemon</b><br/>score_config_management<br/>DLT: CFGD"]
        CRY["<b>crypto_daemon</b><br/>score_crypto<br/>DLT: CRYP"]
        DR["<b>datarouter</b><br/>score_logging<br/>DLT daemon"]
    end
    subgraph host["Laptop"]
        CH["Chipmunk / DLT Viewer"]
        BR["viz/foxglove_bridge.py<br/>(optional)"]
        LB["Lichtblick<br/>(optional)"]
    end

    RP -->|"① mw::com event frame<br/>DriveFrame, 20 Hz, score_time stamp"| FCW
    FCW -->|"② heartbeat<br/>alive every 50 ms"| LM
    LM -->|"③ start / stop<br/>per Run Target"| apps
    apps -.->|"④ report_running"| LM
    SM <-->|"⑤ mw::com LmControlService"| LM
    FCW <-->|"⑥ counters, evidence chain"| KVS
    CFG -->|"⑩ mw::com parameter set fcw"| FCW
    FCW <-->|"⑪ SHA-256"| CRY
    apps -->|"⑦ mw::log"| DR
    DR -->|"⑧ DLT, UDP :3490"| host
    apps -.->|"⑨ JSON, UDP :9001"| BR
    BR -->|"WebSocket :8765"| LB
```

The launch manager also starts the `datarouter`, the `config_daemon` and the `crypto_daemon`
(all deployed by the platform, see [deploy/README.md](../../deploy/README.md)) and logs through the
`datarouter` (⑦). Solid arrows are S-CORE interfaces, dotted arrows are lifecycle reports and the
optional visualization feed.

### Information flows

| # | From → to | S-CORE module / API | Transport | Content |
|---|---|---|---|---|
| ① | `replay_app` → `warn_app` | score_communication, `mw::com` skeleton / proxy, service `score/showcases/drive_replay/DriveData` ([drive_data.h](drive_data.h)); score_time `SteadyClock` | shared memory (LoLa) | event `frame`: sequence number, simulation time, position and speed of ego and lead vehicle, scenario phase, publish time from the score_time steady clock. `warn_app` reads the same clock, logs the frame age (`frame age max` in the 0.5 s lines) and does not use frames older than 200 ms |
| ② | `warn_app` → `launch_manager` | score_lifecycle, health monitor (heartbeat monitor 10–2000 ms) and alive supervision | shared memory | alive notifications every 50 ms; none after the injected hang → `Alive Supervision (warn_app) switched to FAILED` |
| ③ | `launch_manager` → all processes | score_lifecycle, launch manager ([configs/launch_manager_config.json](configs/launch_manager_config.json)) | process start / `SIGTERM` | Run Target `Drive` (all processes) or `fallback_run_target` (without `warn_app`) |
| ④ | apps → `launch_manager` | score_lifecycle, lifecycle client `report_running()` | file descriptor from the launch manager | "process is up", completes the Run Target transition |
| ⑤ | `drive_state_manager` ↔ `launch_manager` | score_lifecycle, `ILmControl` over score_communication ([configs/mw_com_config.json](configs/mw_com_config.json)) | shared memory (LoLa) | event `ActivationResult` (Run Target reached, source: initial / request / recovery), method `ActivateRunTarget("Drive")` |
| ⑥ | `warn_app` ↔ KVS | score_persistency, `score::kvs::Kvs`; score_time `SystemClock` | JSON files with hash | `start_count`, `warn_count`, `last_warning_unix_ms` (wall clock of the last warning), `evidence_head`; restored after every restart |
| ⑦ | all processes → `datarouter` | score_logging, `mw::log` (`kConsole\|kRemote`, app ids in `configs/logging*.json`) | shared memory + Unix socket | log messages with app id / context id |
| ⑧ | `datarouter` → laptop | score_logging, datarouter ([deploy/logging/etc](../../deploy/logging/etc)) | DLT over UDP multicast | all logs as DLT, viewed in Chipmunk ([viz/chipmunk_presets.json](viz/chipmunk_presets.json)) or forwarded to Lichtblick |
| ⑨ | apps → bridge (optional, off by default) | none, plain UDP ([viz_link.h](viz_link.h)) | JSON over UDP | `drive` (positions, speeds, gap), `warn` (TTC, level, counters), `system` (Run Target, degraded) |
| ⑩ | `config_daemon` → `warn_app` | score_config_management, `ConfigProvider` (client) and config daemon with the demo JSON plugin ([configs/demo_parameters.json](configs/demo_parameters.json)) | shared memory (LoLa), method `get_parameter_set` | parameter set `fcw`: `warning_ttc_ms` 3000, `critical_ttc_ms` 2000, read at every start of `warn_app`; without the daemon `warn_app` logs a warning and uses built-in values |
| ⑪ | `warn_app` ↔ `crypto_daemon` | score_crypto, `CreateCryptoStack()` → `IHashContext` (SHA-256) | message passing + shared memory | for every new warning: new head = SHA-256(previous head \| warning record with UTC time, TTC and gap); the head is persisted (⑥), so a restarted `warn_app` continues the chain |

Not used yet: the vehicle time of score_time (`VehicleClock`) needs the time daemon and a gPTP
time master, which the images do not provide. The evidence chain is a plain hash chain, not a MAC:
score_crypto keeps ephemeral keys per connection, a key that survives a restart of `warn_app`
needs a key slot in the crypto daemon's configuration.

## Fault handling

If `warn_app` hangs (no more heartbeats) or crashes, the launch manager switches to the
degraded `fallback_run_target`: the drive continues, the collision warning is off. The
state manager requests `Drive` again after 3 s; the restarted `warn_app` restores its
counters from the KVS.

## Run on the target

```sh
# scripted (~65 s, hang after 20 s, crash after 45 s, then stop):
/showcases/bin/cli --examples 'Drive Replay Demo'
# live, until Ctrl-C:
cd /showcases/data/drive_replay && /usr/bin/launch_manager
# inject a fault from a second shell:
/showcases/bin/lifecycle_signal.sh warn_app SIGUSR1   # hang (no more heartbeats)
/showcases/bin/lifecycle_signal.sh warn_app SIGKILL   # crash
```

The launch manager needs POSIX ACL support on `/dev/shm` (alive supervision). Docker Desktop
(linuxkit kernel) does not provide it; Raspberry Pi OS and Ubuntu do.

## Platform integration test

`//platform_integration_tests/drive_replay` (Linux x86_64) runs the scripted showcase and
records its DLT traffic; CI uploads it as artifact `drive-replay-dlt-<sha>`. The test checks
the chain in the trace: drive and warnings (`RPLY`, `FCW`), the thresholds from the config
daemon (`CFGD`), the frame age, every warning appended to the evidence chain, exactly one
supervision failure of `warn_app` and only after the injected hang, two recoveries (`LM`
`fallback_run_target`, `DSM` requesting `Drive`, `LM` `Drive` again) and the restarted
`warn_app` restoring its counters (`start #3, restored warn_count>0`) and continuing the
evidence chain with the head the previous instance left.

## View the trace in Chipmunk

[viz/chipmunk_presets.json](viz/chipmunk_presets.json) is a named preset for
[Chipmunk](https://github.com/esrlabs/chipmunk) 4.x: open `drive_replay.dlt` (CI artifact, or
recorded from `239.255.42.99:3490`), then in the bottom panel *Presets* use *Import named
presets* and apply "S-CORE Drive Replay". It adds

* colored filters that reduce the trace to the story: scenario (grey), warning (yellow),
  critical (red), resolved (green), fault injected (pink), supervision failure / crash (dark red),
  Run Target changes of `LM` (blue), recovery requests of `DSM` (violet), restart with restored
  counters (cyan), thresholds from the config daemon (salmon), warnings appended to the evidence
  chain (light yellow);
* charts from the measurement lines that `RPLY` and `FCW` log every 0.5 s: gap, time to
  collision (capped at 10 s), ego and lead speed, frame age.

## Live visualization in Lichtblick (optional)

The live data feed (⑨) is off by default. Switch it on before starting the launch manager
by writing a destination into `etc/drive_viz_addr` (read by every app at start; the
environment variable `DRIVE_VIZ_ADDR` takes precedence):

```sh
echo 239.255.42.99:9001 > /showcases/data/drive_replay/etc/drive_viz_addr   # multicast
echo <laptop ip>:9001   > /showcases/data/drive_replay/etc/drive_viz_addr   # or unicast
```

On a laptop in the same network, from the repository root (Python >= 3.10):

```sh
pip install -r showcases/drive_replay/viz/requirements.txt
python3 showcases/drive_replay/viz/foxglove_bridge.py --interface <laptop ip>
```

In Lichtblick open the connection `Foxglove WebSocket` -> `ws://127.0.0.1:8765` and import
the layout [viz/lichtblick_layout.json](viz/lichtblick_layout.json), or add the panels:

* 3D panel: topic `/scene`, display frame `ego`
* Plot panel: `/adas/fcw.ttc`, `/drive/frame.gap`, `/drive/frame.ego_kmh`, `/drive/frame.lead_kmh`
* State Transitions panel: `/system/state.run_target`, `/adas/fcw.level`
* Indicator panel: `/system/health.fcw_alive`
* Log panel: topic `/log`: warnings, errors and info events of LM, DSM, RPLY, FCW; the bridge
  drops debug output and the 0.5 s measurement lines, which the plots show instead

`//showcases/drive_replay/viz:foxglove_bridge_test` covers the DLT parser, the log filter and
the 3D scene.
