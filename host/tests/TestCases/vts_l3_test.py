#!/usr/bin/env python3
#** *****************************************************************************
# *
# * If not stated otherwise in this file or this component's LICENSE file the
# * following copyright and licenses apply:
# *
# * Copyright 2026 RDK Management
# *
# * Licensed under the Apache License, Version 2.0 (the "License");
# * you may not use this file except in compliance with the License.
# * You may obtain a copy of the License at
# *
# * http://www.apache.org/licenses/LICENSE-2.0
# *
# * Unless required by applicable law or agreed to in writing, software
# * distributed under the License is distributed on an "AS IS" BASIS,
# * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# * See the License for the specific language governing permissions and
# * limitations under the License.
# *
#* *****************************************************************************

import argparse
import importlib.util
import os
import sys
import time
from pathlib import Path

import yaml

dir_path = os.path.dirname(os.path.realpath(__file__))
os.environ["VTS_EXEC_MODE"] = "UNIFIED"

components_root = (
    Path(dir_path).resolve().parents[2] / "vts_hal_test_components"
).resolve()

DEFAULT_CONFIG_FILE = "vts_l3_test_setup.yaml"

sys.path.append(os.path.join(dir_path, "../"))
sys.path.append(os.path.join(dir_path, "../raft"))

try:
    from raft.framework.core.logModule import logModule
    from raft.framework.plugins.ut_raft.utYamlLoader import UtYamlLoader
except ModuleNotFoundError:
    class logModule:
        INFO = 20

        def __init__(self, name=None, level=INFO):
            self.name = name or "L3Tests"

        def info(self, message):
            print(f"[INFO] {message}")

        def warn(self, message):
            print(f"[WARN] {message}")

        def error(self, message):
            print(f"[ERROR] {message}")


# Cache discovered classes per repo
_repo_test_cache = {}


def get_active_platform(
    config_file,
    summary_log,
    rack_name=None,
    slot_number=None,
    slot_name=None,
):
    """Resolve the DUT platform using RAFT's rack and slot selection rules."""
    config_path = Path(config_file).resolve()
    if not config_path.is_file():
        summary_log.error(f"Rack config file not found: {config_path}")
        return None

    try:
        config = UtYamlLoader.safe_load(config_path) or {}
    except (OSError, TypeError, ValueError, yaml.YAMLError) as exc:
        summary_log.error(f"Failed loading rack config [{config_path}]: {exc}")
        return None

    racks = config.get("rackConfig", {})
    if not racks:
        summary_log.error(f"No rack configuration found in: {config_path}")
        return None

    if rack_name:
        rack = next(
            (
                rack
                for rack in racks.values()
                if isinstance(rack, dict) and rack.get("name") == rack_name
            ),
            None,
        )
    else:
        rack = next(iter(racks.values()), None)
    if not isinstance(rack, dict):
        summary_log.error(f"Rack not found: {rack_name or 'first rack'}")
        return None

    slots = [
        value
        for key, value in rack.items()
        if key.startswith("slot") and isinstance(value, dict)
    ]
    if slot_number is not None:
        if slot_number < 1 or slot_number > len(slots):
            summary_log.error(f"Slot number out of range: {slot_number}")
            return None
        slot = slots[slot_number - 1]
    elif slot_name:
        slot = next(
            (slot for slot in slots if slot.get("name") == slot_name),
            None,
        )
    else:
        slot = slots[0] if slots else None
    if not isinstance(slot, dict):
        summary_log.error(f"Slot not found in rack [{rack_name or rack.get('name')}]")
        return None

    for device_entry in slot.get("devices", []):
        if not isinstance(device_entry, dict) or "dut" not in device_entry:
            continue
        platform = device_entry["dut"].get("platform")
        if platform:
            return str(platform)

    summary_log.error(
        f"DUT platform not configured for rack slot [{slot.get('name')}]"
    )
    return None


def get_profile_type(
    device_config_file,
    active_platform,
    summary_log,
):
    """Read the profile type for the active DUT platform."""
    config_path = Path(device_config_file).resolve()
    if not config_path.is_file():
        summary_log.error(f"Device config file not found: {config_path}")
        return None

    try:
        config = UtYamlLoader.safe_load(config_path) or {}
    except (OSError, TypeError, ValueError, yaml.YAMLError) as exc:
        summary_log.error(
            f"Failed loading device config [{config_path}]: {exc}"
        )
        return None

    cpe = next(
        (
            value
            for value in config.get("deviceConfig", {}).values()
            if (
                isinstance(value, dict)
                and str(value.get("platform", "")) == active_platform
            )
        ),
        None,
    )
    if cpe is None:
        summary_log.error(
            f"CPE entry not found for active platform [{active_platform}]"
        )
        return None

    profile_type = str(cpe.get("profile_type", "")).strip().lower()
    if not profile_type:
        summary_log.warn(
            f"No profile_type configured for platform [{active_platform}]; "
            "running all L3 tests"
        )
        return ""

    if profile_type not in ("source", "sink"):
        summary_log.error(
            f"Invalid profile_type '{profile_type}'; expected source or sink"
        )
        return None
    return profile_type


def applies_to_profile(profile, profile_type):
    """Return whether a common/source/sink profile applies to this DUT."""
    profile = str(profile or "common").strip().lower()
    return not profile_type or profile in ("common", profile_type)


def _load_module(py_file):
    module_name = f"vts_l3_{py_file.stem}_{abs(hash(str(py_file)))}"

    module_dir = str(py_file.parent)
    if module_dir not in sys.path:
        sys.path.insert(0, module_dir)

    spec = importlib.util.spec_from_file_location(
        module_name,
        str(py_file)
    )

    if spec is None or spec.loader is None:
        return None

    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def discover_tests(repo):
    """
    Build a map of:
        class_name -> class_object

    by scanning all python files under:
        <repo>/host/tests
    """

    if repo in _repo_test_cache:
        return _repo_test_cache[repo]

    tests_root = (
        components_root /
        repo /
        "host" /
        "tests"
    )

    class_map = {}

    if not tests_root.is_dir():
        return class_map

    for py_file in tests_root.rglob("*.py"):

        if py_file.name.startswith("__"):
            continue

        module = _load_module(py_file)

        if module is None:
            continue

        for name in dir(module):

            obj = getattr(module, name)

            if isinstance(obj, type):
                class_map[name] = obj

    _repo_test_cache[repo] = class_map

    return class_map


def run_test_instance(
    test_class,
    summary_log,
    repo,
    config_file,
    device_config_file
):
    test_class._menuConfigFile = str(
        Path(dir_path) / DEFAULT_CONFIG_FILE
    )

    test_class._configFile = config_file
    test_class._deviceConfigFile = device_config_file

    test_class._moduleName = "VTS"
    test_class._dirPath = dir_path

    test_class._profilePath = str(
        (components_root / repo).resolve()
    )

    try:
        test_instance = test_class(summary_log)

    except Exception as exc:
        summary_log.error(
            f"Failed to instantiate "
            f"{test_class.__name__}: {exc}"
        )
        return False

    try:

        if hasattr(test_instance, "run"):
            result = test_instance.run(False)

        elif hasattr(test_instance, "testFunction"):
            result = test_instance.testFunction()

        else:
            summary_log.error(
                f"No runnable entrypoint found for "
                f"{test_class.__name__}"
            )
            return False

    except Exception as exc:
        summary_log.error(
            f"Failed running "
            f"{test_class.__name__}: {exc}"
        )
        return False

    time.sleep(2)

    return result is not False


def runL3TestInstances(
    summary_log,
    config_file,
    device_config_file,
    suite_config_path=None,
    rack_name=None,
    slot_number=None,
    slot_name=None,
):
    config_path = (
        Path(suite_config_path).resolve()
        if suite_config_path
        else Path(dir_path) / DEFAULT_CONFIG_FILE
    )

    if not config_path.is_file():
        summary_log.error(
            f"Config file not found: {config_path}"
        )
        return False

    with open(config_path, "r", encoding="utf-8") as fp:
        config = yaml.safe_load(fp) or {}

    active_platform = get_active_platform(
        config_file,
        summary_log,
        rack_name,
        slot_number,
        slot_name,
    )
    if active_platform is None:
        return False

    profile_type = get_profile_type(
        device_config_file,
        active_platform,
        summary_log,
    )
    if profile_type is None:
        return False

    summary_log.info(
        f"L3 profile type: {profile_type or 'unspecified'}"
    )
    entries = config.get("L3Tests", {}).get("tests", [])

    final_result = True
    executed = 0

    for entry in entries:

        if not entry.get("enabled", True):
            continue

        entry_profile = entry.get("profile", "common")
        if not applies_to_profile(entry_profile, profile_type):
            summary_log.info(
                f"Skipping repository '{entry.get('repo')}' for "
                f"profile_type [{profile_type}] (profile: [{entry_profile}])"
            )
            continue

        repo = entry["repo"]

        class_map = discover_tests(repo)

        for test_entry in entry.get("tests", []):
            if isinstance(test_entry, dict):
                test_name = test_entry.get("name")
                test_profile = test_entry.get("profile", "common")
            else:
                test_name = test_entry
                test_profile = "common"

            if not applies_to_profile(test_profile, profile_type):
                summary_log.info(
                    f"Skipping {test_name} from {repo}: profile "
                    f"[{test_profile}] does not apply to [{profile_type}]"
                )
                continue

            if not test_name:
                summary_log.error(
                    f"Missing test name in profile [{test_profile}] "
                    f"for repo '{repo}'"
                )
                final_result = False
                continue

            test_class = class_map.get(test_name)

            if test_class is None:
                summary_log.error(
                    f"Test class '{test_name}' "
                    f"not found in repo '{repo}'"
                )
                final_result = False
                continue

            summary_log.info(
                f"Running {test_name} from {repo}"
            )

            result = run_test_instance(
                test_class,
                summary_log,
                repo,
                config_file,
                device_config_file
            )

            final_result &= result
            executed += 1

    if executed == 0:
        summary_log.error(
            "No enabled tests found in configuration"
        )
        return False

    return final_result


def _parse_cli_args():

    parser = argparse.ArgumentParser(
        description="Unified VTS L3 RAFT Runner"
    )

    parser.add_argument(
        "--config",
        dest="config",
        required=True
    )

    parser.add_argument(
        "--deviceConfig",
        dest="device_config",
        required=True
    )

    parser.add_argument(
        "--suiteConfig",
        dest="suite_config",
        default=None
    )

    parser.add_argument(
        "--rack",
        dest="rack_name",
        default=None
    )

    parser.add_argument(
        "--slot",
        dest="slot_number",
        type=int,
        default=None
    )

    parser.add_argument(
        "--slotName",
        dest="slot_name",
        default=None
    )

    return parser.parse_args()


if __name__ == "__main__":

    args = _parse_cli_args()

    summary_log = logModule(
        "L3Tests",
        level=logModule.INFO
    )

    result = runL3TestInstances(
        summary_log=summary_log,
        config_file=args.config,
        device_config_file=args.device_config,
        suite_config_path=args.suite_config,
        rack_name=args.rack_name,
        slot_number=args.slot_number,
        slot_name=args.slot_name,
    )

    raise SystemExit(0 if result else 1)