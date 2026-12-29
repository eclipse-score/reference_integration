# Feature Integration Tests

This directory contains Feature Integration Tests for the S-CORE project. It includes Python test cases that orchestrate test scenarios implemented in Rust and C++ to validate that features work together correctly.

Feature Integration Tests (FIT) answer **"does the feature behave correctly?"**: white-box tests against the module APIs, run through [ITF](https://github.com/eclipse-score/itf) in a Docker container on Linux and on the QNX aarch64 image in QEMU. They check specific behaviour in depth and verify feature requirements. Whether the integrated platform runs on the real images is checked by the Platform Integration Tests in [`platform_integration_tests/`](../platform_integration_tests); see [Step 6 of the integration process](../docs/integration_process/step_6_integration_tests.rst).

## Structure

- `test_cases/` — Python-based integration test cases
  - `conftest.py` — Pytest configuration and fixtures
  - `fit_scenario.py` — Base scenario class and helpers for files on the target
  - `requirements.txt` — Python dependencies
  - `BUILD` — Bazel build and test definitions
  - `tests/` — Test cases organized by feature area
- `test_scenarios/` — Test scenario implementations
  - `rust/` — Rust-based test scenarios
  - `cpp/` — C++-based test scenarios
- `configs/` — Configuration files for ITF execution (DLT, QEMU bridge, etc.), used by the platform integration tests and by the FITs on QNX

## Running Tests

### Python Test Cases (scenario-based FIT)

Python tests are managed with Bazel and Pytest. On Linux they need Docker. To run all integration tests:

```sh
bazel test --config=linux-x86_64 //feature_integration_tests/test_cases:fit
```

To run specific test suites:

```sh
bazel test --config=linux-x86_64 //feature_integration_tests/test_cases:fit_rust
bazel test --config=linux-x86_64 //feature_integration_tests/test_cases:fit_cpp
```

To run them on the QNX aarch64 image in QEMU (prerequisites: see [Build and run showcases on QNX aarch64](../README.md#build-and-run-showcases-on-qnx-aarch64)):

```sh
bazel test --config=itf-qnx-aarch64 //feature_integration_tests/test_cases:fit
# or on the QNX x86_64 image (not part of CI)
bazel test --config=itf-qnx-x86_64 //feature_integration_tests/test_cases:fit
```

Pytest runs on the host, the scenario executables run on the ITF target. `temp_dir` is a directory on the target: use `write_file_on_target` and `read_file_on_target` from `fit_scenario.py` for the files in it.

## Quick try

Run a quick smoke of the FIT harness (lists scenarios or runs a small subset):

```bash
# List available Rust scenarios
bazel run //feature_integration_tests/test_scenarios/rust:rust_test_scenarios -- --list-scenarios

# Run all FIT tests (streaming output)
bazel test --config=linux-x86_64 //feature_integration_tests/test_cases:fit --test_output=streamed
```

### Test Scenarios

Test scenarios can be listed and run directly for debugging:

```sh
bazel run //feature_integration_tests/test_scenarios/rust:rust_test_scenarios -- --list-scenarios
bazel run --config=linux-x86_64 //feature_integration_tests/test_scenarios/cpp:cpp_test_scenarios -- --list-scenarios
```

## Updating Python Requirements

To update Python dependencies:

```sh
bazel run //feature_integration_tests/test_cases:requirements.update
```
