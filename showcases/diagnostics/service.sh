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

# The diagnostics stack in the foreground: its own launch manager starts the classic diagnostic
# adapter (CDA) and then the OpenSOVD gateway (etc/ holds its configuration) and supervises them.
# The showcase check (check.sh) starts it and stops it again.

set -eu

DATA=/showcases/data/diagnostics

# Whether the host has an IPv4 address besides the loopback one. POSIX has no way to read the
# addresses, so this uses what the image has: ip on Linux images that ship iproute2, ifconfig on
# QNX, and hostname -I on minimal Linux images that have neither.
has_address() {
    if command -v ip >/dev/null 2>&1; then
        ip -4 -o addr show 2>/dev/null | grep -qv ' lo '
    elif command -v ifconfig >/dev/null 2>&1; then
        ifconfig -a 2>/dev/null | awk '$1 == "inet" && $2 != "127.0.0.1" { found = 1 } END { exit !found }'
    else
        [ -n "$(hostname -I 2>/dev/null)" ]
    fi
}

# The CDA finds the ECUs by DoIP broadcast from the address that the host picks for it, and it stops
# at startup without a route for the broadcast ("Network is unreachable"). Wait for an address, as
# the showcase can run right after boot.
for _ in $(seq 1 60); do
    if has_address; then
        break
    fi
    sleep 1
done

cd "$DATA"
exec /usr/bin/launch_manager
