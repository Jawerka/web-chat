# Quickstart

Run pytest -q tests/test_subagent_runner.py, then the fixed evaluation harness. Expected: authorized scoped images become image_url parts; foreign/missing images are excluded with warnings; SD outputs are marked unverified unless the output itself is passed to vision. No production SD call is required.
