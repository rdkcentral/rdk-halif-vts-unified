# Repository Guide for AI Agents

## Purpose

This repository is an orchestration and aggregation layer for RDK HALIF vendor
tests. Use this file as a quick index, not as a substitute for reading the
relevant source before making a change.

When repository contents and this guide disagree, verify the current tracked
source and update this guide if the discrepancy is a real architecture or
workflow change.

## Non-Hallucination Rules

- Base conclusions on tracked files and current command output. Do not infer
  component implementation details from a component name.
- Treat `manifest.xml`, `build.sh`, `src/`, `host/tests/TestCases/`, and the two
  procedure documents under `docs/pages/` as the primary sources of truth.
- Component repositories under `vts_hal_test_components/`, `ut-core/`, and the
  Python RAFT checkout under `host/tests/raft/` are external checkouts, not
  tracked unified-repository source. Inspect their current revision before
  describing them.
- `build/`, root `profiles/`, `host/python_venv/`, logs, caches, and checked-out
  dependency trees are generated/local state. Do not edit generated copies
  when a tracked source can fix the issue.
- Do not invent suite names, test-class names, profile names, or DUT commands.
  Resolve them from setup YAML and the component's checked-out source.
- Do not expose real DUT credentials or other secrets in edits or reports.
  Configuration examples must use placeholders.

## Architecture in One Pass

```text
manifest.xml
  -> build.sh synchronizes HAL and test repositories
  -> ut-core supplies the C unit-test framework
  -> component tests and skeletons are compiled into/alongside build/bin/
  -> component profiles are collected into sink/source unified profiles
  -> native runner: build/bin/hal_test

host/tests/TestCases/
  -> L1/L2: deploys the packaged archive and drives the UT-C menu
  -> L3: dynamically imports Python test classes from component repositories
```

### Tracked repository map

- `manifest.xml`: component repositories, paths, revisions, and `hal`/`test`
  grouping. This is the current component inventory.
- `build.sh`: complete build workflow, dependency checkout, profile collection,
  skeleton-library build, launcher generation, and packaging.
- `Makefile`: delegates framework and test builds to `ut-core`. Direct `make`
  use assumes the expected UT-Core checkout and exported build environment
  already exist.
- `src/unified_main.c`: native executable entry point. It initializes UT-Core,
  parses configuration, registers tests, runs them, and closes profiles.
- `src/unified_testsuite_register.c`: tracked suite wiring for the unified
  binary, including profile-dependent HDMI-CEC registration. Verify this file
  before assuming a manifest component is registered.
- `host/tests/TestCases/vts_l1l2_test.py`: Python L1/L2 entry point. It filters
  sink/source suites and executes exact UT suite/case names.
- `host/tests/TestCases/vts_helper.py`: shared L1/L2 deployment and UT menu
  helper. It copies the archive, starts one or more console instances, drives
  menus, and cleans copied artifacts.
- `host/tests/TestCases/vts_l3_test.py`: Python L3 dispatcher. It discovers
  configured test classes under component `host/tests` trees and runs them in
  YAML order.
- `host/tests/TestCases/*_setup.yaml`: suite/test selection. The files are
  configuration and may be device-specific, so inspect current worktree edits
  before changing them.
- `host/tests/configs/`: DUT rack/device configuration. Treat changed values as
  local test-environment state unless the task explicitly requires changing
  defaults.
- `host/install.sh`: creates `host/python_venv` and installs RAFT/UT-RAFT into
  local external checkouts.
- `docs/pages/`: detailed L1/L2 and L3 operating procedures. Prefer these for
  DUT setup, console requirements, and manual execution details.

## Component and Revision Model

`build.sh` parses projects in `manifest.xml` into HAL and test groups:

- HAL repositories provide headers/API definitions needed by the build.
- Test repositories provide tests, profile YAML, and optional skeleton C
  sources.
- If a manifest repository checkout already exists, the build skips resyncing
  it. A missing or stale local checkout can therefore produce behavior
  different from the revisions declared in the manifest.
- UT-Core is checked out to `UT_CORE_DEFAULT_VERSION` (`5.2.0` by default in
  the tracked script).

The build modifies cloned test checkouts before compilation: it removes
standalone `src/main.c` files, normalizes a duplicated helper where applicable,
and prepares registration-related symbols. Never diagnose a checked-out
component without checking whether the build has already mutated it.

## Build Flow

Run from the repository root.

```bash
./build.sh TARGET=linux
./build.sh TARGET=arm
./build.sh clean
./build.sh dist_clean
./build.sh help
```

Useful verified build facts:

- ARM builds require an already-sourced SDK defining `CC`, `CXX`, `AR`, and
  `LD`.
- `UT_LOG_LEVEL` must be `0` through `4`.
- Component skeleton libraries are built from `skeletons/src/*.c` as shared
  objects under `build/bin/lib/`.
- Runtime profiles are assembled under `build/bin/profiles/sink` and
  `build/bin/profiles/source`; root `profiles/` is a copied runtime artifact.
- The launcher is generated as `build/bin/run_hal_test.sh`.
- A successful executable build is packaged as
  `build/vts_hal_unified.tar.gz`.
- For ARM packaging, skeleton libraries are pruned except for
  `libtvsettings.so`.

`src/unified_testsuite_register.c` and the final output from `build.sh` must
agree. The build script collects registration metadata, but the tracked
registration file currently contains explicit declarations and calls. A new
manifest entry is not sufficient evidence that its suites will be registered.

## Runtime and Profile Model

- Profile type is `sink` or `source`; common tests are not profile-specific.
- Unified profiles use `include_*` entries that point to copied component
  profiles; they are not flattened test data.
- RMF Audio Capture profiles are copied directly into
  `build/bin/profiles/`.
- The DeepSleep wake-up profile, when present, is copied into both sink and
  source directories.
- `run_hal_test.sh` can accept either a profile file or a directory. It creates
  expected HAL-library symlinks and passes all selected profiles to
  `hal_test`.
- For source devices, confirm TV Settings selection is appropriate before
  running. Current setup and the generated menu are authoritative.

## Python Test Architecture

### L1/L2

`vts_l1l2_test.py`:

1. Deploys the configured archive from the setup YAML with SFTP.
2. Extracts it on the DUT.
3. Starts `num_of_instances` UT menu sessions named
   `ssh_hal_test_<zero-based-index>`.
4. Resolves setup entries against `profile_type`.
5. Runs only suites whose names begin with `[L1 ` or `[L2 `.
6. Treats an omitted/empty test list and `tests: ["all"]` as "run all cases".
7. Aggregates each console instance's result and cleans copied artifacts.

From the repository root:

```bash
source host/activate_venv.sh
python3 host/tests/TestCases/vts_l1l2_test.py \
  --config "$PWD/host/tests/configs/vts_rack_config.yml" \
  --deviceConfig "$PWD/host/tests/configs/vts_deviceConfig.yml"
```

### L3

`vts_l3_test.py`:

1. Sets `VTS_EXEC_MODE=UNIFIED`.
2. Matches the active rack/slot DUT platform to a device configuration.
3. Reads `profile_type`.
4. Filters enabled repository entries and individual classes by profile.
5. Recursively discovers Python classes in
   `vts_hal_test_components/<repo>/host/tests`.
6. Runs the exact configured classes in order.

L3 names in setup YAML are Python class names, not native UT-C case names.
Component tests supply their own DUT prerequisites and transfer behavior.

From the repository root:

```bash
source host/activate_venv.sh
python3 host/tests/TestCases/vts_l3_test.py \
  --config "$PWD/host/tests/configs/vts_rack_config.yml" \
  --deviceConfig "$PWD/host/tests/configs/vts_deviceConfig.yml"
```

Optional L3 selectors implemented by the runner are `--suiteConfig`, `--rack`,
`--slot`, and `--slotName`.

## Fast Issue Routing

Use the symptom to select the first tracked file(s) to inspect:

| Symptom | Inspect first |
|---|---|
| Component checkout/revision problem | `manifest.xml`, `build.sh` sync logic |
| Missing component suite in `hal_test` | `src/unified_testsuite_register.c`, component `src/test_register.c`, `build.sh` processing |
| Compile/include error | `build.sh` source/include discovery, component include tree, UT-Core revision |
| Skeleton or dynamic-library issue | `build.sh` skeleton build and generated launcher |
| Profile missing/wrong at runtime | `build.sh` profile-copy logic, component `profiles/`, generated unified profile |
| DUT launcher/library resolution problem | `build.sh` generated `run_hal_test.sh` section |
| Suite/case not selected in L1/L2 | `vts_l1l2_test_setup.yaml`, `vts_l1l2_test.py`, `vts_helper.py` |
| Wrong number of L1/L2 DUT sessions | `num_of_instances`, rack `ssh_hal_test_N` consoles |
| L3 class not found | `vts_l3_test_setup.yaml`, exact class in the component `host/tests` tree |
| L3 class skipped | rack platform, matching device config, `profile_type`, `profile`/`enabled` fields |
| Device transfer or command failure | `vts_helper.py` for L1/L2; the specific component class for L3 |
| Physical/manual stimulus failure | L3 procedure and the enabled component's own README/setup YAML |
| Missing RAFT import | `host/install.sh`, local `host/tests/raft/`, active virtual environment |

## Safe Change and Validation Workflow

1. Read `git status --short`; preserve unrelated local DUT configuration and
   generated dependency work.
2. Trace the exact failing entry point rather than changing all test layers.
3. Confirm names and versions from source/YAML, not memory.
4. Edit tracked source, scripts, profiles, or tests at their origin.
5. For build changes, run the smallest applicable build or shell syntax check.
   A full build can require network access, component checkouts, a DUT SDK, and
   UT-Core dependencies.
6. For Python-only changes, run focused checks from the repository root after
   activating the configured virtual environment. Do not assume RAFT is
   installed merely because imports exist in a generated checkout.
7. For DUT-dependent changes, report exactly what was and was not exercised.
   A successful host syntax/build check does not validate physical L3 behavior.

## Before Adding or Removing a Component

Check and update every relevant layer:

1. `manifest.xml` repository, path, revision, and group.
2. Build-time source/include/skeleton and profile handling in `build.sh`.
3. Explicit native suite registration in
   `src/unified_testsuite_register.c`.
4. L1/L2 suite selection when the component has native L1/L2 tests.
5. L3 repository/class selection when the component has Python L3 tests.
6. Rack/device console and external-stimulus requirements.
7. README and procedure documentation.

Do not claim component integration is complete until the built executable or
Python runner actually exposes or discovers the intended tests.
