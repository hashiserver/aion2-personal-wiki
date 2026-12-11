from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build import ROOT, build_site
from checks.check_site import check_site


class SiteStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        build_site(ROOT / 'content', ROOT / 'data/sources.json', cls.root)

    def page(self, route=''):
        return (self.root / route / 'index.html').read_text(encoding='utf-8')

    def test_home_prioritizes_three_tasks_and_places_reference_last(self):
        home = self.page()
        tasks = home.split('class="start-grid"', 1)[1].split('</ul>', 1)[0]
        for target in ('/gear/chanter/', '/builds/', '/pets/'):
            self.assertIn(f'href="{target}"', tasks)
        self.assertLess(home.index('class="start-grid"'), home.index('class="reference-grid"'))
        self.assertNotIn('<script defer', home)

    def test_build_hub_reaches_all_role_sections(self):
        builds = self.page('builds')
        for page in ('stigma', 'skills'):
            for role in ('dps', '安定回復寄り', 'pvp'):
                self.assertIn(f'href="/{page}/#{role}"', builds)
        self.assertEqual(check_site(self.root), [])

    def test_section_cues_and_existing_pet_storage(self):
        self.assertIn('href="/builds/" aria-current="location"', self.page('stigma'))
        self.assertIn('href="/pets/" aria-current="location"', self.page('pet-insight'))
        self.assertIn('href="/pet-insight/"', self.page('pets'))
        self.assertNotIn('他クラス・全体方針', self.page('gear/chanter'))
        self.assertIn('href="/gear/transfer/"', self.page('gear/chanter'))
        self.assertIn('aion2-pet-completed-v1', (ROOT / 'assets/pets.js').read_text())
