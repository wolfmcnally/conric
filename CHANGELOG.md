# Changelog

## 1.0.1

Repository tests clean up temporary script environments and traces. The public configuration API, export inventory and dependencies are unchanged.

## 1.0.0

The public Python API is stable. Callers can keep their configuration files, validation functions and secret references unchanged. Loading, precedence, provenance, redaction and validation behave as in 0.1.0. No data migration is needed.

## 0.1.0

The initial release introduced explicit safe YAML loading, ordered recursive composition, winning-value provenance, unresolved secret references and leaf-owned callable validation. Includes a typed Python API and a synthetic nested-schema example. Loading performs no credential resolution, network or model calls.

Original code is MIT. The initial release treated the API as experimental.
