---
name: homework-scaffold
description: Scaffold a new programming assignment with stencil, with a web stack, an optional database and a QED grading bundle with one test suite per part. Use when asked to create a new homework or assignment, add grading tests for its parts, or prepare a QED bundle from a stencil package.
---

# Scaffold an assignment

## 1. Read first

Read the project's `.config.yaml` and the newest existing assignment like the one
asked for. Match its layout, naming and part count.

## 2. Add the package

```yaml
packages:
  hw1:
    package_type: zip
    package_name: hw1.zip
    docs: [README.md]
    services: [web]        # add mysql for a database
    stack: static          # php, static, node, python, custom, ./folder or repo@tag
    qed:
      parts: [p1, p2]
      tests: tests         # tests/P1.*, tests/P2.*; omit for smoke tests
```

Where the code goes and what lints it depends on the stack; see `docs/stacks.md`
in the stencil repository.

## 3. Write the handout and the suites

- `README.md`: what each part must do, with the exact strings the tests look for.
- One suite per part (`P1.sh`, or `P1.spec.ts` with `qed.grader: playwright`). Each grades its own part only.
- A reference solution, run against the suites. A suite that has never passed
  against a solution, and failed against the starter, is not finished.

## 4. Generate and check

```bash
stencil gen hw1
cd hw1 && make up     # try the solution
make lint && make down
```

Never edit generated files. Change the config, the handout, the suites or the
stack, then generate again. Upload `hw1/qed/` as described in its `README.md`.

## Do not

- Put instructor solutions anywhere a student package or the `qed/` folder
  includes them, unless a suite must carry the answer to grade with it.
- Point `stack:` at a repository you have not read. A stack's Dockerfiles run
  when the image is built.
