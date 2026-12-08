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

# The check of the Diagnostics Stack showcase. The showcase starts the classic diagnostic adapter
# (CDA) and the OpenSOVD gateway (diagnostics.score.json). This checks with the OpenSOVD client that
# the gateway answers and forwards to the CDA: the gateway lists the app of the CDA next to its own.
# There is no ECU here. Prints "diagnostics_check: PASSED" on success, and stops the gateway and the
# CDA at the end.

set -u

CLIENT=/usr/bin/diagnostics/sovd-client
SIGNAL=/showcases/bin/lifecycle_signal.sh
URL=http://127.0.0.1:7690/sovd/v1

# Also on failure: the CLI waits for every app of the showcase, so the daemons must not outlive the
# check. Not "stop": QNX ksh predefines the alias stop='kill -STOP', which breaks the definition.
stop_stack() {
  "$SIGNAL" opensovd-gateway SIGTERM >/dev/null 2>&1 || true
  "$SIGNAL" opensovd-cda SIGTERM >/dev/null 2>&1 || true
}
trap stop_stack EXIT

fail() {
  echo "diagnostics_check: FAILED: $1"
  exit 1
}

# Prints the app ids that the gateway lists, one per line. Fails if the gateway does not answer.
# The gateway of the showcase accepts any non-empty development credentials.
list_apps() {
  SOVD_CLIENT_ID=diagnostics-check SOVD_CLIENT_SECRET=test "$CLIENT" list-apps "$URL"
}

# The CDA offers the app sovd2uds, the gateway its own app score-diagnostics: both are listed only
# if the gateway forwards to the CDA.
lists_both_apps() {
  printf '%s\n' "$1" | grep -qx sovd2uds && printf '%s\n' "$1" | grep -qx score-diagnostics
}

# The gateway can answer with its own app only while the CDA still loads the databases: wait until
# it lists both.
answered=false
apps=
for _ in $(seq 1 120); do
  if apps="$(list_apps)"; then
    answered=true
    if lists_both_apps "$apps"; then
      break
    fi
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
echo "diagnostics_check: PASSED"
