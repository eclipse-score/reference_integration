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

# The Diagnostics Stack showcase. Like the other showcases, it runs its own launch manager
# (service.sh), which starts the classic diagnostic adapter (CDA) and then the OpenSOVD gateway, and
# stops it again at exit. It checks with the OpenSOVD client that the gateway answers and forwards
# to the CDA: the gateway lists the app of the CDA next to its own. There is no ECU here.
# Prints "diagnostics_check: PASSED" on success.

set -eu

DATA=/showcases/data/diagnostics
CLIENT=/usr/bin/diagnostics/sovd-client
URL=http://127.0.0.1:7690/sovd/v1
LOG_DIR=
launch_manager=
passed=false
# Not "stop": QNX ksh predefines the alias stop='kill -STOP', which breaks the definition.
stop_service() {
  [ -n "$launch_manager" ] || return 0
  kill -s TERM "$launch_manager" 2>/dev/null || true
  wait "$launch_manager" 2>/dev/null || true
}
# Any other exit (an unexpected command failure under set -e) is reported too, with its status.
on_exit() {
  status=$?
  stop_service
  if ! "$passed" && [ "$status" != 0 ] && [ ! -f "${LOG_DIR:-/nonexistent}/failed" ]; then
    echo "diagnostics_check: FAILED: unexpected exit (status $status)"
  fi
}
trap on_exit EXIT

# /data/diagnostics is writable on all images (the CDA keeps its state there). /tmp does not
# work on QNX, where it is /dev/shmem, which cannot hold directories.
mkdir -p /data/diagnostics
LOG_DIR="$(mktemp -d /data/diagnostics/check.XXXXXX)"

fail() {
  : >"$LOG_DIR/failed"
  echo "diagnostics_check: FAILED: $1"
  for log in "$LOG_DIR"/*.log; do
    echo "--- $log"
    tail -n 20 "$log"
  done
  exit 1
}

# Prints the app ids that the gateway lists, one per line. Fails if the gateway does not answer.
# The gateway of the showcase accepts any non-empty development credentials.
list_apps() {
  SOVD_CLIENT_ID=diagnostics-check SOVD_CLIENT_SECRET=test "$CLIENT" list-apps "$URL" 2>>"$LOG_DIR/client.log"
}

# The CDA offers the app sovd2uds, the gateway its own app score-diagnostics: both are listed only
# if the gateway forwards to the CDA.
lists_both_apps() {
  if printf '%s\n' "$1" | grep -qx sovd2uds && printf '%s\n' "$1" | grep -qx score-diagnostics; then
    return 0
  fi
  return 1
}

"$DATA/service.sh" >"$LOG_DIR/service.log" 2>&1 &
launch_manager=$!

# The gateway starts after the CDA, and it can answer with its own app only while the CDA still
# loads the databases: wait until it lists both.
answered=false
apps=
for _ in $(seq 1 120); do
  if apps="$(list_apps)"; then
    answered=true
    if lists_both_apps "$apps"; then
      break
    fi
  fi
  if ! kill -0 "$launch_manager" 2>/dev/null; then
    status=0
    wait "$launch_manager" || status=$?
    launch_manager=
    fail "the launch manager exited (status $status)"
  fi
  sleep 1
done
if ! "$answered"; then
  fail "the gateway does not answer on port 7690"
fi
echo "diagnostics_check: the gateway answers on port 7690"
if ! lists_both_apps "$apps"; then
  fail "the gateway does not list the apps of the CDA next to its own: $apps"
fi
echo "diagnostics_check: the gateway lists the app of the CDA next to its own"

passed=true
echo "diagnostics_check: PASSED"
