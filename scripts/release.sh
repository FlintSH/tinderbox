#!/usr/bin/env bash
# Cut a SemVer GitHub release for whatever reached main since the last release.
#
#   scripts/release.sh status                    what the next release would contain
#   scripts/release.sh next-version [SHA]        print only the next SemVer tag
#   scripts/release.sh publish SHA NOTES         release SHA with the bullet list in NOTES
#   scripts/release.sh publish SHA --plain       release SHA with commit subjects as notes
#   scripts/release.sh publish SHA --auto-notes  release SHA with GitHub generated notes
#
# Versions follow SemVer (v0.2.0, v0.2.1, v0.3.0) and ignore older date-based
# v2026.* tags. `status` and `next-version` exit 3 when there is nothing new.
# `publish` refuses a SHA that is not on origin/main or is already released, and
# notes that are empty, too long, or contain a token.
set -euo pipefail

DRY_RUN=0
ARGS=()
for arg in "$@"; do
  if [ "$arg" = "--dry-run" ]; then
    DRY_RUN=1
  else
    ARGS+=("$arg")
  fi
done

CMD="${ARGS[0]:-}"
case "$CMD" in
  status|next-version|publish) ;;
  *) sed -n 2,13p "$0"; exit 2 ;;
esac

ROOT="${TINDERBOX_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"; cd "$ROOT"
BRANCH="${TINDERBOX_BRANCH:-main}"
git fetch -q --tags origin "$BRANCH"
HEAD_SHA="$(git rev-parse "origin/$BRANCH")"

latest_semver_tag() {
  local ref="${1:-origin/$BRANCH}"
  git tag --merged "$ref" 2>/dev/null \
    | awk '
        match($0, /^v([0-9]+)\.([0-9]+)\.([0-9]+)$/) {
          v = substr($0, 2)
          split(v, p, ".")
          if (p[1] + 0 < 2000) {
            printf "%010d.%010d.%010d %s\n", p[1] + 0, p[2] + 0, p[3] + 0, $0
          }
        }
      ' \
    | LC_ALL=C sort \
    | tail -n 1 \
    | awk '{print $2}'
}

read_version_at() {
  local sha="$1" raw=""
  raw="$(git show "$sha:VERSION" 2>/dev/null || true)"
  if [ -z "$raw" ] && [ -f "$ROOT/VERSION" ]; then
    raw="$(cat "$ROOT/VERSION" 2>/dev/null || true)"
  fi
  raw="$(printf '%s' "$raw" | tr -d '[:space:]')"
  raw="${raw#v}"
  if [[ "$raw" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)$ ]]; then
    printf '%s\n' "$raw"
  fi
}

semver_gt() {
  local a="${1#v}" b="${2#v}"
  local a1 a2 a3 b1 b2 b3
  IFS=. read -r a1 a2 a3 <<< "$a"
  IFS=. read -r b1 b2 b3 <<< "$b"
  a1=$((10#${a1:-0})); a2=$((10#${a2:-0})); a3=$((10#${a3:-0}))
  b1=$((10#${b1:-0})); b2=$((10#${b2:-0})); b3=$((10#${b3:-0}))
  if [ "$a1" -ne "$b1" ]; then [ "$a1" -gt "$b1" ]; return; fi
  if [ "$a2" -ne "$b2" ]; then [ "$a2" -gt "$b2" ]; return; fi
  [ "$a3" -gt "$b3" ]
}

detect_bump() {
  local last_tag="$1" target_sha="$2"
  local forced="${TINDERBOX_BUMP:-}"
  if [ -n "$forced" ] && [ "$forced" != "auto" ]; then
    case "$forced" in
      patch|minor|major)
        if [ -z "$last_tag" ]; then
          echo "initial"
        else
          echo "$forced"
        fi
        return
        ;;
      *)
        echo "invalid TINDERBOX_BUMP '$forced' (expected auto, patch, minor, or major)" >&2
        exit 1
        ;;
    esac
  fi

  local ver_file
  ver_file="$(read_version_at "$target_sha")"
  if [ -z "$last_tag" ]; then
    echo "initial"
    return
  fi
  if [ -n "$ver_file" ] && semver_gt "$ver_file" "$last_tag"; then
    echo "version-file"
    return
  fi

  local subjects added
  subjects="$(git log --format='%s' "$last_tag..$target_sha")"
  if grep -iq '\[minor\]' <<< "$subjects"; then
    echo "minor"
    return
  fi

  added="$(git diff --name-only --diff-filter=A "$last_tag" "$target_sha")"
  if grep -Eq '^(skills/[^/]+/SKILL\.md|plugins/[^/]+/skills/[^/]+/SKILL\.md)$' <<< "$added"; then
    echo "minor"
    return
  fi

  echo "patch"
}

compute_version() {
  local last_tag="$1" target_sha="$2" bump="$3"
  local ver_file major minor patch
  case "$bump" in
    initial|version-file)
      ver_file="$(read_version_at "$target_sha")"
      echo "v${ver_file:-0.2.0}"
      ;;
    major|minor|patch)
      IFS=. read -r major minor patch <<< "${last_tag#v}"
      major=$((10#${major:-0})); minor=$((10#${minor:-0})); patch=$((10#${patch:-0}))
      case "$bump" in
        major) echo "v$((major + 1)).0.0" ;;
        minor) echo "v${major}.$((minor + 1)).0" ;;
        patch) echo "v${major}.${minor}.$((patch + 1))" ;;
      esac
      ;;
    *)
      echo "unexpected bump '$bump'" >&2
      exit 1
      ;;
  esac
}

verify_tag_unused() {
  local v="$1" origin_url
  if git rev-parse -q --verify "refs/tags/$v" >/dev/null 2>&1; then
    echo "tag $v already exists in git refs" >&2
    exit 1
  fi
  if [ "$DRY_RUN" = "0" ] && [ "${TINDERBOX_OFFLINE:-0}" != "1" ] && command -v gh >/dev/null 2>&1; then
    origin_url="$(git remote get-url origin 2>/dev/null || true)"
    case "$origin_url" in
      http://*|https://*|git@*|ssh://*)
        if gh release view "$v" >/dev/null 2>&1; then
          echo "release $v already exists on GitHub" >&2
          exit 1
        fi
        ;;
    esac
  fi
}

LAST="$(latest_semver_tag "origin/$BRANCH")"
RANGE="${LAST:+$LAST..}$HEAD_SHA"

case "$CMD" in
  status)
    if [ -n "$LAST" ] && git merge-base --is-ancestor "$HEAD_SHA" "$LAST"; then
      echo "nothing new since $LAST"
      exit 3
    fi
    BUMP="$(detect_bump "$LAST" "$HEAD_SHA")"
    VERSION="$(compute_version "$LAST" "$HEAD_SHA" "$BUMP")"
    verify_tag_unused "$VERSION"
    echo "version: $VERSION"
    echo "sha: $HEAD_SHA"
    echo "previous: ${LAST:-none}"
    echo "bump: $BUMP"
    echo
    echo "## commits"
    git log --format='- %s' "$RANGE"
    echo
    echo "## files"
    git diff --stat=100 "${LAST:-$(git hash-object -t tree /dev/null)}" "$HEAD_SHA" | tail -40
    echo
    echo "## changes to skills and rules (trimmed)"
    {
      git diff --unified=1 "${LAST:-$(git hash-object -t tree /dev/null)}" "$HEAD_SHA" -- \
        skills plugins router docs scripts ':!skills/fl1nt-design-v2/assets' ':!skills/fl1nt-design-v2/references' \
        | grep -E '^(diff --git|[-+][^-+])' | cut -c1-160 | head -400
    } || true
    ;;
  next-version)
    TARGET_ARG="${ARGS[1]:-$HEAD_SHA}"
    SHA="$(git rev-parse --verify "${TARGET_ARG}^{commit}")"
    if [ -n "$LAST" ] && git merge-base --is-ancestor "$SHA" "$LAST"; then
      echo "nothing new since $LAST" >&2
      exit 3
    fi
    BUMP="$(detect_bump "$LAST" "$SHA")"
    VERSION="$(compute_version "$LAST" "$SHA" "$BUMP")"
    verify_tag_unused "$VERSION"
    echo "$VERSION"
    ;;
  publish)
    SHA_ARG="${ARGS[1]:?publish needs a SHA}"
    NOTES="${ARGS[2]:?publish needs a notes file, --plain, or --auto-notes}"
    SHA="$(git rev-parse --verify "${SHA_ARG}^{commit}")"
    git merge-base --is-ancestor "$SHA" "origin/$BRANCH" || { echo "$SHA is not on origin/$BRANCH" >&2; exit 1; }
    if [ -n "$LAST" ] && git merge-base --is-ancestor "$SHA" "$LAST"; then
      echo "$SHA is already in $LAST" >&2
      exit 1
    fi
    BUMP="$(detect_bump "$LAST" "$SHA")"
    VERSION="$(compute_version "$LAST" "$SHA" "$BUMP")"
    verify_tag_unused "$VERSION"
    if [ "$NOTES" = "--auto-notes" ]; then
      if [ "$DRY_RUN" = "1" ]; then
        echo "dry-run: gh release create $VERSION --target $SHA --title $VERSION --generate-notes"
      else
        gh release create "$VERSION" --target "$SHA" --title "$VERSION" --generate-notes
      fi
      echo "released $VERSION at ${SHA:0:12}"
      exit 0
    fi
    TMP="$(mktemp)"; trap 'rm -f "$TMP" "$TMP.body"' EXIT
    if [ "$NOTES" = "--plain" ]; then
      git log --format='- %s' "${LAST:+$LAST..}$SHA" | head -12 > "$TMP"
    else
      # Keep only bullet lines; normalise long dashes to the house style.
      em=$'\xe2\x80\x94'
      grep -E '^- ' "$NOTES" | sed "s/ ${em} / - /g; s/${em}/-/g" > "$TMP" || true
    fi
    lines="$(wc -l < "$TMP")"
    [ "$lines" -ge 1 ] && [ "$lines" -le 12 ] || { echo "notes need 1 to 12 '- ' bullet lines, got $lines" >&2; exit 1; }
    if grep -qE '(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_|sk-(ant-)?[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}|PRIVATE KEY)' "$TMP"; then
      echo "notes contain something that looks like a secret" >&2; exit 1
    fi
    {
      cat "$TMP"
      if [ -n "$LAST" ]; then echo; echo "<sub>[changes since $LAST](../../compare/$LAST...$VERSION)</sub>"; fi
    } > "$TMP.body"
    if [ "$DRY_RUN" = "1" ]; then
      echo "dry-run: gh release create $VERSION --target $SHA --title $VERSION --notes-file $TMP.body"
    else
      gh release create "$VERSION" --target "$SHA" --title "$VERSION" --notes-file "$TMP.body"
    fi
    echo "released $VERSION at ${SHA:0:12}"
    ;;
esac
