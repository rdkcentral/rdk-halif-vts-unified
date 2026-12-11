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
 
import os
import re
import sys
 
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
                step_totals = {
                    key: getattr(self.log, key)
                    for key in (
                        "totalSteps",
                        "totalStepsPassed",
                        "totalStepsFailed",
                        "totalStepsSkipped",
                    )
                }
                completed_step_numbers = set(self.log.failedSteps)
                summary_start_time = self.summaryLog.testStartTime
                summary_test_name = self.summaryLog.testName
                summary_qc_id = self.summaryLog.qcId
                self.summaryLog.testStart("Run all Test cases", suite_name)
                self.log.stepStart(f"Test Suite: {suite_name} Run all Test cases")
                result = self.run_all(suite_name, use_all_wait_time=False)
                final_result = final_result and bool(result)
                self.log.stepResult(result, f"Test Suite: {suite_name} Run all Test cases")
                self.record_step_summary(
                    suite_name,
                    "Run all Test cases",
                    result,
                )
                test_case_name = "Run all Test cases"
            else:
                for tc in test_cases:
                    step_totals = {
                        key: getattr(self.log, key)
                        for key in (
                            "totalSteps",
                            "totalStepsPassed",
                            "totalStepsFailed",
                            "totalStepsSkipped",
                        )
                    }
                    completed_step_numbers = set(self.log.failedSteps)
                    summary_start_time = self.summaryLog.testStartTime
                    summary_test_name = self.summaryLog.testName
                    summary_qc_id = self.summaryLog.qcId
                    self.summaryLog.testStart(tc, suite_name)
                    self.log.stepStart(f"Test Suite: {suite_name} Test Case: {tc}")
                    result = self.runTest(suite_name, tc, use_all_wait_time=False)
                    final_result = final_result and bool(result)
                    self.log.stepResult(result, f"Test Suite: {suite_name} Test Case: {tc}")
                    self.record_step_summary(suite_name, tc, result)
                    for key, previous in step_totals.items():
                        setattr(
                            self.summaryLog,
                            key,
                            getattr(self.log, key) - previous,
                        )
                    self.summaryLog.failedSteps = {
                        step: message
                        for step, message in self.log.failedSteps.items()
                        if step not in completed_step_numbers
                    } or {"": ""}
                    self.summaryLog.testResult(f"{suite_name}: {tc} Finished")
                    self.summaryLog.testStartTime = summary_start_time
                    self.summaryLog.testName = summary_test_name
                    self.summaryLog.qcId = summary_qc_id
                continue

            for key, previous in step_totals.items():
                setattr(
                    self.summaryLog,
                    key,
                    getattr(self.log, key) - previous,
                )
            self.summaryLog.failedSteps = {
                step: message
                for step, message in self.log.failedSteps.items()
                if step not in completed_step_numbers
            } or {"": ""}
            self.summaryLog.testResult(
                f"{suite_name}: {test_case_name} Finished"
            )
            self.summaryLog.testStartTime = summary_start_time
            self.summaryLog.testName = summary_test_name
            self.summaryLog.qcId = summary_qc_id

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