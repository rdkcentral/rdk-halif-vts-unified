# VTS L3 Test Procedure

## Table of Contents

- [Acronyms, Terms and Abbreviations](#acronyms-terms-and-abbreviations)
- [L3 Test Overview](#l3-test-overview)
- [Run L3 Tests using Python Automation](#run-l3-tests-using-python-automation)
  - [Setting Up Test Environment](#setting-up-test-environment)
  - [Update Configuration Files](#update-configuration-files)
    - [Rack Configuration File](#rack-configuration-file)
    - [Device Configuration File](#device-configuration-file)
    - [L3 Test Setup Configuration File](#l3-test-setup-configuration-file)
  - [Test Specific Prerequisites](#test-specific-prerequisites)
  - [Run on Windows Environment](#run-on-windows-environment)
  - [Run Test Cases](#run-test-cases)

## Acronyms, Terms and Abbreviations

| Acronym | Description |
|---------|-------------|
| VTS | Vendor Test Suite |
| HAL | Hardware Abstraction Layer |
| L3 | Level 3: Module Testing with External Stimulus |
| DUT | Device Under Test |
| RAFT | Rapid Automation Framework for Testing |
| CEC | Consumer Electronics Control |
| YAML | YAML Ain't Markup Language |

## L3 Test Overview

L3 tests exercise a HAL with external stimulus such as CEC traffic, wake-up
events or user confirmation. They are run only through Python/RAFT automation.

The [vts_l3_test.py](../../host/tests/TestCases/vts_l3_test.py) entrypoint does
not contain test logic itself. It:

1. Sets `VTS_EXEC_MODE=UNIFIED`, so the component tests use the unified build
   artifacts, profiles and setup file from this repository.
2. Reads the enabled entries from
   [vts_l3_test_setup.yaml](../../host/tests/TestCases/vts_l3_test_setup.yaml).
3. Imports the L3 test classes from
   `vts_hal_test_components/<repo>/host/tests` and runs each listed class in
   order.

The supplied setup file lists these L3 tests:

| Component Repository | Enabled by Default |
|----------------------|--------------------|
| `rdk-halif-test-initial-setup` | No |
| `rdk-halif-test-tvsettings` | No |
| `rdk-halif-test-hdmi_cec` | No |
| `rdk-halif-test-deepsleep_manager` | No |
| `rdk-halif-test-rmf_audio_capture` | No |
| `rdk-halif-test-device_settings` | No |

The Initial Setup tests are basic DUT sanity checks (build version, `lsmod`,
Westeros and Miracast). They run commands directly on DUT consoles and do not
use the HAL test binary.

## Run L3 Tests using Python Automation

### Setting Up Test Environment

Run the host commands in this guide from the repository root in a Linux shell.

1. Follow the [build instructions](../../README.md#build-instructions) to build
   for the DUT architecture. The build must produce:
   - `build/bin`, which contains `run_hal_test.sh`, the HAL test binary and
     runtime profiles. This directory is copied to the DUT.
   - `profiles/<profile_type>/unified_<profile_type>_hal_profile.yaml` at the
     repository root. The build copies `build/bin/profiles` to this location.
   - `vts_hal_test_components/<repo>`, which contains the L3 test classes.
2. Install Python 3 with virtual environment support and Git. The
   [installation script](../../host/install.sh) clones RAFT and UT-RAFT over https.
3. Run the installation script:

   ```bash
   bash host/install.sh
   ```

   On first use, it creates `host/python_venv` and exits with a request to
   activate the environment and rerun the installer. Then run:

   ```bash
   source host/activate_venv.sh
   bash host/install.sh
   ```

4. Make sure `scp` is available on the host. The L3 tests copy the artifacts
   with `rsync` when the DUT provides it, and otherwise fall back to `scp`.
5. Configure SSH access to the DUT and update the configuration files below.

For framework background, refer to
[Python Setup](https://github.com/rdkcentral/ut-raft/wiki/Guide-for-Setting-up-the-Python-RAFT-Testing-Suite)
and [RAFT Setup](https://github.com/rdkcentral/python_raft#installation).
Use the dependency revisions selected by `host/install.sh`.

### Update Configuration Files

The L3 tests use the same rack and device configuration files as the
[L1/L2 tests](./vts-L1-L2-Test-Procedure.md#update-configuration-files), but
require additional console sessions and controllers.

#### Rack Configuration File

Edit [vts_rack_config.yml](../../host/tests/configs/vts_rack_config.yml).
For additional configuration options, refer to the
[RAFT rack configuration example](https://github.com/rdkcentral/python_raft/blob/1.11.0/examples/configs/example_rack_config.yml).

Set the DUT IP address, platform, SSH port, username, password and shell prompt.
The platform must match the device configuration.

| Console / Controller | Used By | Description |
|----------------------|---------|-------------|
| `default` | All | Default RAFT console. DeepSleep uses it to check whether the DUT is awake and to read the network interfaces. |
| `ssh_hal_test` | HDMI-CEC, Initial Setup | HAL test session used by HDMI-CEC; runs the Initial Setup `lsmod` and Miracast commands. |
| `ssh_hal_test_0` | Unified TV Settings, RMF Audio Capture | Runs the component HAL test menu. |
| `ssh_hal_test_1` | Unified TV Settings, RMF Audio Capture, DeepSleep | Plays TV/RMF streams in unified mode; runs the DeepSleep Manager binary. |
| `ssh_hal_test_2` | DeepSleep | Runs the Power Manager HAL test binary. |
| `ssh_player` | TV Settings, RMF Audio Capture, Initial Setup | Plays streams in test configurations; runs `westeros_test` for Initial Setup. |
| `serial` | Initial Setup | Serial console used to read the build version. |
| `hdmiCECController` | HDMI-CEC | Host with a CEC adaptor that sends and monitors CEC messages. |

RAFT selects the first console with `enabled: true` as the default session, and
falls back to `default` if no console is enabled.

Configure every console used by the enabled tests. TV Settings and RMF Audio
Capture use `ssh_hal_test_0` for the HAL menu and `ssh_hal_test_1` for media
playback in unified mode. DeepSleep uses `ssh_hal_test_1` and
`ssh_hal_test_2`. HDMI-CEC uses `ssh_hal_test`. Initial Setup uses `serial`,
`ssh_hal_test` and `ssh_player`. Keep these sessions distinct
when running the corresponding tests. If a requested console is
missing, RAFT logs a message and returns the first console in the list instead.
Several roles can then share one SSH session; for example, the DeepSleep and
Power Manager binaries would run on the same session and interfere with each
other.

Device Settings L3 coverage includes Audio, CompositeIn, Display, Front Panel
Display (FPD), HDMI-In, Host, VideoDevice and VideoPort. It uses
`ssh_hal_test` for HAL commands and `ssh_player` for media playback. Audio mixer
tests also use `ssh_player_secondary`; the display aspect-ratio test requests
`ssh_hal_test1`. Configure these named sessions when enabling the corresponding
tests so RAFT does not fall back to another console.
TV Settings and RMF Audio Capture download media assets to the host before
copying them to the DUT. Configure a writable `outbound.workspaceDirectory` in
the rack configuration; an HTTP proxy is optional. `upload_url` is only needed
for workflows that upload files from the DUT to an SFTP server.

The following example enables the HDMI-CEC and DeepSleep tests. Replace the
placeholders with local values. Port `30033` is an example for a forwarded
vDevice SSH port; use the actual port for your DUT.

```yaml
globalConfig:
  includes:
    deviceConfig: "vts_deviceConfig.yml"
  local:
    log:
      directory: "./logs"
      delimiter: "/"

rackConfig:
  rack1:
    name: "rack1"
    description: "DUT rack"
    slot1:
      name: "slot1"
      devices:
        - dut:
            ip: "<DUT_IP>"
            description: "Device under test"
            platform: "vDevice"
            consoles:
              - default:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_hal_test:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_hal_test_1:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_hal_test_2:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_player:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_player_secondary:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - ssh_hal_test1:
                  type: "ssh"
                  port: "30033"
                  username: "root"
                  ip: "<DUT_IP>"
                  password: "<DUT_PASSWORD>"
                  prompt: "#"
              - serial:
                  type: "serial"
                  port: "/dev/ttyUSB0"
                  baudRate: "115200"
                  dataBits: "8"
                  stopBits: "1"
                  parity: None
                  FlowControl: None
            hdmiCECController:
              type: remote-cec-client
              vendor: "Pulse Eight"
              adaptor: /dev/ttyACM0
              address: "<CEC_HOST_IP>"
              username: "<CEC_HOST_USER>"
              password: "<CEC_HOST_PASSWORD>"
            outbound:
              workspaceDirectory: "./logs/workspace"
              httpProxy: ""
```

The rack configuration is shared with the L1/L2 tests. Preserve the
`ssh_hal_test_N` and `ssh_player` entries needed by other tests when editing it.

#### Device Configuration File

Edit [vts_deviceConfig.yml](../../host/tests/configs/vts_deviceConfig.yml).
For additional configuration options, refer to the
[RAFT device configuration example](https://github.com/rdkcentral/python_raft/blob/1.11.0/examples/configs/example_device_config.yml).

- Set `platform` to the same value as the DUT platform in the rack configuration.
- Set `target_directory` to a writable directory on the DUT.
- Set `prompt` to match the DUT shell prompt.
- Set `profile_type` to `sink` or `source`, according to the DUT.
- Set `soc_vendor` to the DUT vendor expected by the player helper. The
  Initial Setup Miracast test also uses it to select commands from
  `miracast_Config.yml`.
- Keep `test.profile` unchanged unless the generated profile location changes.
- Set `test.streams_download_url` to a host-reachable base URL for the media
  assets required by the enabled component tests.

```yaml
deviceConfig:
  cpe1:
    platform: "<platform>"
    target_directory: "/tmp/"
    prompt: "#"
    soc_vendor: "<soc_vendor>"
    all_wait_time: 2400
    wait_time: 320
    profile_type: "sink"
    test:
      profile: "../../../profiles/{profile_type}/unified_{profile_type}_hal_profile.yaml"
      streams_download_url: "<HOST_REACHABLE_STREAMS_BASE_URL>"
```

Unlike L1/L2, the L3 tests resolve the profile on the host. For this example,
the tests read `profiles/sink/unified_sink_hal_profile.yaml` at the repository
root, copy it to the DUT workspace and pass it to `run_hal_test.sh` with `-p`.
Media files are downloaded by the host from `streams_download_url` into
`outbound.workspaceDirectory`, then copied to the DUT with SCP. The host must
be able to reach the URL; the DUT does not need direct access to the stream
server. TV Settings uses the TV Settings stream set, while RMF Audio Capture
uses the RMF Audio Capture stream set. The shared device configuration has one
`streams_download_url`, so when both components are enabled, point it to a
location containing both sets or change it to match the component being run.

Each test uses its own workspace under `target_directory`:

| Test | DUT Workspace |
|------|---------------|
| HDMI-CEC, RMFAudioCapture, Device Settings, TV Settings | `<target_directory>/VTS` |
| DeepSleep Manager | `<target_directory>/deepsleepmanager` |
| Power Manager (used by the DeepSleep test) | `<target_directory>/power` |
| Initial Setup | None; no artifacts are copied to the DUT |

#### L3 Test Setup Configuration File

Edit [vts_l3_test_setup.yaml](../../host/tests/TestCases/vts_l3_test_setup.yaml)
to select the tests to execute.

| Field | Description |
|-------|-------------|
| `L3Tests.test.artifacts` | Folders copied to the DUT workspace. Paths are resolved from `vts_hal_test_components/<repo>/host`, so `../../../build/bin` refers to `build/bin` in this repository. |
| `L3Tests.test.execute` | Launcher run from the DUT workspace. The tests append the profile with `-p`. |
| `L3Tests.test.type` | Test binary type. Keep `UT-C`. |
| `L3Tests.test.suites` | L3 suites in the test binary. Keep the supplied entries. |
| `L3Tests.tests[].repo` | Component repository under `vts_hal_test_components`. |
| `L3Tests.tests[].enabled` | Set to `false` to skip the entry. Defaults to `true` if omitted. |
| `L3Tests.tests[].profile` | Optional `common`, `source`, or `sink` restriction for all tests in the entry. Defaults to `common`. |
| `L3Tests.tests[].tests` | Python test class names to run, in order. |

Each name under `tests` must match a Python class defined in a module under
`vts_hal_test_components/<repo>/host/tests`. These are class names, not the
test case names registered in the HAL test binary. A test can also be written
as `{name: <class>, profile: sink|source|common}` to restrict only that class.
String entries default to `common`.

The runner reads `deviceConfig.<cpe>.profile_type` and skips entries whose
profile does not match the DUT. Repository-level `profile` filtering is
applied before individual test-level filtering.

The following example runs one Device Settings Audio test, the HDMI-CEC tests
and the DeepSleep test:

```yaml
L3Tests:
  test:
    artifacts:
      - "../../../build/bin"
    execute: "./run_hal_test.sh"
    type: UT-C
    suites:
      1:
        name: "L3 power"
      2:
        name: "L3 deepsleep"
      3:
        name: "L3 hdmi cec"
      4:
        name: "L3 dsAudio"

  tests:
    - repo: rdk-halif-test-hdmi_cec
      enabled: true
      tests:
        - hdmiCEC_test01_TransmitCECCommands
        - hdmiCEC_test02_ReceiveCECCommands

    - repo: rdk-halif-test-deepsleep_manager
      enabled: true
      tests:
        - deepsleep_test1_TriggerDeepsleep

    - repo: rdk-halif-test-device_settings
      enabled: true
      tests:
        - dsAudio_test01_EnableDisableAndVerifyAudioPortStatus
```

Edit the supplied setup file in place. The component tests always read the
`L3Tests.test` section from `host/tests/TestCases/vts_l3_test_setup.yaml`.

### Test Specific Prerequisites

#### Initial Setup

- Initial Setup is disabled by default. Its test classes are under
  `vts_hal_test_components/rdk-halif-test-initial-setup/host/tests/L3_TestCases`.
  The `L3Tests.test` artifacts and suites are not used by these tests.
- Several steps prompt the operator, so run these tests interactively.

| Test Class | Console | Description |
|------------|---------|-------------|
| `initialSetupTests_test1_verify_build_version` | `serial` | Runs `cat /version.txt` and prompts for the expected build version. The test fails if the output does not contain the entered value. |
| `initialSetupTests_test2_verify_lsmod` | `ssh_hal_test` | Runs `lsmod` and checks for the `Module Size Used by` header. |
| `initialSetupTests_test3_verify_westeros` | `ssh_player` | Starts `westeros_test` and asks whether a triangle is visible on the HDMI output. Requires a connected display and a valid `soc_vendor`. |
| `initialSetupTests_test4_verify_miracast_test` | `ssh_hal_test` | Starts Wi-Fi P2P with the commands for `soc_vendor` in `miracast_Config.yml`, then asks whether the DUT is listed as a cast target on a mobile device. |

- Build version: connect the DUT serial port to the host and configure the
  `serial` console in the rack configuration. Do not set `enabled: false` on it;
  disabled or missing consoles fall back to the first configured console.
- Miracast: the DUT must support P2P and `wlan0` must have an IP address
  before the test starts. Connect a mobile device with Cast enabled to the same
  Wi-Fi network. `miracast_Config.yml` provides commands for `realtek` and
  `amlogic`; add an entry for any other SoC vendor. Refer to the
  [Initial Setup README](https://github.com/rdkcentral/rdk-halif-test-initial-setup/blob/develop/README.md#test-setup-connections)
  for an example Wi-Fi configuration.
- To skip these tests, set `enabled: false` for `rdk-halif-test-initial-setup`
  in `vts_l3_test_setup.yaml`.

#### Device Settings

- Device Settings is disabled by default in the supplied setup and includes
  Audio, CompositeIn, Display, FPD, HDMI-In, Host, VideoDevice and VideoPort
  tests. Select the classes to run in `vts_l3_test_setup.yaml`.
- Configure `ssh_hal_test` and `ssh_player` for the DUT. The audio mixer tests
  additionally require `ssh_player_secondary`; the display aspect-ratio test
  requires `ssh_hal_test1`.
- Set `soc_vendor` and `test.streams_download_url` in the device config. The
  stream URL must serve the files listed in the relevant `*_L3_testSetup.yml`
  manifests. Make sure `outbound.workspaceDirectory` is writable on the host
  and `scp` is available for transfers to the DUT.
- Some cases require physical audio/video inputs or interactive operator
  confirmation. Connect the required equipment and run such cases in an
  interactive terminal.
#### TV Settings

- TV Settings is disabled by default and uses the `L3 tvSettings` suite.
- Set `soc_vendor` and `test.streams_download_url` in the device configuration;
  the URL must provide the video files listed in
  `tvSettings_L3_testSetup.yml` (normally under a `streams` directory).
- Ensure `outbound.workspaceDirectory` is writable on the host and that `scp`
  is available. The framework downloads streams to the host first, then copies
  them to the DUT.
- Many TV Settings tests ask for manual Y/N confirmation. Run them
  interactively and verify the requested picture or setting on the display.

#### RMF Audio Capture

- This repository is listed in the shared setup but is disabled by default.
  Enable it in `vts_l3_test_setup.yaml` when the DUT supports RMF Audio Capture.
- Point `test.streams_download_url` to the RMF Audio Capture media set
  (normally under an `RMFAudioCapture` directory). The shared device config has
  only one stream base URL

#### HDMI-CEC

- Connect a Pulse-Eight USB-CEC adaptor to a host that runs `cec-client`, and
  set its address, credentials and adaptor device in `hdmiCECController`.
- Connect the DUT and the adaptor to the same HDMI-CEC bus, with any other CEC
  devices needed by the test.
- The test also copies
  `vts_hal_test_components/rdk-halif-test-hdmi_cec/assets/cec_responses/cec_responses.yml`
  to the DUT workspace.

#### DeepSleep Manager

- Configure the `ssh_hal_test_1` and `ssh_hal_test_2` consoles; DeepSleep
  Manager and Power Manager run on separate sessions.
- The test tries the TIMER, POWER_KEY, IR, CEC, LAN and WIFI wake-up sources.
  It skips sources that the DUT does not report as supported.
- The DUT enters deep sleep during the test. The TIMER source uses a 60 second
  wake-up timer.
- For POWER_KEY, IR and CEC wake-ups, the test prompts the operator to trigger
  the wake-up and press Enter, so run this test interactively.
- LAN and WIFI wake-ups send a magic packet from the host to
  `255.255.255.255:9`. The host must be on the same broadcast domain as the DUT.

### Run on Windows Environment

To run the L3 tests in a Windows environment, follow these additional steps after checking out the repository and compiling the binaries:

1. Install the python env as usual in your Linux environment using the script (host/install.sh).

2. Move the entire project folder (including `host`, `build`, `profiles` and `vts_hal_test_components`) to your Windows machine where python is installed.

3. If running through VS code then ensure Git Bash is installed on your system (Required to run shell scripts) and choose Git Bash as the terminal type. Make sure `scp` (and `rsync`, if the DUT provides it) is available in the Git Bash `PATH`.

4. Open the file located at `host/tests/raft/framework/plugins/ut_raft/interactiveShell.py`.

   - Comment out or remove the following import lines to avoid errors on Windows:

     ```python
     import pty
     import fcntl
     ```

5. Make sure the config files (rack, device and L3 test setup configs) are updated.

6. After making the changes, Activate the virtual environment (source host/activate_venv.sh) and run the test cases using Python on your Windows system as usual.

### Run Test Cases

From the repository root:

```bash
source host/activate_venv.sh
python3 host/tests/TestCases/vts_l3_test.py \
  --config "$PWD/host/tests/configs/vts_rack_config.yml" \
  --deviceConfig "$PWD/host/tests/configs/vts_deviceConfig.yml"
```
Note : Make sure the tests are run from the repository root path when executed using python tests.

The entrypoint runs the enabled tests in order, prints
`Running <test class> from <repo>` for each one and exits with:

- `0` if every listed test passed.
- `1` if any test failed, a listed class was not found, or no enabled tests were
  found.

Logs are written under the log directory configured in the rack configuration,
relative to the directory from which the command was run:

```text
logs/<rack name>/<slot name>/<YYYYMMDD-HH-MM-SS>/
├── test_summary.log
└── <test name>-<QC ID>/
    └── test-<N>.log
```
