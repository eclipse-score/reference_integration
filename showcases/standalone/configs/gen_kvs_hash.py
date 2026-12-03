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
"""Write the KVS hash file for a KVS JSON file: adler32 of its bytes, 4 bytes big-endian."""

import sys
from pathlib import Path
from zlib import adler32


def main() -> None:
    src, dst = (Path(p) for p in sys.argv[1:3])
    dst.write_bytes(adler32(src.read_bytes()).to_bytes(length=4, byteorder="big"))


if __name__ == "__main__":
    main()
