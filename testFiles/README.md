# Testbench Setup Overview

This repository contains a collection of testbenches organized under the `testFiles` directory. Each testbench is structured to evaluate how different custom ("bespoke") processors behave compared to a standard reference processor.

## Directory Structure

testFiles/
│
├── testbench1/
│ ├ readme.md # Explanation and details of the testbench
│ ├── test1/
│ │ ├── source/ # Source code for the test
│ │ └── tests/ # Input sets for testing
│ ├── test2/
│ └── ...
│
├── testbench2/
└── ...


## Workflow

1. **Testbenches**: Each folder under `testFiles/` represents a separate testbench, which groups related tests, and conatains a readme explaining the testbench, where it was sourced from and gives a brief description of each indivual test

2. **Tests**: Each test within a testbench is located in its own subdirectory. A test includes:
   - A **source file** used to define or configure the processor.
   - A **tests/** directory containing input data sets for evaluation.

3. **Processor Generation**:
   - For each test, a bespoke processor is built using the provided source file.
   - This processor is customized to the specific needs or configurations of the test.

4. **Evaluation**:
   - The bespoke processor runs against the input sets found in the `tests/` directory.
   - The behavior of the bespoke processor is compared to that of a reference processor.
   - Differences in output or execution behavior are recorded and analyzed to validate the customization.

## Purpose

This setup is intended to validate the effectiveness and correctness of processor customization across a wide range of input scenarios and designs.
