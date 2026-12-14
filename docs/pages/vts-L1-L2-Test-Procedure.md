# VTS L1 L2 Test Procedure

## Table of Contents

- [Acronyms, Terms and Abbreviations](#acronyms-terms-and-abbreviations)
- [Run L1 L2 Tests Manually without Python](#run-l1-l2-tests-manually-without-python)
- [Run L1 L2 Tests using Python Automation](#run-l1-l2-tests-using-python-automation)
  - [Setting Up Test Environment](#setting-up-test-environment)
  - [Test Setup to Run on vDevice](#test-setup-to-run-on-vdevice)
  - [Update Configuration Files](#update-configuration-files)
    - [Rack Configuration File](#rack-configuration-file)
    - [Device Configuration File](#device-configuration-file)
    - [L1 L2 Test Setup Configuration File](#l1-l2-test-setup-configuration-file)
    - [Number of Instances](#number-of-instances)
  - [Run on Windows Environment](#run-on-windows-environment)
  - [Run Test Cases](#run-test-cases)

## Acronyms, Terms and Abbreviations

| Acronym | Description |
|---------|-------------|
| VTS | Vendor Test Suite |
| HAL | Hardware Abstraction Layer |
| L1 | Level 1: Functional Tests |
| L2 | Level 2: Module Functional Tests |
| DUT | Device Under Test |
| RAFT | Rapid Automation Framework for Testing |
| YAML | YAML Ain't Markup Language |

## Run L1 L2 Tests Manually without Python

Refer to [L1/L2 Test Execution](../../README.md#l1l2-test-execution) for package
deployment and manual execution, and
[Running the Test Suite](../../README.md#running-the-test-suite) for sink and
source profile examples.

## Run L1 L2 Tests using Python Automation

### Setting Up Test Environment

Run the host commands in this guide from the repository root in a Linux shell.

1. Follow the [build instructions](../../README.md#build-instructions) to build
   for the DUT architecture. Confirm that `build/vts_hal_unified.tar.gz` exists
   and contains the profiles appropriate for the DUT.
2. Install Python 3 with virtual environment support and Git. The
   [installation script](../../host/install.sh) clones RAFT and UT-RAFT over
   SSH, so GitHub SSH access must be configured.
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

4. Configure SSH access to the DUT and update the configuration files below.

For framework background, refer to
[Python Setup](https://github.com/rdkcentral/ut-raft/wiki/Guide-for-Setting-up-the-Python-RAFT-Testing-Suite)
and [RAFT Setup](https://github.com/rdkcentral/python_raft#installation).
Use the dependency revisions selected by `host/install.sh`.

### Test Setup to Run on vDevice

For password-based SSH access to a vDevice, set a non-empty password for the
`root` user by running this command on the vDevice console:

```bash
passwd root
```

Update the password in each applicable SSH console entry in
[vts_rack_config.yml](../../host/tests/configs/vts_rack_config.yml). Do not rely
on an empty password for the RAFT/Paramiko SSH connection. Keep real passwords
in local configuration only; do not commit them.

### Update Configuration Files

#### Rack Configuration File

Edit [vts_rack_config.yml](../../host/tests/configs/vts_rack_config.yml).
For additional configuration options, refer to the
[RAFT rack configuration example](https://github.com/rdkcentral/python_raft/blob/1.11.0/examples/configs/example_rack_config.yml).

Set the DUT IP address, platform, SSH port, username, password and shell prompt.
The platform must match the device configuration.

| Console Session | Description |
|-----------------|-------------|
| `default` | Default DUT console used by RAFT. |
| `ssh_hal_test_0` | First HAL test instance; also used to transfer and extract the test archive. |
| `ssh_hal_test_N` | HAL test instance with zero-based index `N`. |
| `ssh_player` | Playback console for tests that require a stream; not used by the L1/L2 entrypoint itself. |

The following example shows two test-instance connections. Replace the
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
              - ssh_hal_test_0:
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
```

The L1/L2 helper transfers the archive directly over SFTP using
`ssh_hal_test_0`; an outbound HTTP download server is not required for this
transfer. Preserve any additional console or controller settings needed by
other tests when editing the shared rack configuration.

#### Device Configuration File

Edit [vts_deviceConfig.yml](../../host/tests/configs/vts_deviceConfig.yml).
For additional configuration options, refer to the
[RAFT device configuration example](https://github.com/rdkcentral/python_raft/blob/1.11.0/examples/configs/example_device_config.yml).

- Set `platform` to the same value as the DUT platform in the rack configuration.
- Set `target_directory` to a writable directory on the DUT. The helper uses a
  `VTS` subdirectory and runs the extracted binaries from `VTS/bin`.
- Set `prompt` to match the DUT shell prompt.
- Set `profile_type` to `sink` or `source`, according to the DUT.
- Keep `test.profile` aligned with the profiles packaged in the archive.
  The helper substitutes `{profile_type}` and removes the leading `../../../`
  before passing the profile path to the launcher on the DUT.
- Adjust `wait_time` for individual test execution. The L1/L2 entrypoint uses
  this timeout even when running all cases in a suite.

```yaml
deviceConfig:
  cpe1:
    platform: "vDevice"
    target_directory: "/tmp/"
    prompt: "#"
    all_wait_time: 2400
    wait_time: 320
    profile_type: "sink"
    test:
      profile: "../../../profiles/{profile_type}/unified_{profile_type}_hal_profile.yaml"
```

For this example, the runtime profile is
`profiles/sink/unified_sink_hal_profile.yaml`, relative to the extracted `bin`
directory. See [Runtime Profiles](../../README.md#runtime-profiles) for the
generated profile layout.

#### L1 L2 Test Setup Configuration File

Edit [vts_l1l2_test_setup.yaml](../../host/tests/TestCases/vts_l1l2_test_setup.yaml)
to select the suites and test cases to execute. The supplied file contains the
default L1/L2 suite and case lists; remove entries that do not apply to the DUT.
For a source device, remove the TV settings suites as described in the
[test suite instructions](../../README.md#running-the-test-suite).

Suite and test names must match the names registered in the test binary.
The L1/L2 entrypoint only runs suites whose names start with `[L1 ` or `[L2 `.
Other suite names are skipped.

The following example selects a subset of DeepSleep Manager tests:

```yaml
VTS:
  description: "Unified HALIF native L1 and L2 test setup"
  test:
    artifacts:
      - "../../../build/vts_hal_unified.tar.gz"
    execute: "./run_hal_test.sh"
    type: UT-C
    suites:
      0:
        name: "[L1 deepSleepMgr]"
        profile: "common"
        tests:
          - PLAT_INIT_pos
          - PLAT_TERM_pos
      1:
        name: "[L2 deepSleepMgr]"
        profile: "common"
        tests:
          - SetDsAndVerifyWakeup1sec
          - SetDsAndVerifyWakeUp10sec
```

Artifact paths are resolved relative to `host/tests/TestCases`. Use
`tests: ["all"]` to run every registered case in a suite. Omitting `tests` or
setting it to an empty list also runs all cases; it does not disable a suite.
Remove the suite entry to exclude it.

### Run on Windows Environment

To run the L1, L2 tests in a Windows environment, follow these additional steps after checking out the repository and compiling the binaries:

1. Install the python env as usual in your Linux environment using the script (host/install.sh).

2. Move the entire project folder (including `host`) to your Windows machine where python is installed.

3. If running through VS code then ensure Git Bash is installed on your system (Required to run shell scripts) and choose Git Bash as the terminal type.

4. Open the file located at `host/tests/raft/framework/plugins/ut_raft/interactive_shell.py`.

   - Comment out or remove the following import lines to avoid errors on Windows:

     ```python
     import pty
     import fcntl
     ```

5. Make sure the config files (rack and device configs) are updated.

6. After making the changes, Activate the virtual environment (source host/activate_venv.sh) and run the test cases using Python on your Windows system as usual.

### Run Test Cases

The [vts_l1l2_test.py](../../host/tests/TestCases/vts_l1l2_test.py) entrypoint
deploys the configured artifact, starts the HAL test sessions and executes the
L1/L2 suites selected in the test setup YAML.

From the repository root:

```bash
source host/activate_venv.sh
python3 host/tests/TestCases/vts_l1l2_test.py \
  --config "$PWD/host/tests/configs/vts_rack_config.yml" \
  --deviceConfig "$PWD/host/tests/configs/vts_deviceConfig.yml"
```
Note : Make sure the tests are run from the repository root path when executed using python tests.

Review the test results in the console output and the log directory configured
under same directory from where the python test was run (for example, `./logs`).
