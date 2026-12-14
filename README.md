# Unified HALIF VTS Test Framework

## Table of Contents

- [Acronyms, Terms and Abbreviations](#acronyms-terms-and-abbreviations)
- [Description](#description)
- [Repository Structure](#repository-structure)
- [Supported Components](#supported-components)
- [Prerequisites](#prerequisites)
- [Build Instructions](#build-instructions)
- [Runtime Profiles](#runtime-profiles)
- [Running the Test Suite](#running-the-test-suite)
- [Packaging](#packaging)
- [L1/L2 Test Execution](#l1l2-test-execution)
- [L3 Test Execution](#l3-test-execution)
- [Troubleshooting](#troubleshooting)
- [Notes](#notes)
---

# Acronyms, Terms and Abbreviations

| Acronym | Description |
|----------|-------------|
| HAL | Hardware Abstraction Layer |
| VTS | Vendor Test Suite |
| UT | Unit Test |
| DUT | Device Under Test |
| L1 | Functional Tests |
| L2 | Module Functional Tests |
| L3 | Module Testing with External Stimulus |
| YAML | YAML Ain't Markup Language |
| RAFT | Rapid Automation Framework for Testing |

---

# Description

The Unified HALIF VTS Framework combines multiple RDK HALIF test repositories into a single executable test binary.

The build script automatically:

- Clones the HAL and test repositories listed in `manifest.xml` when they are not already checked out
- Checks out UT-Core at the configured version (default: `5.2.0`)
- Builds all HALIF test components into a single executable
- Registers component test suites automatically
- Collects valid component profile YAML files and generates unified runtime profiles
- Packages binaries and profiles into a deployable archive

The framework is designed to support both Linux host execution and ARM target execution using a common build flow.

---

# Repository Structure

```text
rdk-halif-vts-unified/
├── build.sh
├── Makefile
├── manifest.xml
├── src/
│   ├── unified_main.c
│   └── unified_testsuite_register.c
├── build/
├── ut-core/
└── vts_hal_test_components/
```

---

# Supported Components

The framework can integrate any HALIF repository listed in `manifest.xml`.

Example components:

- power_manager
- device_settings
- hdmi_cec
- deepsleep_manager
- rmf_audio_capture
- tvsettings

Additional repositories can be added through the manifest without modifying the build architecture.

---

# Prerequisites

## Linux Host

Required packages:

```bash
sudo apt update

sudo apt install -y \
    git \
    gcc \
    g++ \
    make \
    autoconf \
    automake \
    libtool \
    pkg-config \
    wget \
    tar
```

## ARM Build

Source the platform SDK before building. The build requires the SDK to define
`CC`, `CXX`, `AR`, and `LD`.

Example:

```bash
source /opt/toolchains/rdk-glibc-x86_64-arm-toolchain/environment-setup-armv7vet2hf-neon-oe-linux-gnueabi
```

---

# Build Instructions

## Linux Build

```bash
git clone https://github.com/rdkcentral/rdk-halif-vts-unified.git
cd rdk-halif-vts-unified
./build.sh Target=linux
```

## ARM Build

```bash
git clone https://github.com/rdkcentral/rdk-halif-vts-unified.git
cd rdk-halif-vts-unified
./build.sh Target=arm
```

Optional exports
```
export UT_CORE_DEFAULT_VERSION=<ut-core-version> #Default=5.2.0
export UT_LOG_LEVEL=<ut core log level> # Default = 3
```

```bash
UT_LOG_LEVEL=4 ./build.sh TARGET=arm
```

Use `./build.sh help` to display the supported commands and current defaults.
Build artifacts are generated under:

```text
build/
```

Clean generated build artifacts while keeping the checked-out dependencies:

```bash
./build.sh clean
```

For a full cleanup that also removes UT-Core and the component repository
checkouts:

```bash
./build.sh dist_clean
```

---

# Runtime Profiles

During build, profile YAML files are copied to:

```text
build/bin/profiles/
```

Standard component profiles:

```text
build/bin/profiles/sink/
build/bin/profiles/source/
```

Unified runtime profiles:

```text
build/bin/profiles/sink/unified_sink_hal_profile.yaml

build/bin/profiles/source/unified_source_hal_profile.yaml
```

### Special Handling

For rmf_audio_capture:

```text
rmfAudioCaptureAuxNotSupported.yaml

rmfAudioCaptureAuxSupported.yaml
```

are copied directly into:

```text
build/bin/profiles/
```

The DeepSleep wake-up sources profile is copied into both the sink and source
profile directories when present.

---

# Packaging

The build automatically generates:

```text
build/vts_hal_unified.tar.gz
```

Contents:

```text
bin/
├── hal_test
├── run_hal_test.sh
├── profiles/
└── lib/
```

For ARM builds, `build.sh` removes all skeleton libraries from `build/bin/lib` except `libtvsettings.so` before creating the archive, and run_hal_test.sh takes care of linking the platform binaries.
For Device Settings, the launcher links `/usr/lib/libdshal.so` if present,
otherwise `/usr/lib/libds-hal.so`.
The archive is created only when `build/bin/hal_test` exists and is executable.

---

# L1/L2 Test Execution

For manual execution and Python automation setup, see the
[VTS L1 L2 Test Procedure](docs/pages/vts-L1-L2-Test-Procedure.md).

Deploy package:

```bash
scp build/vts_hal_unified.tar.gz root@<DUT>:/tmp
```

On DUT:

```bash
cd /tmp

tar -xzf vts_hal_unified.tar.gz

cd bin
```

### Run using Sink Profile

```bash
./run_hal_test.sh \
-p profiles/sink/unified_sink_hal_profile.yaml
```

### Run using Source Profile

```bash
./run_hal_test.sh \
-p profiles/source/unified_source_hal_profile.yaml
```
Note : for source device remove the TV settings tests from the [vts_l1l2_test_setup.yaml](host/tests/TestCases/vts_l1l2_test_setup.yaml). If not removed, the executable would display tvsettings tests and run from dummy library linked.


---

# L3 Test Execution

L3 tests are run through Python/RAFT automation. For setup and execution, see
the [VTS L3 Test Procedure](docs/pages/vts-L3-Test-Procedure.md).

---

# Troubleshooting

## Build Failure

Clean and rebuild:

```bash
./build.sh clean

./build.sh TARGET=linux
```

## Framework Cleanup

```bash
./build.sh dist_clean
```

## Verify Generated Profiles

```bash
find build/bin/profiles -name "*.yaml"
```

## Verify Runtime Includes

```bash
cat build/bin/profiles/sink/unified_sink_hal_profile.yaml
```

---

## Notes

- Component repositories are cloned according to `manifest.xml`.
- Test registration is generated automatically
- New HALIF repositories can be added without changing the framework logic.
- Unified profiles use the existing UT-Core parser include mechanism.
- The framework supports both Linux and ARM targets.
