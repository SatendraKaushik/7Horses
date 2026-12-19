"""Check the architecture index, local links and the order of lifecycle stages."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent
GUIDE = ROOT / "ARCHITECTURE.md"
MODULES = ROOT / "docs" / "architecture"


class GuideTests(unittest.TestCase):
    def test_all_modules_reachable(self):
        index = GUIDE.read_text("utf-8")
        for page in MODULES.glob("*.md"):
            self.assertIn(f"({page.relative_to(ROOT).as_posix()})", index)

    def test_local_links_and_code_blocks(self):
        for page in (GUIDE, ROOT / "README.md", *MODULES.glob("*.md")):
            text = page.read_text("utf-8")
            self.assertEqual(text.count("```") % 2, 0, page)
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if link.startswith("https://"):
                    continue
                path, _, fragment = link.partition("#")
                target = page.parent / path if path else page
                self.assertTrue(target.is_file(), (page, link))
                if fragment:
                    headers = re.findall(r"^#+ (.*)", target.read_text("utf-8"), re.M)
                    anchors = [re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-")
                               for h in headers]
                    self.assertIn(fragment, anchors)

    def test_complete_lifecycle(self):
        stages = []
        for component in ("connection", "request", "release"):
            page = (MODULES / f"{component}.md").read_text("utf-8")
            stages.extend(map(int, re.findall(r"^\| (\d+)\. ", page, re.M)))
        self.assertEqual(stages, list(range(19)))
