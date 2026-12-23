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

# Runs an mw::com tutorial app for a bounded time.
#
# Usage: com_run_bounded.sh [--expect-output <text>] <seconds> <app> [args...]
#
# The C++ tutorial apps run until they receive SIGINT/SIGTERM, but the showcase
# CLI waits for every app to exit. This wrapper sends SIGTERM once <seconds>
# have passed (the apps handle it and shut down), kills the app if it is still
# there 5 s later, and forwards the app's exit status.
#
# With --expect-output the app passes if its output contains <text>, however it
# ended. This is for apps that are expected to be rejected (access control,
# slot overflow) or that do not exit cleanly after doing their part; their
# output is printed once they have ended.

set -u

expected=""
if [ "${1:-}" = "--expect-output" ]; then
  if [ "$#" -lt 2 ]; then
    echo "com_run_bounded: --expect-output needs a text" >&2
    exit 2
  fi
  expected=$2
  shift 2
fi

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 [--expect-output <text>] <seconds> <app> [args...]" >&2
  exit 2
fi

duration=$1
shift
app=$1

log=""
if [ -n "$expected" ]; then
  log="${TMPDIR:-/tmp}/com_run_bounded.$$.log"
  "$@" >"$log" 2>&1 &
else
  "$@" &
fi
pid=$!

elapsed=0
while kill -0 "$pid" 2>/dev/null && [ "$elapsed" -lt "$duration" ]; do
  sleep 1
  elapsed=$((elapsed + 1))
done

if kill -0 "$pid" 2>/dev/null; then
  kill -s TERM "$pid" 2>/dev/null
  grace=0
  while kill -0 "$pid" 2>/dev/null && [ "$grace" -lt 5 ]; do
    sleep 1
    grace=$((grace + 1))
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "com_run_bounded: $app did not stop after SIGTERM, killing it" >&2
    kill -s KILL "$pid" 2>/dev/null
  fi
fi

wait "$pid"
status=$?

if [ -z "$expected" ]; then
  exit "$status"
fi

cat "$log"
if grep -F -q -- "$expected" "$log"; then
  rm -f "$log"
  echo "com_run_bounded: $app showed the expected output (exit status $status)"
  exit 0
fi
rm -f "$log"
echo "com_run_bounded: $app did not print the expected output: $expected" >&2
exit 1
