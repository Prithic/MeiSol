# Contributing to MeiSol

Thank you for helping improve multilingual voice integrity. MeiSol is an experimental research prototype. The submitted hackathon snapshot is intentionally frozen; maintenance proposals should be made separately.

## Local development

Use Python 3.11 or later in a virtual environment.

```sh
python -m pip install -e ".[dev,browser]"
python -m pytest -q
python scripts/eval_business_18.py
```

Run the inspector in offline mode by setting `DEMO_MODE=true` in your shell before running `python scripts/serve_inspector.py`. Open http://127.0.0.1:8765/. See the README for browser acceptance and optional dataset setup. Do not run live provider tests unless you have credentials, permission and an approved budget.

## Changes and evidence

- Open an issue or a focused pull request with the problem, minimal reproduction, expected behavior and tests.
- Add regression coverage for parser, translation, state mutation or approval changes.
- Distinguish real recordings, synthesized round-trips, injected faults and reference-text evaluations. Report denominators, exclusions and limitations.
- Use fictional orders and consented, publication-authorized material. Never commit keys, restricted preview artifacts, participant records or private documents.
- Keep the existing review and authorization boundaries intact. Avoid unconditional claims of safety.

Confirm that you have permission to contribute the material you submit. Do not copy third-party code or datasets without applicable permission and attribution. Original MeiSol contributions are intended to be available under the [MIT License](LICENSE). Preserve applicable third-party licenses and attribution; see [third-party notices](THIRD_PARTY_NOTICES.md).
