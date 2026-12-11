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
 
import csv
import datetime
import io
import os
import re
import sys
import time
 
dir_path = os.path.dirname(os.path.realpath(__file__))
sys.path.append(os.path.join(dir_path, "../"))
 
from vts_helper import VTSTestHelperClass
from raft.framework.core.logModule import logModule
 
 
class L1L2TestClass(VTSTestHelperClass):
    """Runs all L1 and L2 VTS test suites in a single entrypoint."""
 
    def __init__(self, log: logModule = None):
        super().__init__(
            module_name="VTS",
            test_name="L1L2Test",
            qc_id="L1L2_001",
            setup_file_name="vts_l1l2_test_setup.yaml",
            test_config_file_name="vts_l1l2_test_setup.yaml",
            log=log,
        )
 
    def applies_to_profile(self, profile) -> bool:
        """True if a 'profile' value ("sink", "source", "common" or empty) applies to the configured profile_type."""
        profile = str(profile or "common").strip().lower()
        return not self.profile_type or profile in ("common", self.profile_type)

    def resolve_suite(self, suite: dict):
        """
        Resolve a setup suite entry for the configured profile_type (sink/source).

        'name' is either a string or a per-profile map, e.g. {sink: '[L2 dsAudio - Sink]', source: '[L2 dsAudio - Source]'}.
        A string name uses the suite's optional 'profile' key, otherwise 'Sink'/'Source' in the name
        decides; names with neither are common.
        Each test is either a string (common) or {name: <test>, profile: sink|source}.

        Returns:
            tuple: (suite_name, tests) where tests is None when not listed or empty (run all),
                   [] when every listed test is filtered out for this profile,
                   or (None, None) when the suite does not apply to this profile.
        """
        name = suite.get("name", "")
        if isinstance(name, dict):
            name = name.get(self.profile_type)
            if not name:
                return None, None
        else:
            profile = suite.get("profile")
            if not profile:
                match = re.search(r"\b(sink|source)\b", name, re.IGNORECASE)
                profile = match.group(1) if match else "common"
            if not self.applies_to_profile(profile):
                return None, None

        # An unlisted or empty 'tests' means run all; [] is returned only when profile filtering removes every test
        tests = suite.get("tests") or None
        if tests:
            tests = [
                t["name"] if isinstance(t, dict) else t
                for t in tests
                if not isinstance(t, dict) or self.applies_to_profile(t.get("profile"))
            ]
        return name, tests

    def record_test_summary(self, suite_name, test_case, result, duration):
        """Write one case result without changing RAFT wrapper bookkeeping."""
        if result == "SKIPPED":
            result_name = "SKIPPED"
        elif result is True:
            result_name = "PASSED"
        else:
            result_name = "FAILED"

        failed_step = self.log.stepNum if result_name == "FAILED" else ""
        failure = (
            f"Test Suite: {suite_name} Test Case: {test_case}"
            if result_name == "FAILED"
            else ""
        )
        row = io.StringIO()
        csv.writer(row, lineterminator="\n").writerow([
            suite_name,
            test_case,
            result_name,
            failed_step,
            failure,
            str(datetime.timedelta(seconds=duration)),
        ])
        self.summaryLog.csvLogger.info(row.getvalue().rstrip("\n"))

    def run_reported_case(self, suite_name, test_case, runner):
        """Run one case and keep RAFT step and summary outputs balanced."""
        start_time = time.monotonic()
        description = (
            f"Test Suite: {suite_name} Test Case: {test_case}"
        )
        self.log.stepStart(description)
        try:
            result = runner()
        except Exception:
            duration = time.monotonic() - start_time
            self.record_step_summary(suite_name, test_case, False)
            self.record_test_summary(
                suite_name,
                test_case,
                False,
                duration,
            )
            raise

        duration = time.monotonic() - start_time
        self.log.stepResult(result, description)
        self.record_step_summary(suite_name, test_case, result)
        self.record_test_summary(
            suite_name,
            test_case,
            result,
            duration,
        )
        return result

    def testFunction(self) -> bool:
        """Main executor filtering only L1/L2 suites from setup and running them."""
        if not self.test_prepare_function():
            self.log.error("Test preparation failed")
            return False
 
        final_result = True
 
        # Start UT menu once
        for i, ut_menu in enumerate(self.ut_menu):
            self.log.info(f"[Instance {i}] Starting test case...")
            ut_menu.start()
 
        test_suites = self.test_setup.fields.get("test", {}).get("suites", {})

        for suite_key, suite in test_suites.items():
            suite_name, test_cases = self.resolve_suite(suite)
            if suite_name is None:
                self.log.info(f"Skipping suite [{suite_key}]: not applicable to profile_type [{self.profile_type}]")
                continue

            if not (suite_name.startswith("[L1 ") or suite_name.startswith("[L2 ")):
                continue

            if test_cases == []:
                self.log.info(f"Skipping {suite_name}: no test cases for profile_type [{self.profile_type}]")
                continue

            # If no test_cases listed in setup, default to run ALL from catalog
            if not test_cases:
                self.log.info(f"No test_cases in setup for {suite_name}; defaulting to ALL from catalog")
                test_cases = ["all"]

            if len(test_cases) == 1 and test_cases[0] == "all":
                result = self.run_reported_case(
                    suite_name,
                    "Run all Test cases",
                    lambda: self.run_all(
                        suite_name,
                        use_all_wait_time=False,
                    ),
                )
                final_result = final_result and bool(result)
            else:
                for tc in test_cases:
                    result = self.run_reported_case(
                        suite_name,
                        tc,
                        lambda tc=tc: self.runTest(
                            suite_name,
                            tc,
                            use_all_wait_time=False,
                        ),
                    )
                    final_result = final_result and bool(result)

        # Stop UT menu
        for i, ut_menu in enumerate(self.ut_menu):
            self.log.info(f"[Instance {i}] Stopping test case...")
            ut_menu.stop()
 
        self.test_cleanup()
        return final_result
 
 
if __name__ == "__main__":
    summaryLogName = os.path.splitext(os.path.basename(__file__))[0] + "_summary"
    # Must not share the test's logger name, otherwise python's logging reuses it and every line is printed twice
    summaryLog = logModule(summaryLogName, level=logModule.INFO)
    test = L1L2TestClass(summaryLog)
    test.run(False)