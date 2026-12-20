from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build import ROOT, build_site
from checks.check_site import check_site


class ChanterGuideTests(unittest.TestCase):
    def test_home_links_to_chanter_guides(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            build_site(ROOT / 'content', ROOT / 'data/sources.json', root)
            home = (root / 'index.html').read_text()
            for path in ('/gear/chanter/', '/stigma/', '/skills/', '/pets/', '/pet-insight/'):
                self.assertIn(f'href="{path}"', home)
            self.assertNotIn('週の期限までに', home)
            stigma = (root / 'stigma/index.html').read_text()
            self.assertIn('335pt', stigma)
            self.assertIn('359pt', stigma)
            self.assertIn('合計280pt', stigma)
            for private_marker in ('前回の記録', '現在の所持量', 'あと32pt'):
                self.assertNotIn(private_marker, stigma)
            self.assertRegex((root / '_headers').read_text(), r'/stigma/\s+Cache-Control: public, max-age=0, must-revalidate')
            self.assertEqual(check_site(root), [])

    def test_arcana_reference_is_linked_from_home_and_skills(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            build_site(ROOT / 'content', ROOT / 'data/sources.json', root)
            for path in ('index.html', 'skills/index.html'):
                self.assertIn('/gear/chanter/#アルカナ厳選', (root / path).read_text())
            gear = (root / 'gear/chanter/index.html').read_text()
            self.assertIn('id="アルカナ厳選"', gear)
            self.assertIn('懲罰の天秤', gear)
            self.assertIn('懲罰4＋活力2', gear)
            self.assertEqual(check_site(root), [])

    def test_original_pet_storage_key_survives(self):
        self.assertIn('aion2-pet-completed-v1', (ROOT / 'assets/pets.js').read_text())

    def test_december_updates_and_weekly_rewards_match(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            build_site(ROOT / 'content', ROOT / 'data/sources.json', root)
            home = (root / 'index.html').read_text()
            self.assertIn('href="/updates/"', home)
            updates = (root / 'updates/index.html').read_text()
            self.assertIn('週最大12個', updates)
            self.assertIn('百裂撃・破裂撃・回転撃', updates)
            routine = (root / 'daily/index.html').read_text()
            self.assertIn('週最大12個', routine)
            self.assertNotIn('週最大3個', routine)
            self.assertIn('遠征・超越の報酬キューブ', (root / 'events/index.html').read_text())
            self.assertEqual(check_site(root), [])
