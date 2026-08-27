# Nemotron 120B Preliminary Trial (Development / Non-Final)

**Note:** This directory contains early development and implementation validation runs performed using `nvidia/nemotron-3-super-120b-a12b:free`.

These runs served to:
1. Validate the frozen artifact adapter and schema `FrozenInvestigation`
2. Test the `GroundedReporter` pipeline logic
3. Expose the over-deletion failure mode (17.5% retention in naive implementation vs 100% in repair-first)

**These runs are NOT part of the locked primary benchmark**, which uses `openai/gpt-oss-120b:free`.
