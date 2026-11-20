# Welcome

Configuration for an application often lives in several YAML files that must be layered in a known order, with secrets kept out of the files and each part of the application checking only the settings it owns. Conric loads those files safely, composes them in order, records which file supplied each winning value, keeps secret references unresolved, and lets each leaf of the application validate its own section.

The package's own [README](https://github.com/wolfmcnally/conric#readme) is the reference for installation and the public API. This manual is maintained with the repository's documentation tooling, adapted from the [Agentic Coding Starter](https://github.com/wolfmcnally/agentic-coding-starter) methodology.
