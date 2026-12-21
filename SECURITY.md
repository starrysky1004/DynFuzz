# Reporting security issues

Use the repository's private vulnerability reporting facility when enabled.
Otherwise, contact the repository maintainer through their GitHub profile to
arrange a private report before posting sensitive details publicly.

Include the affected commit, build configuration, input description, and observed
impact. Do not include third-party credentials or private source code.

Run instrumented programs with the privileges and isolation appropriate to
untrusted test inputs. DynFuzz does not sandbox the program under test.
