# 0048. One green CI run per commit

- Status: Accepted
- Date: 2026-12-24

## Context

A release took three runs of the same checks: on the branch, on `dev` and again on `main`, all on one commit. A run took
two minutes, most of it installing Home Assistant with pip. The release itself did not look at CI at all.

## Decision

- `scripts/check` runs ruff, mypy, the syntax check of the bundle and all tests with coverage at the same time. A
  developer and CI use the same script.
- CI installs with uv and is started by hand. It does not run again on `main`, which gets the same commit.
- `release.yml` refuses a commit without a green CI run.
- A newer run on a branch stops the older one.
- The tests do not wait for the seconds a real panel gets to react.

## Consequences

- A commit that reaches `main` without a green run is not released: run CI on its branch, then start Release again.
- The tests run in parallel, so a test must not depend on another one.
