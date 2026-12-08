# SSK Security Review Skill

Run a security review following the Startup Security Kit AI review process.

## Steps

Execute the following steps in order.

### 1. Get the code to review

Check the working tree first, including new (untracked) files:

```bash
git status --short
```

Then get the diff in the following order. Use the first one that has changes.

1. Uncommitted changes (staged + unstaged) and untracked files

   ```bash
   git diff HEAD
   ```

   `git diff` does not show untracked files. Read the untracked files (`??` in `git status --short`) directly.
   If `git status --short` shows anything (including only untracked files), review these changes.

2. Branch changes against the default branch

   Find the base branch:

   ```bash
   git symbolic-ref --short refs/remotes/origin/HEAD
   ```

   If this fails (no remote, or `origin/HEAD` is not set), use `main`, or `master` if `main` does not exist
   (`git rev-parse --verify main`).
   If the current branch is the base branch itself, or the diff below is empty, go to 3.

   ```bash
   git diff <base>...HEAD
   ```

3. The most recent commit

   ```bash
   git diff HEAD~1
   ```

If there are both uncommitted changes and branch commits (for example, a review just before opening a pull request),
review them together so that committed changes are not skipped:

```bash
git diff $(git merge-base <base> HEAD)
```

Untracked files still need to be read directly.

If none of these produce a diff, do not guess. Ask the user what to review (files, directories, or a commit range).

If the diff is large, run the same command with `--stat` first (e.g. `git diff --stat <base>...HEAD`)
to see the whole change, then prioritize security-relevant files
(auth, tokens/secrets, external calls, logging, AI usage, CI/CD, dependencies).

State which diff you reviewed (command and range) at the top of the review.

### 2. Load ai-review.md

Read `startup-security-kit/docs/ai-review/ai-review.md` to understand the review process,
required review points, knowledge sources, and output format.

> **Note**: If `startup-security-kit/` does not exist, check:
> - Is the submodule initialized? Run: `git submodule update --init`
> - Is the local symlink in place? Run: `ls startup-security-kit/`

### 3. Read the relevant SSK documents

Use the **Review Points and Knowledge Sources** table in `ai-review.md` to pick the documents
that match the code under review, and read them.
Do not read or cite documents that are unrelated to the diff.

### 4. Run the review

Strictly follow the **Required Review Points** and **Output Format** defined in `ai-review.md`.
Each finding must include a **Reference** to the SSK document and section it is based on.

## Notes

- Do not mechanically list checklist items
- Only report findings tied to actual code
- If unsure, explicitly say "Needs confirmation"
- Do not over-report low-value issues

---

## Output Language

Output all review findings in **Japanese (日本語)**.

> To switch back to English (the default), remove this section or change the value to `English`.
