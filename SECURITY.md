# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x (current tree, not yet tagged) | Yes |

There are no older releases.

## What this project is

Atlas is a local command-line program. The default data sources (CFTC, Yahoo Finance, FRED, and the Federal Reserve H.10 page) are public and do not use an API key. The program does not send orders and does not connect to a broker.

A paid back-adjusted futures provider (Norgate or Databento) can be plugged in later. That path is not connected. Do not commit credentials for it.

## Reporting a vulnerability

Please do not open a public issue for a security problem.

Use GitHub private vulnerability reporting:

<https://github.com/mentriix/atlas/security/advisories/new>

Include what you did, the Atlas version or commit, and the effect. There is no bug bounty.

If you cannot use private advisories, contact the maintainer Daniel Racu through the GitHub account [mentriix](https://github.com/mentriix) without pasting secrets into a public issue, pull request, or commit.

## Out of scope

- The Paper mockups linked from `docs/frontend/` are design files, not a deployed service of this repository.
- Availability of third-party data sites (CFTC, Yahoo, FRED).
- Trading losses from using a bias label. Atlas is not financial advice. See the disclaimer in `README.md`.
