# Platform integration tests on a QNX aarch64 board

With `--config=itf-qnx-aarch64-board` the platform integration tests run on a QNX 8.0 aarch64 board that boots its own image, reached over SSH.
With `--config=itf-qnx-aarch64` they run in QEMU on the image of this repository instead.
The board needs no image from this repository: each test session brings the platform and the showcases itself.

## Running

```bash
export BOARD_HOST=192.168.2.1        # required
export BOARD_USER=root               # optional, root by default
export BOARD_PASSWORD=               # optional, empty by default
export BOARD_SSH_PORT=22             # optional, 22 by default
export BOARD_DEPLOY_DIR=             # optional, /data/score_pit by default
export BOARD_RUNTIME_DIRS=           # optional, /run by default
export BOARD_DLT_HOST_IP=            # optional, see "DLT tests"
bazel test --config=itf-qnx-aarch64-board //platform_integration_tests:pit
```

`--config=itf-qnx-aarch64-board` builds for `qnx-aarch64`, passes the `BOARD_*` variables to the test and runs one test at a time.
Every PIT is tagged `manual`, so `:all` and `...` select none of them: name the tests or use `:pit`.
The suite skips the tests the board cannot run:

- `drive_replay` and `platform_run` run on Linux only.
- `ssh` checks the hostname and the `qnxuser` account of the QEMU image.

## What a session does on the board

`//runners/board_aarch64` is the ITF target of the board.
Its `board.itf.yaml` names `board_policy.py`, whose `deploy` role reaches these states in order:

1. `deploy.locked`: it takes the board by creating `<deploy dir>.lock`.
   A second session fails with the owner of the lock, and a lock older than two hours is broken.
2. `deploy.unpacked`: it uploads `//runners/board_aarch64:deploy` and unpacks it to the deploy directory, `/data/score_pit` by default.
   The tar holds `//deploy:platform_bundle` and `//showcases:showcases_bundle`.
   It unpacks into `<deploy dir>.new`, which replaces the deploy directory only after a successful unpack.
   It skips the upload when the deploy directory records the SHA-256 of the tar.
3. `deploy.linked`: it stops the processes named like the deploy's executables and removes the links an earlier session left.
   It then links `/showcases` and each `/usr/bin/<name>` of the tar to the unpacked tree with `ln -sP`.
   These process manager links live in memory, so a reboot drops them.
   It routes multicast (`224.0.0.0/4`) out of the interface the SSH session arrives on, unless a multicast route exists, and leaves the route.
   It links each runtime directory the board lacks, such as `/run`, to an emptied directory under `<deploy dir>-runtime`.

After the tests the teardown of the role stops the processes, removes the links the session made and releases the lock.
It goes on after a failing step and reports every failure.

A session fails before linking anything when the board has a file or directory of its own at one of the paths.
It never deletes a deploy directory that the policy did not make.

## DLT tests

`logging:logging_dlt` and `logging:remote_logging` record the DLT multicast group `239.255.42.99:3490` with `dlt-receive` on the test host.
`dlt-receive` joins the group on the host address the board sees as the SSH client, which works when the test host is on the board's network.
A test host that reaches the board through a jump host must relay the group from that network and set `BOARD_DLT_HOST_IP` to the local address it relays to.

## Requirements on the board

- An SSH server that allows the login of `BOARD_USER`, and SFTP.
- A writable deploy directory with room for the unpacked deploy, a second copy while it unpacks and the tar.
- A writable `/data`: the showcases write `/data/kvs_0_0.json` and `/data/diagnostics` outside the deploy directory.
- `tar` with gzip support, `slay`, `readlink`, `date`, `ifconfig`, `route`, `netstat`, `pidin`, `grep`, `timeout` and an `ln` that supports `-P`.
- The shared libraries the QNX images of this repository carry, such as `libc++.so.2` and `libssl.so.3`.
