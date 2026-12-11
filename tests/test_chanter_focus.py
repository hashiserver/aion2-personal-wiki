from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build import ROOT, build_site
from checks.check_site import check_site


class ChanterFocusTests(unittest.TestCase):
    def test_presets_and_exchange_routes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_site(ROOT / 'content', ROOT / 'data/sources.json', root)
            home = (root / 'index.html').read_text(encoding='utf-8')
            builds = (root / 'builds/index.html').read_text(encoding='utf-8')
            self.assertIn('href="/exchanges/"', home)
            self.assertNotIn('全クラスの装備', home)
            for role in ('dps', '安定回復寄り', 'pvp'):
                for route in ('skills', 'stigma', 'titles'):
                    self.assertIn(f'href="/{route}/#{role}"', builds)
            for value in ('335pt', '375pt', '40pt'):
                self.assertIn(value, (root / 'stigma/index.html').read_text(encoding='utf-8'))
            exchange = (root / 'exchanges/index.html').read_text(encoding='utf-8')
            for name in ('悪夢', 'シューゴフェスタ', 'アビス'):
                self.assertIn(name, exchange)
            self.assertEqual(check_site(root), [])
