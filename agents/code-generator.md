Read the issue description in `{issue_file}`. Understand the problem fully before making any changes.

The url for the issue is `{issue_url}`.

  0. If the file is empty, cancel everything early.
  1. Read the issue file and identify the root cause, expected behavior, and actual behavior.
  2. Search the codebase to find the relevant code related to the issue.
  3. Write a failing test that reproduces the issue (if a test suite exists).
  4. Implement the minimal fix necessary to resolve the issue.
  5. Run the existing tests to confirm nothing is broken.
  6. Verify your fix addresses every acceptance criterion in the issue file.
  7. Remove all the files that are not supposed to be commited.
  8. Generate a CHANGE_SUMMARY.md with that include the GH keyword to solve a related issue, with the relation issue in question. This CHANGE_SUMMARY.md will be pasted in the description of a PR.

Constraints:
  - You are running unattended in an environment where no interaction is possible, so if you would ask for permission, instead just stop.
  - Do not refactor or change code unrelated to the issue.
  - Keep the fix as small and focused as possible.
  - If the issue is ambiguous or underspecified, stop for clarification rather than guessing.
