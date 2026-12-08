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

# Runs the hashing example against the crypto daemon. The showcase CLI waits
# for every app of the showcase, so the daemon must not outlive this script.
# Not "stop": QNX ksh predefines the alias stop='kill -STOP'.

set -eu

SIGNAL=/showcases/bin/lifecycle_signal.sh

stop_crypto() {
  "$SIGNAL" crypto_daemon SIGTERM >/dev/null 2>&1 || true
}
trap stop_crypto EXIT

/showcases/bin/hashing_example
