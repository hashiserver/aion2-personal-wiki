from html.parser import HTMLParser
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
            for path in ('/gear/chanter/', '/stigma/', '/skills/', '/pet-insight/'):
                self.assertIn(f'href="{path}"', home)
            self.assertNotIn('href="/pets/"', home)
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
                self.assertIn('href="/gear/arcana/"', (root / path).read_text())
            gear = (root / 'gear/arcana/index.html').read_text()
            self.assertIn('id="セット効果と付与候補"', gear)
            self.assertIn('懲罰の天秤', gear)
            self.assertIn('懲罰4＋活力2', gear)
            self.assertEqual(check_site(root), [])

    def test_all_equipped_items_and_decisions_are_visible_with_tips_closed(self):
        class ReviewVisibility(HTMLParser):
            def __init__(self):
                super().__init__()
                self.fold_depth = 0
                self.visible_text = []
                self.hidden_text = []
                self.visible_items = 0

            def handle_starttag(self, tag, attrs):
                attributes = dict(attrs)
                if tag == 'details':
                    self.fold_depth += 1
                    if 'open' in attributes:
                        raise AssertionError('Tips should be closed by default')
                if tag == 'li' and attributes.get('class') == 'review-item' and not self.fold_depth:
                    self.visible_items += 1

            def handle_endtag(self, tag):
                if tag == 'details':
                    self.fold_depth -= 1

            def handle_data(self, data):
                (self.hidden_text if self.fold_depth else self.visible_text).append(data)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            build_site(ROOT / 'content', ROOT / 'data/sources.json', root)
            for route, count, change, tip in (
                ('chanter', 20, 'ガード30 → 攻撃力増加', '余裕が出たらダメージ増幅を比較。'),
                ('arcana', 6, '風の約束が付く予備で比較', '交換前に衝撃的中Lv20を保てるか確認。'),
            ):
                with self.subTest(route=route):
                    page = (root / 'gear' / route / 'index.html').read_text(encoding='utf-8')
                    review = page.split('<section class="gear-review"', 1)[1].split('</section>', 1)[0]
                    parser = ReviewVisibility()
                    parser.feed('<section' + review)
                    self.assertEqual(parser.visible_items, count)
                    self.assertEqual(parser.visible_text.count('維持'), count)
                    self.assertEqual(parser.visible_text.count('変更候補'), count)
                    self.assertIn(change, ''.join(parser.visible_text))
                    self.assertIn(tip, ''.join(parser.hidden_text))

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
