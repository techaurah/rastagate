# Contributing

Issues and small pull requests are welcome.

- Keep it standard library only, read-only, and network-free. RastaGate must never modify the tree it scans.
- Add a unit test for every new check. Remember the test suite itself runs on Windows, so guard fixtures that Windows refuses to create, such as reserved filenames.
- Keep findings specific: name the file, say what breaks on Windows, and say what to do instead.
- Run `python -m unittest -v` and `python rastagate.py . --fail-on high` before opening a pull request, and describe the change, the test result, and any risk in the pull request body.
