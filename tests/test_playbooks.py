import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import check_rules  # noqa: E402
import form_map  # noqa: E402

SKILLS = REPO / ".claude" / "skills"
PLAYBOOKS = SKILLS / "tax-filing" / "playbooks"
CITATION = re.compile(r'\[([A-Za-z0-9_().-]+) p\.(\d+) "([^"]+)"\]')
CAGE = re.compile(r"\bCage ([0-9][0-9A-Za-z]*(?:\.[0-9A-Za-z]+)?)")
CORPUS = check_rules.Corpus()
FIELDS = form_map.by_id(form_map.load(form_map.field_map_path("2025/2026")))
BY_STEM = {}
for rel in CORPUS.documents:
    BY_STEM.setdefault(Path(rel).stem, []).append(rel)


class PlaybookTests(unittest.TestCase):
    def playbooks(self):
        files = sorted(p for p in PLAYBOOKS.glob("*.md") if p.name != "README.md")
        self.assertEqual(len(files), 6)
        return files

    def test_every_citation_is_on_its_page(self):
        for path in self.playbooks():
            text = path.read_text(encoding="utf-8")
            citations = CITATION.findall(text)
            self.assertGreaterEqual(len(citations), 3, path.name)
            for stem, page, quote in citations:
                where = f"{path.name}: {stem} p.{page}"
                self.assertEqual(len(BY_STEM.get(stem, [])), 1, f"{where}: stem must name one corpus PDF")
                sidecar = CORPUS.sidecar(BY_STEM[stem][0])
                self.assertLessEqual(len(quote.split()), check_rules.MAX_QUOTE_WORDS, where)
                self.assertIn(check_rules.normalize(quote), check_rules.normalize(sidecar.pages.get(int(page), "")), where)

    def test_every_cage_is_in_the_field_map(self):
        for path in self.playbooks():
            for cage in CAGE.findall(path.read_text(encoding="utf-8")):
                self.assertTrue(cage in FIELDS or form_map.field_for(cage, FIELDS), f"{path.name}: Cage {cage}")

    def test_skills_link_existing_files(self):
        for skill in SKILLS.glob("*/SKILL.md"):
            for target in re.findall(r"\]\(([^)#]+)\)", skill.read_text(encoding="utf-8")):
                if "://" not in target:
                    self.assertTrue((skill.parent / target).exists(), f"{skill}: {target}")
        tax_filing = (SKILLS / "tax-filing" / "SKILL.md").read_text(encoding="utf-8")
        for path in self.playbooks():
            self.assertIn(f"playbooks/{path.name}", tax_filing)


if __name__ == "__main__":
    unittest.main()
