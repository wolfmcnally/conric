---
title: "Conric — Product Brief"
date: 2026-11-20
status: draft
scope: Entry-point brief for this repository. States what Conric is and where its product contract is recorded.
---

# Conric — Product Brief

*Composable YAML configuration with leaf-owned schemas.*

## Thesis

Applications that layer several YAML configuration files need a deterministic composition order, a record of which file supplied each winning value, secrets kept as unresolved references rather than values, and validation owned by the part of the application that uses each section. Conric is a small Python library that provides explicit safe loading, ordered recursive composition, winning-value provenance, unresolved secret references and callable validation at nested paths, while callers keep their own schemas and product policy.

The current product contract is the package's [README](../README.md), [changelog](../CHANGELOG.md), [release procedure](../RELEASE.md) and [provenance notice](../PROVENANCE.md), with the executable contract in `tests/test_config.py` and `tests/test_package.py`. Version 1.0.0 stabilizes these interfaces and preserves the supported 0.1.0 configuration behavior.

## Catalog

Project briefs are listed in [AGENTS.md](../AGENTS.md#project-briefs).
