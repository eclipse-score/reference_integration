#!/bin/sh
# *******************************************************************************
# Copyright (c) 2026 Contributors to the Eclipse Foundation
#
# See the NOTICE file(s) distributed with this work for additional
# information regarding copyright ownership.
#
# This program and the accompanying materials are made available under the
# terms of the Apache License Version 2.0 which is available at
# https://www.apache.org/licenses/LICENSE-2.0
#
# SPDX-License-Identifier: Apache-2.0
# *******************************************************************************

# Runs the Lifecycle-managed Persistency Recovery showcase. Every step waits for the previous one to
# finish, so a slow flush or recovery delays the later steps instead of being interrupted by them:
# start launch_manager, wait for the checkpoint, SIGKILL the writer, wait for the recovery writer,
# shut launch_manager down, read the KVS back with the Rust kvs_tool.

set -u

DIR=/data/kvs_showcase/lifecycle
LAUNCH_MANAGER=/usr/bin/launch_manager
SIGNAL=/showcases/bin/lifecycle_signal.sh
KVS_TOOL=/showcases/bin/kvs_tool
TIMEOUT_S=30

manager_pid=

# SIGTERMs launch_manager and returns its exit status; it is killed if it does not exit in time.
shut_down_manager() {
  pid=$manager_pid
  manager_pid=
  kill -TERM "$pid" 2>/dev/null
  (sleep "$TIMEOUT_S"; kill -KILL "$pid") >/dev/null 2>&1 &
  watchdog=$!
  wait "$pid"
  status=$?
  kill "$watchdog" 2>/dev/null
  return "$status"
}

# Also on failure: launch_manager must not outlive the showcase.
cleanup() {
  [ -z "$manager_pid" ] || shut_down_manager
}
trap cleanup EXIT

fail() {
  echo "Lifecycle persistency recovery: FAILED: $1"
  exit 1
}

# Fails at once if launch_manager ends while waiting; returns 1 if the file does not appear in time.
wait_for_file() {
  n=0
  while [ ! -f "$1" ]; do
    if ! kill -0 "$manager_pid" 2>/dev/null; then
      pid=$manager_pid
      manager_pid=
      wait "$pid"
      fail "launch_manager ended early with status $?"
    fi
    n=$((n + 1))
    [ "$n" -le "$TIMEOUT_S" ] || return 1
    sleep 1
  done
}

rm -rf "$DIR"
mkdir -p "$DIR" || fail "cannot create $DIR"

"$LAUNCH_MANAGER" &
manager_pid=$!

wait_for_file "$DIR/kvs_counter_0.ready" || fail "KVS checkpoint timed out"
"$SIGNAL" kvs_counter SIGKILL || fail "no KVS writer to kill"
wait_for_file "$DIR/kvs_counter_0.done" || fail "KVS recovery timed out"
shut_down_manager || fail "launch_manager did not shut down cleanly"
echo "Lifecycle persistency recovery: launch_manager exited with 0"

# kvs_tool exits 0 even if it cannot read the value, so the decoded value itself is checked.
readback=$("$KVS_TOOL" -d "$DIR" -o getkey -k counter 2>&1)
status=$?
echo "$readback"
[ "$status" -eq 0 ] || fail "kvs_tool exited with $status"
case $readback in
  *"Key Value: I32(6)"*) ;;
  *) fail "kvs_tool did not read back I32(6)" ;;
esac
echo "Lifecycle persistency recovery: PASSED"
