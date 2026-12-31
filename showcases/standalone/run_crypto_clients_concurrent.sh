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

# Runs all crypto clients given as arguments concurrently (in background) and
# waits for all to finish. Stops the daemon on exit.

set -eu

SIGNAL=/showcases/bin/lifecycle_signal.sh

stop_crypto() {
  "$SIGNAL" crypto_daemon SIGTERM >/dev/null 2>&1 || true
}
trap stop_crypto EXIT

pids=""
for client in "$@"; do
  "$client" &
  pids="$pids $!"
done

failed=0
for pid in $pids; do
  wait "$pid" || failed=1
done

exit $failed
