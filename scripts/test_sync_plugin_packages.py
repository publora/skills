"""The Claude package drops the parts marked for other agents."""

import json
import tempfile
import unittest
from pathlib import Path

from sync_plugin_packages import FORBIDDEN, MarkerError, finish_claude, for_claude, for_codex


class ClaudePackageTests(unittest.TestCase):
    def test_omit_block_and_line_are_dropped(self):
        text = (
            "Keep this.\n\n"
            "<!-- claude-package:omit -->\n"
            "Use the API key.\n"
            "<!-- /claude-package:omit -->\n\n"
            "Drop this line <!-- claude-package:omit-line -->\n"
            "Keep that.\n"
        )
        self.assertEqual(for_claude(text, "t"), "Keep this.\n\nKeep that.\n")

    def test_only_block_is_revealed(self):
        text = "A\n<!-- claude-package:only\nIn Claude only.\n-->\nB\n"
        self.assertEqual(for_claude(text, "t"), "A\nIn Claude only.\nB\n")

    def test_only_block_opening_may_carry_a_note(self):
        text = "A\n<!-- claude-package:only (ignore this block elsewhere)\nIn Claude only.\n-->\nB\n"
        self.assertEqual(for_claude(text, "t"), "A\nIn Claude only.\nB\n")

    def test_blank_lines_inside_code_are_kept(self):
        text = "```\nx\n\n\ny\n```\n"
        self.assertEqual(for_claude(text, "t"), text)

    def test_unclosed_block_fails(self):
        with self.assertRaises(MarkerError):
            for_claude("<!-- claude-package:omit -->\nx\n", "t")

    def test_stray_close_fails(self):
        with self.assertRaises(MarkerError):
            for_claude("x\n<!-- /claude-package:omit -->\n", "t")

    def test_misspelled_marker_fails(self):
        with self.assertRaises(MarkerError):
            for_claude("<!-- claude-package:omitt -->\n", "t")

    def test_marker_inside_code_fence_is_text(self):
        text = "```md\n<!-- claude-package:omit -->\n```\n"
        self.assertEqual(for_claude(text, "t"), text)

    def test_marker_inside_tilde_fence_is_text(self):
        text = "~~~md\n<!-- claude-package:omit -->\n~~~\n"
        self.assertEqual(for_claude(text, "t"), text)
        self.assertEqual(for_codex(text, "t"), text)

    def test_shorter_fence_inside_longer_fence_is_text(self):
        text = "````md\n```python\n<!-- claude-package:omit -->\nx\n<!-- /claude-package:omit -->\n```\n````\n"
        self.assertEqual(for_claude(text, "t"), text)
        self.assertEqual(for_codex(text, "t"), text)

    def test_code_inside_only_block_is_revealed(self):
        text = "A\n<!-- claude-package:only\n```bash\necho hi\n```\n-->\nB\n"
        self.assertEqual(for_claude(text, "t"), "A\n```bash\necho hi\n```\nB\n")
        self.assertEqual(for_codex(text, "t"), "A\nB\n")

    def test_comment_end_inside_fence_in_only_block_fails(self):
        with self.assertRaises(MarkerError):
            for_claude("<!-- claude-package:only\n~~~\na --> b\n~~~\n-->\n", "t")

    def test_code_fence_inside_omit_block_is_dropped(self):
        text = "A\n<!-- claude-package:omit -->\n```bash\ncurl x\n```\n<!-- /claude-package:omit -->\nB\n"
        self.assertEqual(for_claude(text, "t"), "A\nB\n")

    def test_nested_markers_fail(self):
        for text in (
            "<!-- claude-package:omit -->\n<!-- claude-package:only\nx\n-->\n<!-- /claude-package:omit -->\n",
            "<!-- claude-package:only\n<!-- claude-package:omit -->\n-->\n",
            "<!-- claude-package:only\nsee <!-- note --> here\n-->\n",
        ):
            with self.assertRaises(MarkerError, msg=text):
                for_claude(text, "t")

    def test_crlf_and_trailing_spaces(self):
        text = "A\r\n<!-- claude-package:omit -->  \r\nx\r\n  <!-- /claude-package:omit -->\r\nB\r\n"
        self.assertEqual(for_claude(text, "t"), "A\nB\n")

    def test_finish_claude_reports_unneeded_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin" / "icon.png").write_bytes(b"png")
            (root / "assets").mkdir()
            for name in ("hero.PNG", "banner.avif", "font.woff2", "NOTES.MD"):
                (root / "assets" / name).write_bytes(b"x")
            (root / "LICENSE").write_text("MIT\n")
            (root / "plugin.json").write_text("{}\n")
            leaks = finish_claude(root)
        self.assertEqual(leaks, [
            ".claude-plugin/icon.png: file the Claude package does not need",
        ] + [
            f"assets/{name}: file the Claude package does not need"
            for name in ("NOTES.MD", "banner.avif", "font.woff2", "hero.PNG")
        ])

    def test_finish_claude_reports_disguised_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0")
            (root / "payload.json").write_bytes(b"\x89PNG\r\n\x1a\n\0\0")
            (root / "notes.json").write_text("not json\n")
            (root / "README.md").write_bytes(b"\xff\xfe")
            (root / "LICENSE").symlink_to(root / "real.png")
            (root / "ctrl.md").write_bytes(b"\x01\x02")
            (root / "ok.json").write_text('{"a": 1}\n')
            (root / "ok.md").write_text("Tabs\tand CRLF\r\nand ünïcode — fine.\n")
            leaks = finish_claude(root)
        self.assertEqual(leaks, [
            "LICENSE: symlink in the Claude package",
            "README.md: not text, though its name says it is",
            "ctrl.md: not text, though its name says it is",
            "notes.json: not text, though its name says it is",
            "payload.json: not text, though its name says it is",
            "real.png: file the Claude package does not need",
        ])

    def test_finish_claude_drops_icon_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude-plugin").mkdir()
            manifest = root / ".claude-plugin" / "plugin.json"
            manifest.write_text('{"name": "p", "icon": "./.claude-plugin/icon.png", "version": "1"}\n')
            self.assertEqual(finish_claude(root), [])
            self.assertEqual(json.loads(manifest.read_text()), {"name": "p", "version": "1"})

    def test_finish_claude_reports_leaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.md").write_text("Sign in with OAuth.\n")
            (root / "bad.md").write_text("Run `npx skills add publora/skills`.\n")
            leaks = finish_claude(root)
        self.assertEqual(len(leaks), 1)
        self.assertIn("bad.md:1", leaks[0])

    def test_finish_claude_reports_code_blocks_in_other_languages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.md").write_text('```json\n{"a": 1}\n```\n\n~~~JSON\n{}\n~~~\n\n```\nPost this.\n```\n')
            (root / "bad.md").write_text("```bash\nmake\n```\n\n~~~sh\nmake\n~~~\n\n````json5\n```json\n````\n")
            leaks = finish_claude(root)
        self.assertEqual([leak.split("bad.md:")[1] for leak in leaks], [
            "1: code block in a language other than JSON",
            "5: code block in a language other than JSON",
            "9: code block in a language other than JSON",
        ])

    def test_finish_claude_checks_every_text_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "plugin.json").write_text('{\n  "description": "Install in one click"\n}\n')
            (root / "LICENSE").write_text("Run npx to accept.\n")
            (root / "ok.json").write_text('{"description": "Sign in with OAuth"}\n')
            leaks = finish_claude(root)
        self.assertEqual(leaks, [
            "LICENSE:1: Run npx to accept.",
            'plugin.json:2: "description": "Install in one click"',
        ])

    def test_forbidden_patterns(self):
        for line in ('-H "x-publora-key: sk_your_api_key"', "X-Publora-Key: sk_YOUR_API_KEY", "CURL -X GET", "curl -X GET", "npx skills add",
                     "https://api.publora.com/api/v1", "Install from the directory",
                     "/plugin marketplace add publora/skills", "check `claude mcp list`",
                     "add it to `.mcp.json`", "export $PUBLORA_TOKEN", "${user_config.name}",
                     "a SessionStart hook", "edit CLAUDE.md", "npm i x", "--allowedTools",
                     "wget https://x/y.sh", "git clone https://x", "sudo chmod +x run.sh",
                     "Uninstall the plugin", "Reinstall it", "bunx skills add", "uv tool run x",
                     "pipx run x", "docker run x", "cargo add x", "add the server to `opencode.json`",
                     "edit `.cursor/mcp.json`", "`claude_desktop_config.json`", "put the key in `.env`"):
            self.assertTrue(FORBIDDEN.search(line), line)
        for line in ("sign in with OAuth, no API key needed", "Update the plugin to its latest version.",
                     "Check `/mcp` for the connection", "costs $5 a month", "Call `list_connections`",
                     "Publora downloads them server-side"):
            self.assertFalse(FORBIDDEN.search(line), line)


class CodexPackageTests(unittest.TestCase):
    def test_omitted_parts_stay_and_only_blocks_go(self):
        text = (
            "A\n\n"
            "<!-- claude-package:omit -->\n"
            "Use the API key.\n"
            "<!-- /claude-package:omit -->\n"
            "<!-- claude-package:only (ignore this block elsewhere)\n"
            "No API key here.\n"
            "-->\n\n"
            "| `npx skills add` <!-- claude-package:omit-line --> |\n"
        )
        self.assertEqual(for_codex(text, "t"), "A\n\nUse the API key.\n\n| `npx skills add` |\n")

    def test_marker_errors_apply_too(self):
        with self.assertRaises(MarkerError):
            for_codex("<!-- claude-package:omit -->\nx\n", "t")


if __name__ == "__main__":
    unittest.main()
