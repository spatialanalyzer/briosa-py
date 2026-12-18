# Releasing PyPI clients

Client `0.7.0` targets Server `0.14.0` on both exact SpatialAnalyzer
releases. The packages pin the `0.14.0-dev.4` protocol checkpoint from
Briosa source `5f4016bb` and require compatibility major 4, revision 1
or later. The [item reference migration](README.md#item-references-after-client-060)
changes 95 inputs and the result of `construct_tcp_fixture`. The release
checks require the new clients to reject `0.9.2`, `0.10.0` and `0.13.1`
before launch. Check both the source fixture and the built wheel against
the server revision in `protocol.lock.json`. Before publishing, also
confirm that both wheels reject a server that declares revision 0, such
as `0.14.0-dev.2`. An intermediate local `0.14.0-dev.3` build declares
revision 1 and lacks the other 91 item inputs. Never use it as the
compatible server.

Client `0.6.0` remains the published release for `0.14.0-dev.2`. Its
packages pin that checkpoint and accept revision 0 and later within
major 4. Their object fields cannot express item-only types such as
TCP Fixture. If you roll back to 0.6.0 on a 4.1 server, construction can
finish before the server discovers that it cannot return the item as an
object. A missing fixture type can also cause a completed failure with
0.7.0. Both cases raise `BriosaOperationError` without calling the observer.
Check `failure.execution_disposition` and `failure.replay_guidance`. Inspect
the job without repeating the call. Keep Client `0.5.3` for Servers
`0.10.0` through `0.13.1`.

This procedure does not establish licensed runtime or enterprise Artifactory
validation, which remain outstanding before v1.0 promotion.

## Registry setup

Configure a pending PyPI trusted publisher for each of
`briosa-2024-1-0508-5` and `briosa-2026-1-0529-7`, using GitHub organization
`spatialanalyzer`, repository `briosa-py`, and workflow `release.yml`. Use environment
`pypi` for SA 2024 and `pypi-2026.1.0529.7` for SA 2026. Pending publishers for
different project names must have distinct configurations. No API token is
needed. The initial projects may be owned by the
maintainer's individual account while organization approval is pending, then
transferred to the `spatialanalyzer` organization without renaming packages.

Create both GitHub environments. Restrict each one's deployments to the branch
`main` (no tags), require the maintainer as reviewer, and turn off administrator
bypass. Trusted-publisher repository, workflow, and environment names must match
exactly and stay unchanged. Only the publishing job receives `id-token: write`, and
only the draft-release job receives `contents: write`; builds have read-only
permissions and never receive publishing credentials.

## Release procedure

Releases are published by dispatching `release.yml` on `main`, so only reviewed
code is published. The `v<version>` tag is created last, when the maintainer
publishes the draft GitHub release.

1. Update both targets' package versions together, review the PR, and merge with
   all CI checks passing. Keep target-specific package names and stable imports.
   Each target README is also that package's PyPI description, which can't be
   changed once published, so in the same PR check that both describe the
   release:
   - the Package Identity command installs the release version from PyPI, with
     no local wheel path;
   - the compatibility paragraph under "Server selection" gives the package
     version, behavioral contract, protocol checkpoint or release, and the
     servers it rejects, with no development-checkout wording.

   In the same PR, give the release version in the root README's "Client
   version" column and in this guide's opening paragraph, with no "unreleased"
   or "next version" wording.

   0.4.0 and 0.5.0 both shipped development-checkout wording in the target
   READMEs. At 0.4.0 the root README and this guide still gave 0.3.0, and at
   0.5.0 they called it unreleased and the next version.
2. Optional dry run: dispatch `release.yml` on `main`, or on a branch, with
   `version=<version>` and `publish=false`. It runs the release checks and the
   complete CI matrix (protocol drift, conformance, tests, formatting, packaging,
   and installed-package smoke checks) and publishes nothing. Download the
   `packages-<SA target>` artifacts when needed for inspection.
3. Dispatch `release.yml` on `main` with `version=<version>` (without `v`) and
   `publish=true`. The workflow rejects tag refs, branches other than `main`, a
   version that differs from either target's package version, wrong target
   identities, and an existing `v<version>` tag at another commit. It rebuilds and
   validates both targets, then creates a draft GitHub release for `v<version>` at
   the run's commit with generated notes, before any registry write. The draft
   step fails if that tag's release is already published or a draft for it
   belongs to another commit; a draft for the same commit is reused. The run
   then waits for the `pypi` and `pypi-2026.1.0529.7` deployment approvals.
4. The maintainer approves both deployments. Publishing downloads only artifacts from
   its own successful workflow run. No source build runs in the publishing job.
5. Verify installation from the actual registry in a clean consumer environment
   for each target. Check package version, exact SA target, and the stable public
   namespace/import. These checks must not start SpatialAnalyzer.
6. Complete the draft: link both registry packages and record the publishing run
   and clean-consumer verification results. Publishing the draft creates the
   `v<version>` tag at the release commit.

Agents never approve environment deployments or publish draft releases; the
maintainer does both.

## Partial failures

Registry versions are immutable. Publication is not atomic across the two
products. Inspect registry state after any failed or interrupted run before
retrying. Rerun only failed jobs when one target succeeded; a rerun of failed jobs
reuses the same commit, version, and draft release, and needs the deployment
approval again. Do not overwrite, delete, or silently skip an existing release. If
a published artifact needs a change, review and publish a new patch version. A
draft left by a run that published nothing can be deleted before dispatching again.

## Workflow action pins

Every remote action is pinned to a full commit SHA with a version comment.
GitHub's Actions setting "Require actions to be pinned to a full-length commit
SHA" is on, so a workflow that references a tag or branch fails to start.
Dependabot proposes grouped pin updates weekly, once a release is a week old.
Before merging one, check that each new SHA is the upstream tag's commit. Don't merge one while a release run is
in progress: it changes workflow files on `main`, which can make GitHub refuse the
draft release.

## If the draft release is refused

GitHub does not let the workflow token create a release whose commit has workflow
files that differ from `main`, for example when a workflow change merges while the
run waits. The draft step then fails before anything is published, and its job
summary repeats these steps. To release the approved commit unchanged:

1. Push the tag at the run's commit with your own credentials over SSH:
   `git push git@github.com:spatialanalyzer/briosa-py.git <commit>:refs/tags/v<version>`.
   The release tag ruleset lets organization owners create it.
2. Use **Re-run failed jobs** on the same run. With the tag in place GitHub creates
   no tag, so the draft and publishing continue from the same commit and packages.
3. If the draft is still refused, create it on the Releases page from the existing
   tag, save it as a draft, and use **Re-run failed jobs** again. The draft step
   reuses a draft whose tag points at the run's commit.
