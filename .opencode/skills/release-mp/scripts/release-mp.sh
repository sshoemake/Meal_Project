#!/usr/bin/env bash
#
# release-mp.sh - release driver for Meal_Project.
#
# Usage:
#   release-mp.sh status
#   release-mp.sh ship --bump <major|minor|patch|no-release> --title <title> [options]
#   release-mp.sh watch --pr <number>
#
# Run "release-mp.sh --help" for details.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null)" || {
  printf 'error: cannot find the git repository for %s\n' "$SCRIPT_DIR" >&2
  exit 1
}
cd "$ROOT_DIR"

BASE_BRANCH="${RELEASE_MP_BASE_BRANCH:-main}"
POLL_INTERVAL="${RELEASE_MP_POLL_INTERVAL:-15}"
CHECKS_TIMEOUT="${RELEASE_MP_CHECKS_TIMEOUT:-1800}"
CHECKS_REGISTER_TIMEOUT="${RELEASE_MP_CHECKS_REGISTER_TIMEOUT:-180}"
MERGE_TIMEOUT="${RELEASE_MP_MERGE_TIMEOUT:-900}"
RELEASE_TIMEOUT="${RELEASE_MP_RELEASE_TIMEOUT:-3600}"
RUN_REGISTER_TIMEOUT="${RELEASE_MP_RUN_REGISTER_TIMEOUT:-180}"

BUMP=""
TITLE=""
BODY=""
BODY_FILE=""
BODY_PATH=""
PR_NUMBER=""
ASSUME_YES=0
DRY_RUN=0
SKIP_TESTS=0
TESTS_RESULT="not run"

REPO=""
BRANCH=""
LATEST_TAG=""
V_MAJOR=0
V_MINOR=0
V_PATCH=0
PREDICTED=""
PR_URL=""
PR_STATE=""
HEAD_SHA=""
MERGE_SHA=""
MERGED_AT=""
RELEASE_TAG=""
RELEASE_URL=""
RELEASE_NAME=""
RELEASE_PUBLISHED=""
IMAGE_DIGEST=""
TMP_DIR=""

cleanup_tmp() {
  if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup_tmp EXIT

log()  { printf '%s\n' "$*"; }
info() { printf '  %s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die()  { printf 'error: %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Release Meal_Project.

Usage:
  release-mp.sh status
  release-mp.sh ship --bump <major|minor|patch|no-release> --title <title> [options]
  release-mp.sh watch --pr <number>

Ship options:
  --bump <bump>        Required. major, minor, patch, or no-release.
  --title <title>      Required. PR title.
  --body <text>        PR body text.
  --body-file <path>   PR body from a file (preferred).
  --yes                Actually push, create the PR, and merge.
  --dry-run            Run checks and print the plan; no writes.
  --skip-tests         Skip ./scripts/test-local.sh.
  -h, --help           Show this help.

Environment:
  RELEASE_MP_BASE_BRANCH             default: main
  RELEASE_MP_POLL_INTERVAL           default: 15 seconds
  RELEASE_MP_CHECKS_TIMEOUT          default: 1800 seconds
  RELEASE_MP_CHECKS_REGISTER_TIMEOUT default: 180 seconds
  RELEASE_MP_MERGE_TIMEOUT           default: 900 seconds
  RELEASE_MP_RELEASE_TIMEOUT         default: 3600 seconds
  RELEASE_MP_RUN_REGISTER_TIMEOUT    default: 180 seconds

A real ship requires a clean working tree and a branch with commits ahead of
origin/<base>. Use --dry-run while changes are still uncommitted.
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}

ensure_tmp() {
  if [[ -z "$TMP_DIR" ]]; then
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/release-mp.XXXXXX")"
  fi
}

repo_slug() {
  gh repo view --json nameWithOwner --jq .nameWithOwner
}

current_branch() {
  local branch
  branch="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
  [[ -n "$branch" ]] || die "HEAD is detached; check out a branch"
  printf '%s\n' "$branch"
}

latest_tag() {
  local tag
  while IFS= read -r tag; do
    if [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      printf '%s\n' "$tag"
      return 0
    fi
  done < <(git tag --list 'v*' --sort=-v:refname)
  return 1
}

load_latest() {
  if ! LATEST_TAG="$(latest_tag)"; then
    return 1
  fi
  local version="${LATEST_TAG#v}"
  IFS=. read -r V_MAJOR V_MINOR V_PATCH <<< "$version"
  if [[ ! "$V_MAJOR" =~ ^[0-9]+$ || ! "$V_MINOR" =~ ^[0-9]+$ || ! "$V_PATCH" =~ ^[0-9]+$ ]]; then
    die "could not parse version from tag: $LATEST_TAG"
  fi
  return 0
}

bump_version() {
  case "$1" in
    patch)      printf 'v%d.%d.%d\n' "$V_MAJOR" "$V_MINOR" "$((V_PATCH + 1))" ;;
    minor)      printf 'v%d.%d.0\n' "$V_MAJOR" "$((V_MINOR + 1))" ;;
    major)      printf 'v%d.0.0\n' "$((V_MAJOR + 1))" ;;
    no-release) printf '\n' ;;
    *)          die "invalid bump: $1" ;;
  esac
}

validate_bump() {
  case "$BUMP" in
    major|minor|patch|no-release) ;;
    *) die "--bump must be one of: major, minor, patch, no-release" ;;
  esac
}

check_auth() {
  if ! gh auth status >/dev/null 2>&1; then
    die "gh is not authenticated; run: gh auth login"
  fi
}

fetch_refs() {
  log "Fetching tags and $BASE_BRANCH..."
  if ! git fetch --tags --prune origin >/dev/null 2>&1; then
    die "git fetch failed"
  fi
  if ! git rev-parse --verify "origin/$BASE_BRANCH" >/dev/null 2>&1; then
    die "origin/$BASE_BRANCH not found"
  fi
}

check_label() {
  if ! gh api "repos/$REPO/labels/$BUMP" >/dev/null 2>&1; then
    die "label '$BUMP' does not exist in $REPO"
  fi
}

working_tree_count() {
  git status --porcelain | wc -l | tr -d '[:space:]'
}

assert_clean() {
  if [[ -n "$(git status --porcelain)" ]]; then
    log "Working tree changes:"
    git status --short
    die "working tree is dirty; commit the reviewed files before shipping"
  fi
}

assert_ahead() {
  local ahead
  ahead="$(git rev-list --count "origin/$BASE_BRANCH..HEAD")"
  if (( ahead == 0 )); then
    die "branch $BRANCH has no commits ahead of origin/$BASE_BRANCH"
  fi
}

run_tests() {
  if (( SKIP_TESTS )); then
    TESTS_RESULT="skipped (--skip-tests)"
    log "Skipping local tests (--skip-tests)."
    return 0
  fi
  if [[ ! -x ./scripts/test-local.sh ]]; then
    die "./scripts/test-local.sh is missing or not executable"
  fi
  log "Running ./scripts/test-local.sh ..."
  if ! ./scripts/test-local.sh; then
    die "local tests failed; not pushing or merging"
  fi
  TESTS_RESULT="passed"
  log "Local tests passed."
}

prepare_body() {
  if [[ -n "$BODY_FILE" ]]; then
    [[ -f "$BODY_FILE" ]] || die "PR body file not found: $BODY_FILE"
    BODY_PATH="$BODY_FILE"
    return 0
  fi

  ensure_tmp
  BODY_PATH="$TMP_DIR/pr-body.md"

  if [[ -n "$BODY" ]]; then
    printf '%s\n' "$BODY" > "$BODY_PATH"
    return 0
  fi

  {
    printf '## Summary\n\n'
    git log --pretty='- %s' "origin/$BASE_BRANCH..HEAD"
    printf '\n## Release\n\n'
    if [[ "$BUMP" == "no-release" ]]; then
      printf 'No release (no tag, GitHub Release, or image).\n'
    else
      printf '%s release; expected `%s`.\n' "$BUMP" "$PREDICTED"
    fi
  } > "$BODY_PATH"
}

print_plan() {
  local dirty
  dirty="$(working_tree_count)"

  log ""
  log "Release plan"
  info "Repository:      $REPO"
  info "Base branch:     $BASE_BRANCH"
  info "Release branch:  $BRANCH"
  info "Latest tag:      $LATEST_TAG"
  info "Bump:            $BUMP"
  if [[ "$BUMP" == "no-release" ]]; then
    info "Next version:    (none; no tag, release, or image)"
  else
    info "Next version:    $PREDICTED"
  fi
  info "PR title:        $TITLE"
  info "Release label:   $BUMP"
  if [[ -n "$BODY_FILE" ]]; then
    info "PR body:         $BODY_FILE"
  elif [[ -n "$BODY" ]]; then
    info "PR body:         inline text"
  else
    info "PR body:         generated from commits"
  fi
  if (( dirty > 0 )); then
    info "Working tree:    $dirty changed path(s); commit before shipping"
  else
    info "Working tree:    clean"
  fi
  info "Local tests:     $TESTS_RESULT"
  log ""
  log "Actions when shipped:"
  info "push $BRANCH to origin"
  info "create or reuse the PR with label '$BUMP'"
  info "wait for every PR check to pass"
  info "squash-merge the PR"
  info "wait for the Django Release Workflow for the PR head commit"
  if [[ "$BUMP" == "no-release" ]]; then
    info "verify no new tag or release was created"
  else
    info "verify $PREDICTED and its GitHub Release"
  fi
  info "switch to $BASE_BRANCH, fast-forward, and delete the local branch"
}

load_pr() {
  local line
  line="$(gh pr list --head "$BRANCH" --state all --limit 1 --json number,state,url \
    --jq 'if length == 0 then "" else .[0] | "\(.number)\t\(.state)\t\(.url)" end')"
  PR_NUMBER=""
  PR_STATE=""
  PR_URL=""
  if [[ -n "$line" ]]; then
    IFS=$'\t' read -r PR_NUMBER PR_STATE PR_URL <<< "$line"
  fi
}

ensure_single_label() {
  local labels l
  labels="$(gh pr view "$PR_NUMBER" --json labels --jq '.labels[].name')"
  for l in major minor patch no-release; do
    if [[ "$l" != "$BUMP" ]] && printf '%s\n' "$labels" | grep -Fxq "$l"; then
      gh pr edit "$PR_NUMBER" --remove-label "$l" >/dev/null
    fi
  done
  if ! printf '%s\n' "$labels" | grep -Fxq "$BUMP"; then
    gh pr edit "$PR_NUMBER" --add-label "$BUMP" >/dev/null
  fi
}

wait_for_checks() {
  local start now result
  start=$(date +%s)

  while :; do
    result="$(gh pr checks "$PR_NUMBER" --json name,state,bucket,link --jq '
      if length == 0 then "none"
      elif (map(select(.bucket == "fail" or .bucket == "cancel")) | length) > 0 then "fail"
      elif (map(select(.bucket == "pending")) | length) > 0 then "pending"
      else "pass" end' 2>/dev/null || true)"
    [[ -n "$result" ]] || result="none"

    case "$result" in
      pass)
        log "All PR checks passed."
        return 0
        ;;
      fail)
        log "PR checks failed:"
        gh pr checks "$PR_NUMBER" --json name,bucket,state,link \
          --jq '.[] | select(.bucket == "fail" or .bucket == "cancel") | "  - \(.name): \(.state) \(.link)"' || true
        die "not merging: PR checks failed"
        ;;
      pending)
        log "PR checks still pending..."
        ;;
      none)
        now=$(date +%s)
        if (( now - start > CHECKS_REGISTER_TIMEOUT )); then
          die "no PR checks registered after ${CHECKS_REGISTER_TIMEOUT}s"
        fi
        log "Waiting for PR checks to register..."
        ;;
    esac

    now=$(date +%s)
    if (( now - start > CHECKS_TIMEOUT )); then
      die "timed out after ${CHECKS_TIMEOUT}s waiting for PR checks"
    fi
    sleep "$POLL_INTERVAL"
  done
}

wait_for_mergeable() {
  local start now line mergeable merge_state
  start=$(date +%s)

  while :; do
    line="$(gh pr view "$PR_NUMBER" --json mergeable,mergeStateStatus \
      --jq '"\(.mergeable)\t\(.mergeStateStatus)"')"
    IFS=$'\t' read -r mergeable merge_state <<< "$line"

    case "$mergeable" in
      MERGEABLE)
        log "PR is mergeable (state: $merge_state)."
        return 0
        ;;
      CONFLICTING)
        die "PR has merge conflicts"
        ;;
      UNKNOWN|"")
        now=$(date +%s)
        if (( now - start > 120 )); then
          die "could not determine PR mergeability"
        fi
        log "Waiting for GitHub to compute mergeability..."
        ;;
      *)
        die "unexpected PR mergeable state: $mergeable"
        ;;
    esac
    sleep 5
  done
}

merge_pr() {
  local start now state
  log "Merging PR #$PR_NUMBER with a squash commit..."

  if gh pr merge "$PR_NUMBER" --squash --auto >/dev/null 2>&1; then
    log "Auto-merge enabled."
  else
    log "Auto-merge unavailable; merging directly."
    if ! gh pr merge "$PR_NUMBER" --squash; then
      if [[ "$(gh pr view "$PR_NUMBER" --json state --jq .state)" != "MERGED" ]]; then
        die "merge failed; inspect the PR: $PR_URL"
      fi
    fi
  fi

  start=$(date +%s)
  while :; do
    state="$(gh pr view "$PR_NUMBER" --json state --jq .state)"
    case "$state" in
      MERGED) break ;;
      CLOSED) die "PR was closed without merging" ;;
    esac
    now=$(date +%s)
    if (( now - start > MERGE_TIMEOUT )); then
      die "timed out after ${MERGE_TIMEOUT}s waiting for the PR to merge"
    fi
    sleep "$POLL_INTERVAL"
  done

  MERGE_SHA="$(gh pr view "$PR_NUMBER" --json mergeCommit --jq '.mergeCommit.oid')"
  if [[ -z "$MERGE_SHA" || "$MERGE_SHA" == "null" ]]; then
    die "could not determine the merge commit"
  fi
  log "Merged as $MERGE_SHA."
}

resolve_release_tag() {
  local merged_at="$1"
  gh release list --limit 30 --json tagName,createdAt \
    --jq "map(select(.createdAt >= \"$merged_at\")) | sort_by(.createdAt) | last | .tagName // empty" \
    2>/dev/null || true
}

wait_for_release() {
  local head_sha="$1"
  local start now line run_id run_status run_conclusion run_url new_latest
  local release_body

  log "Waiting for the release workflow for commit ${head_sha:0:7} ..."
  start=$(date +%s)

  while :; do
    line="$(gh run list --workflow release.yml --commit "$head_sha" --event pull_request --limit 1 \
      --json databaseId,status,conclusion,url \
      --jq 'if length == 0 then "" else .[0] | "\(.databaseId)\t\(.status)\t\(.conclusion)\t\(.url)" end')"
    if [[ -n "$line" ]]; then
      IFS=$'\t' read -r run_id run_status run_conclusion run_url <<< "$line"
      break
    fi
    now=$(date +%s)
    if (( now - start > RUN_REGISTER_TIMEOUT )); then
      die "release workflow did not start within ${RUN_REGISTER_TIMEOUT}s"
    fi
    log "Waiting for the release workflow to register..."
    sleep 5
  done

  log "Release workflow: $run_url"
  start=$(date +%s)
  while [[ "$run_status" != "completed" ]]; do
    now=$(date +%s)
    if (( now - start > RELEASE_TIMEOUT )); then
      die "release workflow timed out after ${RELEASE_TIMEOUT}s: $run_url"
    fi
    sleep "$POLL_INTERVAL"
    line="$(gh run view "$run_id" --json status,conclusion --jq '"\(.status)\t\(.conclusion)"')"
    IFS=$'\t' read -r run_status run_conclusion <<< "$line"
    log "Release workflow: $run_status"
  done

  if [[ "$run_conclusion" != "success" ]]; then
    die "release workflow failed ($run_conclusion): $run_url"
  fi
  log "Release workflow succeeded."

  git fetch --tags --prune origin >/dev/null 2>&1 || warn "could not fetch tags"

  if [[ "$BUMP" == "no-release" ]]; then
    if new_latest="$(latest_tag)"; then
      if [[ "$new_latest" != "$LATEST_TAG" ]]; then
        warn "expected no new tag, but the latest tag is now $new_latest"
      else
        log "No new tag created; latest remains $LATEST_TAG."
      fi
    fi
    return 0
  fi

  RELEASE_TAG=""
  if git rev-parse -q --verify "refs/tags/$PREDICTED" >/dev/null 2>&1; then
    RELEASE_TAG="$PREDICTED"
  else
    RELEASE_TAG="$(resolve_release_tag "$MERGED_AT")"
  fi
  if [[ -z "$RELEASE_TAG" ]]; then
    die "release workflow succeeded but no new release tag was found"
  fi

  line="$(gh release view "$RELEASE_TAG" --json tagName,name,url,publishedAt \
    --jq '"\(.tagName)\t\(.name)\t\(.url)\t\(.publishedAt)"' 2>/dev/null || true)"
  if [[ -n "$line" ]]; then
    IFS=$'\t' read -r RELEASE_TAG RELEASE_NAME RELEASE_URL RELEASE_PUBLISHED <<< "$line"
  else
    RELEASE_URL="https://github.com/$REPO/releases/tag/$RELEASE_TAG"
  fi

  release_body="$(gh release view "$RELEASE_TAG" --json body --jq .body 2>/dev/null || true)"
  IMAGE_DIGEST="$(printf '%s\n' "$release_body" | grep -Eo 'sha256:[0-9a-f]{64}' | head -n1 || true)"

  log "Release $RELEASE_TAG published."
}

cleanup_branch() {
  local current
  current="$(git branch --show-current 2>/dev/null || true)"

  if [[ "$current" == "$BRANCH" ]]; then
    if ! git switch "$BASE_BRANCH" >/dev/null 2>&1 && ! git checkout "$BASE_BRANCH" >/dev/null 2>&1; then
      warn "could not switch to $BASE_BRANCH"
      return 0
    fi
  fi

  git pull --ff-only origin "$BASE_BRANCH" >/dev/null 2>&1 || warn "could not fast-forward $BASE_BRANCH"

  if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
    git branch -D "$BRANCH" >/dev/null 2>&1 || warn "could not delete local branch $BRANCH (checked out elsewhere?)"
  fi

  git push origin --delete "$BRANCH" >/dev/null 2>&1 || true
  git fetch --tags --prune origin >/dev/null 2>&1 || true
}

report() {
  local repo_lower
  repo_lower="$(printf '%s' "$REPO" | tr '[:upper:]' '[:lower:]')"

  log ""
  log "Release summary"
  info "PR:            #$PR_NUMBER $PR_URL"
  info "Merge commit:  $MERGE_SHA"
  info "Bump:          $BUMP"

  if [[ "$BUMP" == "no-release" ]]; then
    info "Version:       no release (no tag, GitHub Release, or image)"
    info "Latest tag:    $LATEST_TAG"
  else
    info "Version:       $RELEASE_TAG"
    if [[ -n "$RELEASE_URL" ]]; then
      info "Release:       $RELEASE_URL"
    fi
    info "Image:         ghcr.io/${repo_lower}:${RELEASE_TAG}"
    if [[ -n "$IMAGE_DIGEST" ]]; then
      info "Image digest:  $IMAGE_DIGEST"
    fi
  fi
}

cmd_status() {
  [[ $# -eq 0 ]] || die "status takes no arguments"
  need_cmd git

  BRANCH="$(current_branch)"

  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    REPO="$(repo_slug 2>/dev/null || printf 'unknown')"
  else
    REPO="unknown (gh unavailable or not authenticated)"
  fi

  if ! git fetch --tags --prune origin >/dev/null 2>&1; then
    warn "could not fetch from origin; using local refs"
  fi

  log "Meal_Project release status"
  info "Repository:     $REPO"
  info "Branch:         $BRANCH"
  info "Working tree:   $(working_tree_count) changed path(s)"

  if git rev-parse --verify "origin/$BASE_BRANCH" >/dev/null 2>&1; then
    info "Ahead of origin/$BASE_BRANCH: $(git rev-list --count "origin/$BASE_BRANCH..HEAD") commit(s)"
  fi

  if load_latest; then
    info "Latest tag:     $LATEST_TAG"
    info "Next patch:     $(bump_version patch)"
    info "Next minor:     $(bump_version minor)"
    info "Next major:     $(bump_version major)"
  else
    info "Latest tag:     (none)"
  fi

  log ""
  log "Changed paths:"
  git status --short || true
}

parse_ship_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --bump)       [[ $# -ge 2 ]] || die "--bump requires a value"; BUMP="$2"; shift 2 ;;
      --bump=*)     BUMP="${1#*=}"; shift ;;
      --title)      [[ $# -ge 2 ]] || die "--title requires a value"; TITLE="$2"; shift 2 ;;
      --title=*)    TITLE="${1#*=}"; shift ;;
      --body)       [[ $# -ge 2 ]] || die "--body requires a value"; BODY="$2"; shift 2 ;;
      --body=*)     BODY="${1#*=}"; shift ;;
      --body-file)  [[ $# -ge 2 ]] || die "--body-file requires a value"; BODY_FILE="$2"; shift 2 ;;
      --body-file=*) BODY_FILE="${1#*=}"; shift ;;
      --yes|-y)     ASSUME_YES=1; shift ;;
      --dry-run)    DRY_RUN=1; shift ;;
      --skip-tests) SKIP_TESTS=1; shift ;;
      -h|--help)    usage; exit 0 ;;
      *)            die "unknown option: $1" ;;
    esac
  done
}

cmd_ship() {
  parse_ship_args "$@"

  [[ -n "$BUMP" ]] || die "--bump is required (major, minor, patch, or no-release)"
  [[ -n "$TITLE" ]] || die "--title is required"
  validate_bump

  need_cmd git
  need_cmd gh
  check_auth

  REPO="$(repo_slug)"
  BRANCH="$(current_branch)"
  if [[ "$BRANCH" == "$BASE_BRANCH" ]]; then
    die "refusing to release from $BASE_BRANCH; create a feature branch"
  fi

  fetch_refs
  if ! load_latest; then
    die "no vX.Y.Z tags found; create the first release manually"
  fi
  PREDICTED="$(bump_version "$BUMP")"
  check_label

  if [[ -n "$BODY_FILE" && ! -f "$BODY_FILE" ]]; then
    die "PR body file not found: $BODY_FILE"
  fi

  if (( ! DRY_RUN )); then
    if (( ! ASSUME_YES )); then
      print_plan
      die "refusing to ship without --yes; re-run with --yes after approval"
    fi
    assert_clean
    assert_ahead
  fi

  run_tests

  if (( DRY_RUN )); then
    print_plan
    log ""
    log "Dry run: nothing was committed, pushed, or merged."
    return 0
  fi

  print_plan
  ensure_tmp

  load_pr
  if [[ "$PR_STATE" == "MERGED" ]]; then
    log "PR #$PR_NUMBER is already merged; resuming at the release workflow."
    PR_URL="$(gh pr view "$PR_NUMBER" --json url --jq .url)"
    HEAD_SHA="$(gh pr view "$PR_NUMBER" --json headRefOid --jq .headRefOid)"
    MERGE_SHA="$(gh pr view "$PR_NUMBER" --json mergeCommit --jq '.mergeCommit.oid')"
    MERGED_AT="$(gh pr view "$PR_NUMBER" --json mergedAt --jq .mergedAt)"
    wait_for_release "$HEAD_SHA"
    cleanup_branch
    report
    return 0
  fi
  if [[ "$PR_STATE" == "CLOSED" ]]; then
    die "PR #$PR_NUMBER is closed without merging: $PR_URL"
  fi

  log "Pushing $BRANCH to origin..."
  git push --set-upstream origin "$BRANCH"

  prepare_body

  if [[ -z "$PR_NUMBER" ]]; then
    log "Creating pull request..."
    PR_URL="$(gh pr create --base "$BASE_BRANCH" --head "$BRANCH" --title "$TITLE" \
      --body-file "$BODY_PATH" --label "$BUMP")"
    PR_NUMBER="$(gh pr view "$BRANCH" --json number --jq .number)"
    log "PR #$PR_NUMBER: $PR_URL"
  else
    log "Using existing PR #$PR_NUMBER: $PR_URL"
    ensure_single_label
  fi

  HEAD_SHA="$(gh pr view "$PR_NUMBER" --json headRefOid --jq .headRefOid)"
  wait_for_checks
  wait_for_mergeable
  merge_pr

  MERGED_AT="$(gh pr view "$PR_NUMBER" --json mergedAt --jq .mergedAt)"
  wait_for_release "$HEAD_SHA"
  cleanup_branch
  report
}

cmd_watch() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --pr)   [[ $# -ge 2 ]] || die "--pr requires a value"; PR_NUMBER="$2"; shift 2 ;;
      --pr=*) PR_NUMBER="${1#*=}"; shift ;;
      -h|--help) usage; exit 0 ;;
      *)      die "unknown option: $1" ;;
    esac
  done

  [[ -n "$PR_NUMBER" ]] || die "--pr is required"
  need_cmd gh
  check_auth

  PR_URL="$(gh pr view "$PR_NUMBER" --json url --jq .url)"
  PR_STATE="$(gh pr view "$PR_NUMBER" --json state --jq .state)"
  if [[ "$PR_STATE" != "OPEN" ]]; then
    die "PR #$PR_NUMBER is $PR_STATE, not open: $PR_URL"
  fi
  log "Watching PR #$PR_NUMBER: $PR_URL"
  wait_for_checks
  wait_for_mergeable
  log "PR is mergeable."
}

main() {
  local cmd="${1:-}"
  if [[ -z "$cmd" ]]; then
    usage
    exit 1
  fi
  shift || true

  case "$cmd" in
    status)     cmd_status "$@" ;;
    ship)       cmd_ship "$@" ;;
    watch)      cmd_watch "$@" ;;
    help|-h|--help) usage ;;
    *)          die "unknown command: $cmd" ;;
  esac
}

main "$@"
