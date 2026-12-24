"""Generate a static wiki with page-specific progressive enhancements."""
import html
import hashlib
from datetime import date
import json
from pathlib import Path
import posixpath
import re
import shutil
from urllib.parse import urlsplit, urlunsplit

import markdown2
from portal import render_portal, render_links, render_events, render_gear_review

ROOT = Path(__file__).resolve().parent
GUIDE_NAV = [
    ('gear/chanter', '装備'),
    ('builds', 'ビルド'),
    ('pet-insight', '種族理解度'),
    ('exchanges', '交換'),
    ('daily', '日課'),
]
SECTION_PAGES = {
    'gear/chanter': [('gear/chanter', '装備'), ('gear/arcana', 'アルカナ'), ('gear/stats', '解説・計算'), ('gear/transfer', '強化・継承')],
    'builds': [('builds', '構成'), ('skills', 'スキル'), ('stigma', 'スティグマ'), ('titles', '称号')],
    'daily': [('daily', '日課・週課'), ('events', 'イベント・特典'), ('updates', '更新情報'), ('duty', '任務・指令')],
}
BUILD_MODES = {
    'builds': ('DPS', 'DPS', 'dps'),
    'builds/healing': ('回復寄り', '安定・回復寄り', '安定回復寄り'),
    'builds/pvp': ('PvP', 'PvP', 'pvp'),
}
BUILD_TOPICS = (('stigma', 'スティグマ6枠'), ('skills', 'スキル特化'), ('titles', '称号'))
REFERENCE_NAV = [('', '日課・週課'), ('progression', 'IL育成'), ('duty', '任務・指令'), ('events', 'イベント'), ('gear', '装備厳選'), ('pet-insight', '種族理解度'), ('links', 'リンク集')]
MARKER = re.compile(r'\[\[source:([a-z0-9-]+)\]\]')


def load_article(path: Path) -> tuple[dict, str]:
    first, body = path.read_text(encoding='utf-8').split('\n', 1)
    meta = json.loads(first)
    for field in ('slug', 'title', 'checked_at', 'source_ids'):
        if field not in meta:
            raise ValueError(f'missing {field}: {path}')
    return meta, body.strip()


def relative_link(slug: str, target: str) -> str:
    # Match Workers' force-trailing-slash routes without a redirect hop.
    return f'/{target}/' if target else '/'


def canonical_link(slug: str, ref: str, known_slugs: set[str]) -> str:
    if ref == '/gear/chanter/#アルカナ厳選':
        return '/gear/arcana/'
    url = urlsplit(ref)
    if url.scheme or url.netloc or not url.path:
        return ref
    path = posixpath.normpath(posixpath.join('/' + slug, url.path))
    if path.endswith('/index.html'):
        path = path[:-len('/index.html')]
    target = path.strip('/')
    if target not in known_slugs:
        return ref
    return urlunsplit(('', '', relative_link(slug, target), url.query, url.fragment))


def section_parent(slug: str) -> str:
    if slug in BUILD_MODES:
        return 'builds'
    if slug.startswith('gear/') or slug == 'gear':
        return 'gear/chanter'
    return next((parent for parent, pages in SECTION_PAGES.items()
                 if any(route == slug for route, _ in pages)), '')


def navigation(slug: str, known_slugs: set[str]) -> str:
    items = []
    for target, title in (GUIDE_NAV if 'builds' in known_slugs else REFERENCE_NAV):
        if target not in known_slugs:
            continue
        current = ''
        if target == slug:
            current = ' aria-current="page"'
        elif target and (slug.startswith(target + '/') or section_parent(slug) == target):
            current = ' aria-current="location"'
        items.append(f'<li><a href="{relative_link(slug, target)}"{current}>{html.escape(title)}</a></li>')
    return '<ul>' + ''.join(items) + '</ul>'


def _render_nav_list(slug: str, pages: list[tuple[str, str]], known: set[str], active_route: str | None = None) -> list[str]:
    target_active = slug if active_route is None else active_route
    links = []
    for route, label in pages:
        if route not in known:
            continue
        current = ' aria-current="page"' if route == target_active else ''
        links.append(f'<li><a href="{relative_link(slug, route)}"{current}>{html.escape(label)}</a></li>')
    return links


def section_navigation(slug: str, known: set[str]) -> str:
    if 'builds' not in known:
        return ''
    blocks = []
    parent = section_parent(slug)
    category_pages = SECTION_PAGES.get(parent, [])
    active_category = 'builds' if slug in BUILD_MODES else slug
    category_links = _render_nav_list(slug, category_pages, known, active_route=active_category)
    if len(category_links) >= 2:
        blocks.append('<nav class="section-switch" aria-label="同じカテゴリのページ"><ul>'
                      + ''.join(category_links) + '</ul></nav>')
    if slug in BUILD_MODES and 'builds/healing' in known:
        preset_pages = [(route, mode[0]) for route, mode in BUILD_MODES.items()]
        preset_links = _render_nav_list(slug, preset_pages, known)
        if len(preset_links) >= 2:
            blocks.append('<nav class="section-switch preset-switch" aria-label="構成を切り替える"><ul>'
                          + ''.join(preset_links) + '</ul></nav>')
    return ''.join(blocks)


def breadcrumbs(slug: str, title: str, known: set[str]) -> str:
    if not slug or 'builds' not in known:
        return ''
    items = '<li><a href="/">ホーム</a></li>'
    parent = 'gear' if (slug.startswith('gear/') and slug != 'gear/chanter' and 'gear' in known) else section_parent(slug) if slug != 'gear' else ''
    if parent and parent != slug and parent in known:
        label = '全クラスの装備' if parent == 'gear' else dict(GUIDE_NAV).get(parent, '日課・イベント')
        items += f'<li><a href="{relative_link(slug, parent)}">{html.escape(label)}</a></li>'
    items += f'<li><a href="{relative_link(slug, slug)}" aria-current="page">{html.escape(title)}</a></li>'
    return '<nav class="breadcrumbs" aria-label="現在の位置"><ol>' + items + '</ol></nav>'


GEAR_CLASSES = [
    ('chanter', 'チャンター'),
    ('gladiator', 'グラディエーター'),
    ('templar', 'テンプラー'),
    ('assassin', 'アサシン'),
    ('ranger', 'レンジャー'),
    ('sorcerer', 'ソーサラー'),
    ('spiritmaster', 'スピリットマスター'),
    ('cleric', 'クレリック'),
]


def gear_subnavigation(slug: str, known_slugs: set[str]) -> str:
    """Secondary navigation shared by multi-class gear overview and class pages."""
    if slug != 'gear' and not slug.startswith('gear/'):
        return ''
    if 'builds' in known_slugs and 'gear' not in known_slugs:
        return ''
    tabs = [('gear', '全体方針'), ('gear/transfer', '強化・継承')] + [('gear/' + key, label) for key, label in GEAR_CLASSES]
    links = []
    for target, label in tabs:
        if target not in known_slugs:
            continue
        selected = ' aria-current="page"' if target == slug else ''
        links.append(f'<a href="{relative_link(slug, target)}"{selected}>{html.escape(label)}</a>')
    return ('<nav class="gear-subnav" aria-label="装備厳選：クラス切り替え">'
            '<div class="gear-subnav-links">' + ''.join(links) + '</div></nav>')



def render_sources(ids: list[str], sources: dict) -> str:
    rows = []
    for sid in ids:
        s = sources[sid]
        date = f'公開日 {s["published_at"]}' if s['published_at'] else '公開日不明'
        rows.append(f'<li id="source-{sid}"><span class="tag">{html.escape(s["tag"])}</span> '
                    f'<a href="{html.escape(s["url"], quote=True)}" rel="noreferrer">{html.escape(s["title"])} <span class="external-label">外部サイト ↗</span></a>'
                    f'<p class="source-meta">対象：{html.escape(s["region"])} · {html.escape(date)} · '
                    f'確認日 {html.escape(s["checked_at"])}（JST）</p>'
                    f'<p class="source-scope">{html.escape(s["scope"])}</p></li>')
    return '<details class="sources"><summary>情報源・確認した範囲（' + str(len(ids)) + '件）</summary><ul>' + ''.join(rows) + '</ul></details>' if ids else ''


def render_tables(body: str, gear_class: bool, skills: bool = False) -> str:
    def wrap(match):
        table = match[0]
        headers = re.findall(r'<th>(.*?)</th>', table)
        if gear_class and headers and headers[0] == '部位':
            def row(cells):
                values = re.findall(r'<td>(.*?)</td>', cells[1], re.DOTALL)
                if len(values) != len(headers):
                    raise ValueError('gear row does not match table headers')
                columns = ''.join(f'<td role="cell"><span class="gear-cell-label" aria-hidden="true">{label}</span>{value}</td>'
                                  for label, value in zip(headers[1:], values[1:]))
                return f'<tr role="row"><th scope="row" role="rowheader">{values[0]}</th>{columns}</tr>'

            table = re.sub(r'<tr>(\s*<td>.*?)</tr>', row, table, flags=re.DOTALL)
            table = table.replace('<th>', '<th scope="col" role="columnheader">')
            table = table.replace('<thead>', '<thead role="rowgroup">').replace('<tbody>', '<tbody role="rowgroup">')
            table = table.replace('<tr>', '<tr role="row">').replace('<table>', '<table role="table">')
            title = 'Asia向けの魂刻印厳選候補'
            table = table.replace('<table role="table">', f'<table role="table" aria-label="{title}">')
            return f'<div class="table-scroll gear-options" tabindex="0" role="region" aria-label="{title}">{table}</div>'
        if skills and headers and headers[0] == 'スキル':
            table = table.replace('<th>', '<th scope="col">')
            table = re.sub(r'<tr>(\s*)<td>(.*?)</td>',
                           r'<tr>\1<th scope="row">\2</th>', table, flags=re.DOTALL)
            table = table.replace('<th scope="col">Lv', '<th scope="col"><span>Lv</span>')
            table = re.sub(r'(?<=[①-⑤])＋(?=[①-⑤])', '<span class="skill-plus">＋</span>', table)
            table = table.replace('<table>', '<table aria-label="合計レベル別の特化番号">')
            return (f'<div class="table-scroll skill-grid" tabindex="0" role="region" '
                    f'aria-label="スキル特化の比較">{table}</div>')
        return f'<div class="table-scroll" tabindex="0" role="region" aria-label="比較表。横にスクロールできます">{table}</div>'

    return re.sub(r'<table>.*?</table>', wrap, body, flags=re.DOTALL)


def render_tips(body_html: str) -> str:
    """Expand standalone markers only after Markdown has escaped the content."""
    pattern = r'<p>\[\[tip:([^<>\n]+?)\]\]</p>(.*?)<p>\[\[/tip\]\]</p>'
    result = re.sub(pattern, (
        r'<details class="guide-tip"><summary><span>Tips</span>\1</summary>'
        r'<div>\2</div></details>'
    ), body_html, flags=re.DOTALL)
    if '[[tip:' in result or '[[/tip]]' in result:
        raise ValueError('Unpaired guide tip markers')
    return result


def render_build_mode(slug: str, articles: dict[str, str]) -> str:
    """Reuse the same source sections as the cross-mode reference pages."""
    _, heading, anchor = BUILD_MODES[slug]
    sections = []
    for topic, label in BUILD_TOPICS:
        start = re.search(r'^## ' + re.escape(heading) + r'[ 	]*$', articles[topic], re.MULTILINE)
        if not start:
            raise ValueError(f'Missing build section: {topic}/{heading}')
        content = re.split(r'^## ', articles[topic][start.end():], maxsplit=1, flags=re.MULTILINE)[0].strip()
        if topic == 'titles':
            names = re.findall(r'^\| [^|]+ \| ([^|]+) \|', content, re.MULTILINE)[2:]
            summary = ' ／ '.join(names)
        else:
            summary = content.split('\n\n', 1)[0]
        rendered = markdown2.markdown(summary, safe_mode='escape')
        sections.append(f'<section class="kit-section"><h2 id="preset-{topic}">'
                        f'<a href="/{topic}/#{anchor}">{label} →</a></h2>{rendered}</section>')
    return ''.join(sections)


def fold_sections(body, slug):
    """Keep link targets inside details so fragment navigation reveals the section."""
    intro, *sections = re.split(r'(?=<h2 id=")', body)
    parts = [intro]
    for section in sections:
        heading, content = section.split('</h2>', 1)
        anchor, label = heading.removeprefix('<h2 id="').split('">', 1)
        expanded = label == 'DPS' and slug in ('skills', 'stigma', 'titles')
        opened = ' open' if expanded else ''
        parts.append(f'<details class="wiki-fold" name="guide-sections"{opened}><summary><h2>{label}</h2></summary>'
                     f'<div class="fold-body" id="{anchor}">{content}</div></details>')
    return ''.join(parts)


def load_guides(content_dir: Path, data_dir: Path) -> list:
    articles = [load_article(p) for p in sorted(content_dir.rglob('*.md'))]
    updates_path = data_dir / 'updates.json'
    if not updates_path.exists() and not any(meta.get("layout") == "guide-home" for meta, _ in articles):
        return articles

    updates = json.loads(updates_path.read_text(encoding='utf-8'))
    portal = json.loads((data_dir / 'portal.json').read_text(encoding='utf-8'))
    guides = []
    for meta, body in articles:
        slug = meta['slug']
        if slug.split('/')[0] == 'gear' and slug not in ('gear/chanter', 'gear/arcana', 'gear/transfer', 'gear/stats'):
            continue
        if meta.get('layout') == 'guide-home':
            meta['checked_at'] = portal['checked_at']
        if meta.get('layout') in ('portal', 'events'):
            meta['checked_at'] = portal['checked_at']
            groups = ['events'] if slug == 'events' else ['daily', 'weekly', 'accumulating', 'optional', 'exchanges']
            ids = [item['source_id'] for group in groups for item in portal[group]]
            meta['source_ids'] = list(dict.fromkeys(meta['source_ids'] + ids))
        if slug in updates:
            update = updates.pop(slug)
            meta['checked_at'] = date.fromisoformat(update['checked_at']).isoformat()
            meta['source_ids'] = list(dict.fromkeys(meta['source_ids'] + update['source_ids']))
            intro, *sections = re.split(r'^## ', body, flags=re.MULTILINE)
            existing = {part.partition('\n')[0]: part.rstrip() for part in sections}
            if len(existing) != len(sections):
                raise ValueError(f'duplicate section in {slug}')
            for heading, lines in update['sections'].items():
                if not heading.strip() or not isinstance(lines, list) or not lines:
                    raise ValueError(f'invalid guide section: {slug}/{heading}')
                existing[heading] = heading + '\n\n' + '\n'.join(lines)
            body = intro.rstrip() + ''.join('\n\n## ' + part for part in existing.values())
        guides.append((meta, body))
    if updates:
        raise ValueError(f'unknown guide routes: {list(updates)}')
    return guides


def build_site(content_dir: Path, sources_path: Path, output_dir: Path) -> None:
    sources = json.loads(sources_path.read_text(encoding='utf-8'))
    for sid, s in sources.items():
        if not re.fullmatch('[a-z0-9-]+', sid):
            raise ValueError(f'unsafe source id: {sid}')
        url = urlsplit(s['url'])
        if url.scheme not in ('http', 'https') or not url.netloc:
            raise ValueError(f'unsafe source URL: {sid}')
        for field in ('title', 'tag', 'region', 'scope', 'checked_at', 'published_at'):
            if field not in s:
                raise ValueError(f'missing source field {field}: {sid}')
    articles = load_guides(content_dir, sources_path.parent)
    by_route = {meta['slug']: (meta, body) for meta, body in articles}
    if 'builds' in by_route and by_route['builds'][0].get('layout') == 'guide-builds':
        preset_meta, intro = by_route['builds']
        references = [by_route[route][0] for route, _ in BUILD_TOPICS]
        preset_meta['source_ids'] = list(dict.fromkeys(
            preset_meta['source_ids'] + [sid for ref in references for sid in ref['source_ids']]))
        for route, (_, mode, _) in BUILD_MODES.items():
            meta = preset_meta if route == 'builds' else preset_meta.copy()
            meta['checked_at'] = max([meta['checked_at']] + [ref['checked_at'] for ref in references])
            meta.update(slug=route, title=f'チャンターのビルド｜{mode}')
            if route != 'builds':
                articles.append((meta, intro))
    article_bodies = {meta['slug']: body for meta, body in articles}
    known = set()
    for meta, body in articles:
        slug = meta['slug']
        if slug and not re.fullmatch(r'[a-z0-9-]+(?:/[a-z0-9-]+)*', slug):
            raise ValueError(f'unsafe slug: {slug}')
        if slug in known:
            raise ValueError(f'duplicate slug: {slug}')
        known.add(slug)
        for sid in meta['source_ids']:
            if sid not in sources:
                raise ValueError(f'unknown source: {sid}')
        for sid in MARKER.findall(body):
            if sid not in meta['source_ids']:
                raise ValueError(f'undeclared source: {sid}')
        if '[[source:' in MARKER.sub('', body):
            raise ValueError(f'invalid source marker: {slug}')
    if '' not in known:
        raise ValueError('missing homepage')

    output_dir.mkdir(parents=True, exist_ok=True)
    expected_pages = {output_dir / slug / 'index.html' for slug in known}
    for old_page in output_dir.rglob('index.html'):
        if old_page not in expected_pages:
            old_page.unlink()
    (output_dir / 'assets').mkdir(exist_ok=True)
    for stale in (output_dir / 'assets').glob('pets.*.js'):
        stale.unlink()
    assets = {}
    for stem, extension in [('style', 'css'), ('events', 'js'), ('stats', 'js')]:
        data = (ROOT / 'assets' / f'{stem}.{extension}').read_bytes()
        name = f'{stem}.{hashlib.sha256(data).hexdigest()[:12]}.{extension}'
        for old in (output_dir / 'assets').glob(f'{stem}.*.{extension}'):
            if old.name != name:
                old.unlink()
        (output_dir / 'assets' / name).write_bytes(data)
        assets[stem] = name
    # Keep the former URL working for an already-open, older document.
    shutil.copyfile(ROOT / 'assets/style.css', output_dir / 'assets/style.css')
    shutil.copyfile(ROOT / '_redirects', output_dir / '_redirects')
    # Content-addressed assets are immutable. HTML revalidates.
    header_rules = [f'{relative_link("", slug)}\n  Cache-Control: public, max-age=0, must-revalidate' for slug in sorted(known)]
    header_rules.extend(f'/assets/{name}\n  Cache-Control: public, max-age=31536000, immutable' for name in assets.values())
    (output_dir / '_headers').write_text('\n\n'.join(header_rules) + '\n', encoding='utf-8')
    template = (ROOT / 'templates/page.html').read_text(encoding='utf-8')
    portal_path = sources_path.parent / 'portal.json'
    profile = json.loads(portal_path.read_text(encoding='utf-8')).get('character') if portal_path.exists() else None
    for meta, body in articles:
        slug = meta['slug']
        body_html = str(markdown2.markdown(body, extras=['tables', 'header-ids'], safe_mode='escape')) if body else ''
        gear_class = any(slug == f'gear/{key}' for key, _ in GEAR_CLASSES)
        body_html = render_tables(body_html, gear_class, skills=slug == 'skills')
        layout = meta.get('layout')
        is_portal = layout in ('portal', 'resources', 'events')
        if layout in ('guide-home', 'guide-builds'):
            partial = 'home.html' if layout == 'guide-home' else 'builds.html'
            body_html += (ROOT / 'templates' / partial).read_text(encoding='utf-8')
            if layout == 'guide-builds':
                body_html += render_build_mode(slug, article_bodies)
        if slug == 'gear/stats':
            calculator = (ROOT / 'templates/stats.html').read_text(encoding='utf-8')
            body_html = body_html.replace('<p>[[calculator]]</p>', calculator)
        body_html = render_tips(body_html)
        body_html = MARKER.sub(lambda m: f'<a class="tag source-tag" href="#source-{m[1]}" title="{html.escape(sources[m[1]]["region"] + " / " + sources[m[1]]["scope"], quote=True)}">{html.escape(sources[m[1]]["tag"])}</a>', body_html)
        compact = slug in ('gear/chanter', 'gear/arcana', 'skills', 'stigma', 'titles')
        if compact:
            body_html = fold_sections(body_html, slug)
        if slug in ('gear/chanter', 'gear/arcana') and profile:
            category = '装備' if slug == 'gear/chanter' else 'アルカナ'
            body_html = render_gear_review(profile, category) + body_html
        if is_portal:
            portal_data = json.loads((sources_path.parent / 'portal.json').read_text(encoding='utf-8'))
            renderer = {'portal': render_portal, 'resources': render_links, 'events': render_events}[layout]
            rendered = renderer(portal_data, sources, meta['source_ids'])
            if layout == 'portal':
                # Daily actions belong above archival patch notes. Leave the Markdown
                # untouched so the scheduled content updater keeps its source of truth.
                body_html = (rendered +
                             '<details class="update-archive" id="updates">'
                             '<summary>Asia向けの更新履歴を読む</summary>'
                             '<div class="update-archive-body">' + body_html + '</div></details>')
            elif layout == 'events':
                # Long official patch summaries remain searchable without pushing
                # the time-sensitive event list below the fold.
                body_html = (rendered +
                             '<details class="update-archive" id="patch-history">'
                             '<summary>パッチ詳細・過去のお知らせを読む</summary>'
                             '<div class="update-archive-body">' + body_html + '</div></details>')
            else:
                body_html = body_html + rendered
        headings = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body_html)
        toc = ''
        if len(headings) >= 3 and not compact and not is_portal and layout not in ('guide-home', 'guide-builds'):
            links = ''.join(f'<li><a href="#{html.escape(anchor, quote=True)}">{re.sub("<[^>]+>", "", title)}</a></li>'
                            for anchor, title in headings)
            toc = '<nav class="article-toc" aria-label="このページの目次"><details><summary>このページの目次</summary><ul>' + links + '</ul></details></nav>'
        script = 'events' if layout in ('portal', 'events') else None
        if slug == 'gear/stats':
            script = 'stats'
        values = {
            'TITLE': html.escape(meta['title']), 'DATE': html.escape(meta['checked_at']),
            'REGION_LABEL': 'Global版・Asia',
            'CSS': f'/assets/{assets["style"]}',
            'HOME': relative_link(slug, ''), 'NAV': navigation(slug, known),
            'BREADCRUMBS': breadcrumbs(slug, meta['title'], known),
            'BODY': section_navigation(slug, known) + gear_subnavigation(slug, known) + toc + body_html,
            'SOURCES': render_sources(meta['source_ids'], sources),
            'PAGE_CLASS': 'page-' + (slug.replace('/', '-') or 'home') + (' page-gear' if slug.startswith('gear/') else ''),
            'ABOUT': relative_link(slug, 'sources'),
            'PAGE_SCRIPTS': (
                f'<script defer src="/assets/{assets[script]}"></script>' if script else ''
            ),
        }
        page = template
        for key, value in values.items():
            page = page.replace('{{' + key + '}}', value)
        page = re.sub(r'href="([^"]+)"', lambda m: 'href="' + html.escape(
            canonical_link(slug, html.unescape(m[1]), known), quote=True) + '"', page)
        if slug == '' and not all(word in page for word in ('AI', '個人利用', '公開情報')):
            raise ValueError('missing AI notice on homepage')
        dest = output_dir / slug / 'index.html'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding='utf-8')


if __name__ == '__main__':
    build_site(ROOT / 'content', ROOT / 'data/sources.json', ROOT / 'dist')
    print(f'Built {len(list((ROOT / "dist").rglob("index.html")))} pages in dist/')
