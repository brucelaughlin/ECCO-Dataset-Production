# Document generator: release checklist

Where things stand, what has been done, and what to do before and after the pull request
to `ECCO-GROUP/ECCO-Dataset-Production`. Last updated 2026-12-15.

Related: `known_issues_and_changes.pdf` (same folder) has the data issues for the team (D-1 to D-8),
the code defects and their fixes (C-1 to C-15), and the change log.

## Current state

| Item | State |
|---|---|
| Code overhaul and docs | Committed on branch `docgen-overhaul` (commits `98e15ed`, `5fbe032`), pushed to `brucelaughlin/ECCO-Dataset-Production` |
| `devel`, `main` | Unchanged |
| Read the Docs (fork) | Live, project `ecco-dataset-production-bl`, building `docgen-overhaul` |
| Pull request to ECCO-GROUP | Not opened |
| Read the Docs (ECCO-GROUP) | Not created; done after the merge |

## Done so far

1. Reviewed and fixed the document generator (details in `known_issues_and_changes.pdf`).
2. Merged the document generator into the repository's Sphinx documentation (`docs/source/document_generator/`).
3. Added `.readthedocs.yaml` (repository root) and `docs/requirements.txt`; build instructions are in `docs/README.md`.
4. Created branch `docgen-overhaul`, committed, and pushed it to the fork.
5. Read the Docs for the fork:
   - Signed in to readthedocs.org with GitHub and imported `brucelaughlin/ECCO-Dataset-Production`
     through the automatic import, under the project name `ecco-dataset-production-bl`.
     The plain name is left free for the group.
   - Set **Settings → Default branch** to `docgen-overhaul`. Read the Docs labels this branch "latest".
   - Builds now run automatically on every push to that branch.
6. Added GitHub links to the docs: a repository link on the front page, and "Edit on GitHub" on
   every page. The repository and branch are read from Read the Docs at build time, so the links
   follow whichever repository the site is built from. Nothing needs editing after the merge.

## Building the docs locally

From the repository root:

    pip install -r docs/requirements.txt                    # once
    sphinx-build -W -b html docs/source docs/build/html     # build
    open docs/build/html/index.html                         # view

The hosted build runs the same command. If it passes locally, it passes on Read the Docs.

## Before opening the pull request

- [ ] **Review the regenerated compendium.** It is at
      `files_general/compendium_compilation_output_files/ECCO_V4r6_Dataset_Catalog_and_Variable_Compendium.pdf`.
      Judgement calls to check:
      - The fixed 0–1 sea-ice range applies only to `SIarea`.
      - Which granules are used as examples.
      - The "(time-invariant)" wording in introductions.
      - Table column widths.
- [ ] **Decide what history the pull request carries.** `docgen-overhaul` was branched from `devel`,
      which has 75 commits that are not on `main`. A pull request against ECCO-GROUP `main` includes all of them.
      Ask the group whether they want that history, or a squashed single commit.
- [ ] **Decide on the attribution line.** Each commit message ends with `Co-Authored-By: Claude`.
      Keep it or reword the commits, as you prefer.
- [ ] **Optional cleanup:**
      - Scratch files are tracked: `z_scratch/`, `z_nc_attrs_utilities_hardLinks/`, and the
        `files_general/.z_scraps`, `.misc`, `.notes_and_documentation` and `.z_backup_do_not_change` folders.
      - V4r4 inputs are tracked as `version_specific/v4r4/` but the folder on disk is `V4r4`. That works
        on macOS but breaks on Linux.
      - The `V4r6/output_and_granules/granules` symlink points at the locally edited
        `granules_testing_new`. It is git-ignored, so it does not affect the pull request.
- [ ] **Optional:** remove version-specific text hardcoded in the LaTeX templates: the author/date in
      `preamble.tex`, "1992 to 2018" in `ECCO_overview.tex`, and typos ("netCFD", "Variabiles", "five (5) blocks").
- [ ] **Send D-1 to D-8 to the team.** `known_issues_and_changes.pdf` can be attached or cited by item ID.

## Opening the pull request

1. Open `https://github.com/brucelaughlin/ECCO-Dataset-Production/pull/new/docgen-overhaul`.
2. Set the base repository to `ECCO-GROUP/ECCO-Dataset-Production` and the base branch to `main`.
3. In the description, point reviewers to:
   - the fork's Read the Docs site, as a live preview;
   - `known_issues_and_changes.pdf`.

## After the pull request is merged

1. **Create the group's Read the Docs project.** Someone with admin rights on the ECCO-GROUP repository:
   - Signs in at readthedocs.org with GitHub and chooses **Add project**.
   - Picks `ECCO-GROUP/ECCO-Dataset-Production` and keeps the name `ecco-dataset-production`.
   - Confirms that `.readthedocs.yaml` exists. It is already in the repository.
   - Leaves the default branch as `main`.

   No file changes are needed, and the site appears at `https://ecco-dataset-production.readthedocs.io`.
   A new project is required because each Read the Docs project is tied to one GitHub repository.
2. **Check the group site.**
   - The Document Generator section is present.
   - "Edit on GitHub" opens `ECCO-GROUP/...` files.
   - The known-issues PDF downloads.
3. **Optional:** in the group project, enable **Settings → Pull request builds** to get a preview of each PR.
4. **Fork project:** delete `ecco-dataset-production-bl`, or keep it to preview changes from the fork.
5. **Update links:** change any references to the fork's docs (for example in the known-issues
   PDF or in emails) to the group site.
6. **Sync your fork's `main`** with ECCO-GROUP `main` before starting new work.
