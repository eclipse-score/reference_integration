#!/bin/sh

# *******************************************************************************
# Copyright (c) 2025 Contributors to the Eclipse Foundation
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


# *******************************************************************************
# Network Configuration Script
# Configures networking interfaces and settings for QNX system
# *******************************************************************************

echo "---> Starting Networking"
# The VirtIO NIC is a PCI device on x86_64 and a virtio-mmio device (found in the FDT) on aarch64
# QEMU virt; only the aarch64 image ships the MMIO driver.
if [ -e /proc/boot/devs-vtnet_mmio.so ]; then
    io-sock -m phy -m fdt -d vtnet_mmio   # Start network stack with PHY and FDT modules, load VirtIO MMIO network driver
else
    io-sock -m phy -m pci -d vtnet_pci    # Start network stack with PHY and PCI modules, load VirtIO network driver
fi
waitfor /dev/socket                    # Wait for socket device to become available before proceeding

echo "---> Configuring network interface"
# Bring up the interface and configure with bridge-accessible IP for direct ping
if_up -p vtnet0                        # Bring up the vtnet0 network interface in promiscuous mode
ifconfig vtnet0 10.0.2.15 netmask 255.255.255.0         # Configure IP address and subnet mask for vtnet0
ifconfig vtnet0 169.254.158.190 netmask 255.255.0.0     # Configure IP address and subnet mask for vtnet0

# Configure system network settings
sysctl -w net.inet.icmp.bmcastecho=1 > /dev/null        # Enable ICMP broadcast echo (responds to broadcast pings)
sysctl -w qnx.sec.droproot=33:33 > /dev/null            # Set user/group ID (33:33) for dropping root privileges
