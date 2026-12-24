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
"""Host test support for showcase shell scripts: runs a script with fakes for the target binaries."""

import shutil
import subprocess
from pathlib import Path


class ScriptSandbox:
    """A directory with fake executables and a PATH that only holds the given host tools."""

    def __init__(self, root: Path, tools):
        self.root = root
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for tool in tools:
            path = shutil.which(tool)
            assert path, f"host tool {tool} is not installed"
            (bin_dir / tool).symlink_to(path)
        self.env = {"PATH": str(bin_dir), "HOME": str(root)}

    def write_executable(self, name: str, content: str) -> Path:
        """Writes a /bin/sh script to root/name."""
        path = self.root / name
        path.write_text("#!/bin/sh\n" + content)
        path.chmod(0o755)
        return path

    def install_script(self, source: Path, name: str, replacements: dict) -> Path:
        """Copies a showcase script to root/name with each target path replaced by the fake under root."""
        script = source.read_text()
        for target_path, fake in replacements.items():
            assert target_path in script, f"{target_path} is not used by {source.name}"
            script = script.replace(target_path, str(self.root / fake))
        path = self.root / name
        path.write_text(script)
        path.chmod(0o755)
        return path

    def run(self, name: str, expected_status: int) -> str:
        """Runs root/name with /bin/sh and returns its combined stdout and stderr."""
        result = subprocess.run(
            ["/bin/sh", str(self.root / name)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=self.env,
            timeout=30,
            check=False,
        )
        assert result.returncode == expected_status, result.stdout
        return result.stdout

    def lines(self, name: str) -> list:
        """Returns the lines of root/name, or [] if a fake never wrote it."""
        path = self.root / name
        return path.read_text().splitlines() if path.exists() else []
