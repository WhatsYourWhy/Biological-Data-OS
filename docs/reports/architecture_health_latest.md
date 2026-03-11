# Architecture Health Report

Generated at: `2026-03-11T02:56:09.922368+00:00`

Overall status: **PASS**

## Check results

- ✅ **Architecture invariants** — `pytest -q tests/architecture/test_invariants.py`
- ✅ **Package boundaries** — `pytest -q tests/architecture/test_package_boundaries.py`
- ✅ **Boundary import guard** — `python scripts/check_boundaries.py`

## Raw output

### Architecture invariants
```text
....                                                                     [100%]
4 passed in 0.79s
```

### Package boundaries
```text
..                                                                       [100%]
2 passed in 0.05s
```

### Boundary import guard
```text
boundary checks passed
```
