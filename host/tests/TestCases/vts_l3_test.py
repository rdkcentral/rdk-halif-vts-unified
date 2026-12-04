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
    suite_config_path=None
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

    entries = config.get("L3Tests", {}).get("tests", [])

    final_result = True
    executed = 0

    for entry in entries:

        if not entry.get("enabled", True):
            continue

        repo = entry["repo"]

        class_map = discover_tests(repo)

        for test_name in entry.get("tests", []):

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
        suite_config_path=args.suite_config
    )

    raise SystemExit(0 if result else 1)