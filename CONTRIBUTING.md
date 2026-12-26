# Contributing

Use only fictional records and maintain the offline, educational scope. No real user data, credentials, network integrations, or operational security claims.

1. Fork and clone the repository, then use Python 3.10 or newer.
2. Run `python -m pip install -e ".[mcp]"`.
3. Run `python -m unittest discover -s tests -v` and `python docs/smoke_mcp.py`.
4. Include a regression test, document any format change, and keep inputs bounded.
5. Submit a focused pull request with expected behavior, test output, and limitations.

Do not include dependency credentials, private case files, or live service data in contributions.
