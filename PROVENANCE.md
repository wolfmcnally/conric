# Provenance and notices

Conric was created by Wolf McNally. Its original product code, documentation, synthetic examples/tests and same-holder scaffold inputs are covered by the [MIT license](LICENSE). The author's name is included in package metadata; no email address is included.

The clean source snapshot is selected by the explicit inventory in `export_public.py`. It contains product source and build/test inputs, with no inherited Git history, operational logs, private execution reports, local environments or agent instructions. Complete private originals remain separately retained. Export does not rewrite or delete them. An allowlist controls which files are copied; publication still requires review of their contents and the exact built artifacts.

PyYAML is an independently installed runtime dependency under its own MIT license, with attribution to its upstream authors. Conric's license does not relicense dependencies. The wheel and source archive do not vendor PyYAML or other third-party packages. The development lock retains testing, typing, lint and mutation tooling as development dependencies, including cosmic-ray; these tools are not bundled in the wheel. Retained private methodology tooling keeps its separate original notice.

The build backend is Hatchling 1.32.4. The [release procedure](RELEASE.md) records the chosen build epoch as an input, compares independent builds and records the actual runtime, build versions, member inventories and hashes. Those checks establish only their executed scope. They do not establish public availability, platform qualification beyond the recorded environment, integration acceptance or absence of every possible secret.
