# Contributing to RivenCore

Thank you for helping improve RivenCore. This project is an independently
maintained fork of aioquic 1.9.3, focused on HTTP/3 and WebTransport for the
RivoraEcosystem. Read the [project notice](https://github.com/RivoraEcosystem/rivencore/blob/main/Notice.md)
for attribution and license information.

## Getting started

Build and test commands are the same as the current repository setup. From
the repository root, install the project and its development requirements:

```console
pip install -e . -r requirements/examples.txt -r requirements/lint.txt -r requirements/test.txt
```

Work on a branch and open a pull request against this repository's `main`
branch. Do not open issues or pull requests, or post comments or reviews on
GitHub on behalf of the project unless a maintainer has explicitly asked you
to do so.

## Correctness and scope

Use the relevant RFC as the authority for protocol behavior. For HTTP/3,
consult RFC 9114 and related specifications; for WebTransport, use the
specification revision targeted by the change. Explain the applicable
requirements and any behavior changes in code comments or commit messages.

Keep changes focused. Reuse existing helpers and follow the surrounding
RivenCore code patterns. Consider effects on other code paths and how
malformed or hostile peer input could exercise the change.

## Code style

Prefer readable, idiomatic Python. Use f-strings for string formatting;
logger calls should retain lazy `%` arguments. Add new functions, methods,
stubs, and tests in alphabetical order where that matches the surrounding
file. Avoid unrelated reformatting.

Comments should be short sentences, with a capital letter and a period. State
the reason for non-obvious behavior and cite the relevant RFC section where
useful.

## Tests and checks

Add or update tests for behavior changes. For changes involving timers, loss,
PTO, or retransmission, follow the conventions in
`QuicConnectionTimelineTest` in `tests/test_connection.py`.

Before submitting, run the repository checks from the root:

```console
python -m unittest discover -v
ruff check
ruff format --check
mypy
check-manifest
codespell
```

## Security issues

Do not report security vulnerabilities in public issues, discussions, or
pull requests. Follow the private reporting instructions in
[SECURITY.md](https://github.com/RivoraEcosystem/rivencore/blob/main/SECURITY.md).

## Commit messages

Keep the subject concise and imperative. Use the body to explain why the
change is needed and any non-obvious reasoning. Avoid narrating each changed
file or restating the diff.
