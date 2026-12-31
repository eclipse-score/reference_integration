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

# Runs one of the persistency (KVS) showcases of persistency.score.json in its own, empty directory.
# Every kvs_tool and kvs_counter call is a new process, so each one reloads what the earlier ones stored.
# Usage: run_persistency_showcase.sh store_load|snapshots|defaults|integrity|multi_app

set -eu

SHOWCASE=$1
DIR=/data/kvs_showcase/$SHOWCASE
DEFAULTS=/showcases/data/persistency/etc

kvs() {
  /showcases/bin/kvs_tool -d "$DIR" "$@"
}

# Arguments: <instance_id>[,<instance_id>...] <iterations> <interval_ms>
counter() {
  /showcases/bin/kvs_counter "$DIR" "$@"
}

store_load() {
  kvs -o setkey -k speed -p 42
  kvs -o setkey -k mode -p eco
  kvs -o setkey -k enabled -p true
  kvs -o setkey -k gears -p '[1,false,"D"]'
  kvs -o setkey -k seat -p '{"height":3,"heated":true}'
  kvs -o listkeys
  kvs -o getkey -k speed
  kvs -o getkey -k mode
  kvs -o removekey -k mode
  kvs -o listkeys
  echo "Persistency store and load: PASSED"
}

snapshots() {
  # Every store keeps the previous state as a snapshot, so after four stores snapshot 2 holds counter=2.
  for value in 1 2 3 4; do
    kvs -o setkey -k counter -p "$value"
  done
  kvs -o snapshotmaxcount
  kvs -o snapshotcount
  kvs -o snapshotrestore -s 2
  kvs -o getkey -k counter
  echo "Persistency snapshots: PASSED"
}

defaults() {
  cp "$DEFAULTS/kvs_0_default.json" "$DEFAULTS/kvs_0_default.hash" "$DIR/"
  kvs -o getkey -k volume
  kvs -o setkey -k volume -p 7
  kvs -o getkey -k volume
  kvs -o reset
  kvs -o getkey -k volume
  kvs -o getkey -k language
  kvs -o getkey -k brightness
  echo "Persistency default values: PASSED"
}

integrity() {
  kvs -o setkey -k speed -p 42
  kvs -o getkvsfilename -s 0
  kvs -o gethashfilename -s 0
  printf ' ' >> "$DIR/kvs_0_0.json"
  if kvs -o getkey -k speed; then
    echo "Persistency integrity check: FAILED (modified KVS file was loaded)"
    exit 1
  fi
  echo "Persistency integrity check: PASSED (modified KVS file rejected)"
}

multi_app() {
  # Two processes store to their own instance at the same time.
  counter 0 5 100 &
  first=$!
  counter 1 3 150 &
  second=$!
  wait "$first"
  wait "$second"
  ls "$DIR"
  counter 0 1 0
  counter 1 1 0
  # Then one process opens two instances together.
  counter 2 2 0
  counter 2,3 1 0
  counter 2,3 1 0
  echo "Persistency multiple apps: PASSED"
}

case $SHOWCASE in
  store_load | snapshots | defaults | integrity | multi_app) ;;
  *)
    echo "unknown persistency showcase: $SHOWCASE"
    exit 1
    ;;
esac

rm -rf "$DIR"
mkdir -p "$DIR"
"$SHOWCASE"
