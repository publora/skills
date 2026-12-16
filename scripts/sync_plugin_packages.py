#!/usr/bin/env python3
"""Regenerate the nested Claude and Codex plugin packages.

Both marketplaces point at a nested plugin directory that holds only what an
installed plugin ships: manifest, skills, icons and the top-level docs. Repo
plumbing (`scripts/`, `.github/`, `requirements-dev.txt`) stays out. The Claude
directory accepts scripts and package lists only from verified organizations,
so `.claude-marketplace/publora-skills/` is also the folder submitted there.
The same directory refuses any image or font its automated review cannot read
as code, the manifest icon included, so the Claude package carries no image at
all: no `assets/`, no `.claude-plugin/icon.png`, and its `plugin.json` loses the
`icon` key. The directory listing takes its icon from an upload in the portal.
The README banner and badges are marked out of the Claude README.

The repository root stays the source of truth. Do not edit anything under
`.claude-marketplace/` or `.codex-marketplace/` by hand: both are generated,
and the next run of this script will overwrite them.

The Claude package signs in only through the bundled OAuth server, so its
Markdown leaves out the API-key, REST and `npx` instructions that other agents
need. Mark those parts in the root files:

    <!-- claude-package:omit -->
    ...dropped from the Claude package...
    <!-- /claude-package:omit -->

    a single line to drop <!-- claude-package:omit-line -->

    <!-- claude-package:only (optional note, e.g. "ignore this block elsewhere")
    ...shown only in the Claude package...
    -->

The Codex package gets the opposite: omitted parts stay, Claude-only blocks are
dropped, and no marker is left in either package. Agents read the raw Markdown,
HTML comments included, so a Claude-only block in a root file should carry the
note on its opening line.

The script fails if an API-key header, a curl call, an `npx` command or an
install step (the words the directory's automated review flags, see FORBIDDEN)
is still in any text file of the Claude package after that, or if its Markdown
has a code block in a language other than JSON.

Usage: python3 scripts/sync_plugin_packages.py
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SHARED = ["skills", "README.md", "LICENSE", "SECURITY.md"]

# What the Claude package may hold: text and manifests only. Anything else
# (images, fonts, scripts) fails the sync.
CLAUDE_FILES = {"LICENSE"}
CLAUDE_SUFFIXES = {".md", ".json"}
# Manifest keys that point at files the Claude package does not ship.
CLAUDE_DROP_KEYS = ("icon",)

PACKAGES = {
    "Claude": (
        ROOT / ".claude-marketplace" / "publora-skills",
        # Not the whole .claude-plugin/: marketplace.json describes the repo
        # and would point the package back at itself.
        # No icon: the listing icon is uploaded in the directory portal.
        [".claude-plugin/plugin.json", ".mcp.json", *SHARED],
    ),
    "Codex": (
        ROOT / ".codex-marketplace" / "publora-skills",
        # assets/icon.png is the Codex composerIcon.
        [".codex-plugin/plugin.json", "assets", *SHARED],
    ),
}

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")

OMIT_OPEN = "<!-- claude-package:omit -->"
OMIT_CLOSE = "<!-- /claude-package:omit -->"
OMIT_LINE = "<!-- claude-package:omit-line -->"
ONLY_OPEN = "<!-- claude-package:only"
ONLY_CLOSE = "-->"
# What the Claude package must not contain once the markers are applied.
# All but the first line follow the directory's "Commands in the plugin's text" check:
# install steps, shell and package-manager commands, variables, settings files,
# agent files, hook names and Claude Code options.
FORBIDDEN = re.compile(
    r"x-publora-key|sk_your_api_key|\bcurl\b|\bnpx\b|api\.publora\.com"
    r"|install|\bclaude mcp\b|/plugin\b|\$\{|\$[A-Z_]{2,}"
    r"|\b(npm|pnpm|yarn|bunx?|pipx?|uvx?|brew|cargo|docker|wget|sudo|chmod)\b|\bgit clone\b"
    r"|mcp\.json|settings\.json|opencode\.json|claude_desktop_config|config\.toml|\.env\b"
    r"|\bclaude\.md\b|\bagents\.md\b|sessionstart|--allowedtools",
    re.IGNORECASE,
)


# Control characters text files do not carry: C0 except \t \n \r, DEL, C1.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]")

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


class MarkerError(Exception):
    pass


def next_fence(line: str, fence: str | None) -> str | None:
    """Return the fence that is open after `line`, or None outside code."""
    m = FENCE.match(line)
    if not m:
        return fence
    run = m.group(1)
    if fence is None:
        return run
    # Only a run of the same character, at least as long, with nothing after it closes.
    if run[0] == fence[0] and len(run) >= len(fence) and not line[m.end():].strip():
        return None
    return fence


def for_claude(text: str, where: str) -> str:
    """Drop omitted parts and reveal Claude-only ones."""
    return apply_markers(text, where, claude=True)


def for_codex(text: str, where: str) -> str:
    """Keep omitted parts and drop Claude-only ones."""
    return apply_markers(text, where, claude=False)


def apply_markers(text: str, where: str, claude: bool) -> str:
    """Apply the claude-package markers and remove them.

    Markers are recognised only outside fenced code, so a code sample that shows
    a marker stays as it is. An only block is an HTML comment, which the first
    `-->` ends whatever it is in, so fences are not tracked inside one.
    """
    dropped = "omit" if claude else "only"
    out: list[str] = []
    state = None  # None, "omit" or "only"
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        bare = line.strip()
        was = fence
        if state != "only":
            fence = next_fence(line, fence)
        if was is None and fence is None:
            if state == "omit":
                if bare == OMIT_CLOSE:
                    state = None
                    continue
                if "claude-package:" in line:
                    raise MarkerError(f"{where}:{n}: marker inside an omit block")
            elif state == "only":
                if bare == ONLY_CLOSE:
                    state = None
                    continue
                if "claude-package:" in line or "-->" in line or "<!--" in line:
                    raise MarkerError(
                        f"{where}:{n}: marker or HTML comment inside an only block")
            elif bare == OMIT_OPEN:
                state = "omit"
                continue
            elif bare == ONLY_OPEN or bare.startswith(ONLY_OPEN + " "):
                state = "only"
                continue
            elif OMIT_LINE in line:
                if claude:
                    continue
                line = re.sub(r"\s*" + re.escape(OMIT_LINE), "", line).rstrip()
            elif "claude-package:" in line:
                raise MarkerError(f"{where}:{n}: unknown or misplaced claude-package marker")
        if state != dropped:
            out.append(line)
    if fence:
        raise MarkerError(f"{where}: unclosed code fence")
    if state:
        raise MarkerError(f"{where}: unclosed claude-package:{state} block")
    # Dropping a block can leave two blank lines in a row; keep one (outside code).
    tidy: list[str] = []
    fence = None
    for line in out:
        fence = next_fence(line, fence)
        if fence is None and not line.strip() and tidy and not tidy[-1].strip():
            continue
        tidy.append(line)
    # A block dropped from the top of a file leaves a blank first line.
    return "\n".join(tidy).strip("\n") + "\n"


def strip_manifest(manifest: Path) -> None:
    data = json.loads(manifest.read_text())
    for key in CLAUDE_DROP_KEYS:
        data.pop(key, None)
    manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def finish_claude(dest: Path) -> list[str]:
    problems = []
    manifest = dest / ".claude-plugin" / "plugin.json"
    if manifest.is_file():
        strip_manifest(manifest)
    for md in sorted(dest.rglob("*.md")):
        if md.is_symlink() or not is_text(md):
            continue  # reported below
        where = str(md.relative_to(ROOT)) if md.is_relative_to(ROOT) else str(md)
        md.write_text(for_claude(md.read_text(), where))
        problems += refused_text(md.read_text(), where)
    for f in sorted(dest.rglob("*")):
        rel = f.relative_to(dest).as_posix()
        if f.is_symlink():
            problems.append(f"{rel}: symlink in the Claude package")
        elif not f.is_file():
            continue
        elif rel not in CLAUDE_FILES and f.suffix not in CLAUDE_SUFFIXES:
            problems.append(f"{rel}: file the Claude package does not need")
        elif not is_text(f):
            problems.append(f"{rel}: not text, though its name says it is")
        elif f.suffix != ".md":
            problems += refused_text(f.read_text(), rel)
    return problems


def refused_text(text: str, where: str) -> list[str]:
    """Lines the directory refuses: a FORBIDDEN word, or a code block in a
    language other than JSON (a shell snippet is a command whatever it runs).
    Blocks without a language hold example prompts."""
    problems = []
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        was, fence = fence, next_fence(line, fence)
        language = line.strip()[len(fence):].strip().lower() if fence and was is None else ""
        if FORBIDDEN.search(line):
            problems.append(f"{where}:{n}: {line.strip()[:100]}")
        elif language not in ("", "json"):
            problems.append(f"{where}:{n}: code block in a language other than JSON")
    return problems


def is_text(path: Path) -> bool:
    """True if `path` is UTF-8 text with no control characters besides tab,
    newline and carriage return, and valid JSON if it is a .json file."""
    try:
        text = path.read_bytes().decode("utf-8")
        if CONTROL.search(text):
            return False
        if path.suffix == ".json":
            json.loads(text)
    except (UnicodeDecodeError, ValueError):
        return False
    return True


def finish_codex(dest: Path) -> list[str]:
    for md in sorted(dest.rglob("*.md")):
        where = str(md.relative_to(ROOT)) if md.is_relative_to(ROOT) else str(md)
        md.write_text(for_codex(md.read_text(), where))
    return []


def copy(rel: str, dest_root: Path) -> None:
    src, dest = ROOT / rel, dest_root / rel
    if not src.exists():
        print(f"  skip {rel} (missing)")
        return
    if src.is_dir():
        # Keep symlinks as symlinks, so the package checks can refuse them.
        shutil.copytree(src, dest, ignore=IGNORE, symlinks=True)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest, follow_symlinks=False)
    print(f"  copied {rel}")


def main() -> int:
    for name, (dest, paths) in PACKAGES.items():
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        print(f"Syncing {name} -> {dest.relative_to(ROOT)}")
        for rel in paths:
            copy(rel, dest)
        try:
            leaks = finish_claude(dest) if name == "Claude" else finish_codex(dest)
        except MarkerError as err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 1
        if leaks:
            print("ERROR: the Claude package holds text or files the directory "
                  "refuses:", file=sys.stderr)
            for leak in leaks:
                print(f"  {leak}", file=sys.stderr)
            return 1
        skills = sorted((dest / "skills").glob("*/SKILL.md"))
        print(f"OK: {len(skills)} skills in the {name} package")
    return 0


if __name__ == "__main__":
    sys.exit(main())
