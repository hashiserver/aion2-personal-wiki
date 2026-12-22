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
        for target in ('/gear/chanter/', '/builds/', '/pet-insight/'):
            self.assertIn(f'href="{target}"', tasks)
        self.assertNotIn('href="/pets/"', home)
        self.assertLess(home.index('class="quick-status-bar"'), home.index('class="start-grid"'))
        self.assertLess(home.index('class="start-grid"'), home.index('class="reference-grid"'))
        self.assertNotIn('<script defer', home)

    def test_build_mode_switches_all_three_references_together_and_keeps_category_tabs(self):
        presets = (
            ('builds', 'dps', 'ああ、着る服がない'),
            ('builds/healing', '安定回復寄り', '古代都市ルーの廃墟'),
            ('builds/pvp', 'pvp', '白い翼を踏んでいる'),
        )
        for route, anchor, title in presets:
            with self.subTest(route=route):
                page = self.page(route)
                category_tabs = page.split('aria-label="同じカテゴリのページ"><ul>', 1)[1].split('</nav>', 1)[0]
                for sibling in ('builds', 'stigma', 'skills', 'titles'):
                    self.assertIn(f'href="/{sibling}/"', category_tabs)
                self.assertIn('href="/builds/" aria-current="page"', category_tabs)
                switch = page.split('aria-label="構成を切り替える"><ul>', 1)[1].split('</nav>', 1)[0]
                self.assertEqual(switch.count('aria-current="page"'), 1)
                self.assertIn(f'href="/{route}/" aria-current="page"', switch)
                for mode, _, _ in presets:
                    self.assertIn(f'href="/{mode}/"', switch)
                for topic in ('stigma', 'skills', 'titles'):
                    self.assertIn(f'id="preset-{topic}"', page)
                    self.assertIn(f'href="/{topic}/#{anchor}"', page)
                self.assertIn(title, page)
                self.assertIn('<th scope="row">岩撃砕</th>', page)
                if route != 'builds/pvp':
                    self.assertNotIn('白い翼を踏んでいる', page)
                self.assertNotIn('<script defer', page)
        self.assertEqual(check_site(self.root), [])

    def test_section_cues_and_unified_navigation_hierarchy(self):
        self.assertIn('href="/builds/" aria-current="location"', self.page('stigma'))
        self.assertIn('href="/pet-insight/" aria-current="page"', self.page('pet-insight'))
        self.assertIn('href="/gear/chanter/" aria-current="location"', self.page('gear/transfer'))
        self.assertIn('href="/daily/" aria-current="location"', self.page('events'))
        self.assertIn('href="/daily/" aria-current="location"', self.page('updates'))
        self.assertIn('href="/daily/" aria-current="location"', self.page('duty'))
        self.assertNotIn('他クラス・全体方針', self.page('gear/chanter'))
        self.assertIn('href="/gear/transfer/"', self.page('gear/chanter'))
        self.assertFalse((self.root / 'pets/index.html').exists())
