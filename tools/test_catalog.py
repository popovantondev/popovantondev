"""Tests for the profile catalog and README generation (German root, category tabs, links).

Reads the real public-release.json, so it belongs to the profile repository only.
Run: python -X utf8 tools/test_catalog.py
"""
import importlib.util
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('check_public_docs', ROOT / 'tools' / 'check_public_docs.py')
docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs)


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def tags(html):
    parser = Tags()
    parser.feed(html)
    return parser.tags


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / 'public-release.json').read_text(encoding='utf-8'))
        cls.files = docs.generated(cls.data)

    def test_browser_demos_have_a_try_button_in_their_language(self):
        # PeakMP3 opens its demo, the piano opens its game page — both as the orange button beside the card title.
        pages = {'de': 'index.html', 'ru': 'index-ru.html', 'en': 'index-en.html'}
        for lang, page in pages.items():
            demos = [a['href'] for t, a in tags(self.files[page]) if t == 'a' and a.get('class') == 'try-demo']
            self.assertIn(f'https://popovantondev.github.io/VirtualPianoArranger/play-{lang}.html', demos, page)
            self.assertTrue(any('/PeakMP3/' in h and h.endswith('#demo') for h in demos), page)

    def test_german_is_the_root_language(self):
        self.assertEqual(
            set(self.files),
            {'index.html', 'index-en.html', 'index-ru.html', 'index-de.html',
             'README.md', 'README.en.md', 'README.ru.md'})
        for name, lang in (('index.html', 'de'), ('index-en.html', 'en'), ('index-ru.html', 'ru')):
            self.assertIn('<html lang="%s"' % lang, self.files[name])

    def test_old_german_catalog_name_redirects_to_the_root(self):
        text = self.files['index-de.html']
        self.assertIn('<meta http-equiv="refresh" content="0; url=index.html">', text)
        self.assertIn('<link rel="canonical" href="https://popovantondev.github.io/popovantondev/index.html">', text)
        self.assertIn('<a href="index.html">', text)

    def test_every_card_carries_the_category_from_the_data(self):
        for name in ('index.html', 'index-en.html', 'index-ru.html'):
            cards = {a['id']: a.get('data-category') for t, a in tags(self.files[name]) if t == 'article' and 'id' in a}
            self.assertEqual(cards, self.data['catalog_categories'], name)

    def test_tabs_start_on_all_and_cover_the_four_categories(self):
        for name in ('index.html', 'index-en.html', 'index-ru.html'):
            tabs = [a for t, a in tags(self.files[name]) if t == 'button' and a.get('role') == 'tab']
            self.assertEqual([a['data-category'] for a in tabs], ['all', 'lernen', 'medien', 'werkzeuge', 'daten', 'spiele'], name)
            self.assertEqual([a['aria-selected'] for a in tabs], ['true', 'false', 'false', 'false', 'false', 'false'], name)
        self.assertIn('>Daten &amp; Backup<', self.files['index.html'])

    def test_catalog_footer_has_impressum_and_datenschutz(self):
        for name in ('index.html', 'index-en.html', 'index-ru.html'):
            footer = self.files[name].split('<footer', 1)[1]
            self.assertIn('href="impressum.html"', footer, name)
            self.assertIn('href="datenschutz.html"', footer, name)

    def test_nothing_generated_links_to_an_about_page(self):
        for name, text in self.files.items():
            self.assertNotRegex(text, r'(?i)(href=["\']|\]\()[^"\')]*about', name)

    def test_readme_cards_are_grouped_by_the_four_categories_and_open_the_program_site(self):
        # The long table became a grid of card pictures, one per program, under its category heading.
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from catalog_page import CATS as CATEGORIES
        games = self.data.get('catalog_games', [])
        order = ('lernen', 'medien', 'werkzeuge', 'daten') + (('spiele',) if games else ())
        for name, lang in (('README.md', 'de'), ('README.en.md', 'en'), ('README.ru.md', 'ru')):
            text = self.files[name]
            body = text.split('\n## ', 3)[2]                  # the section "All applications"
            sections = re.split(r'\n### ', body)[1:]
            self.assertEqual([s.splitlines()[0] for s in sections],
                             [CATEGORIES[c][lang] for c in order], name)
            seen = []
            for section in sections:
                category = next(c for c in CATEGORIES if CATEGORIES[c][lang] == section.splitlines()[0])
                cards = re.findall(r'<a href="([^"]+)"><picture>.*?alt="([^"]+)"></picture></a>', section)
                expected = [p for p in self.data['projects'] + games if self.data['catalog_categories'][p['repo']] == category]
                self.assertEqual([c[0] for c in cards], [self.data['catalog_websites'][p['repo']][lang] for p in expected], name)
                for (href, alt), p in zip(cards, expected):
                    self.assertTrue(alt.startswith(p['name'].replace('&', '&amp;') + ' — ') or lang == 'ru', (name, alt))
                seen += [p['repo'] for p in expected]
            self.assertEqual(sorted(seen), sorted(p['repo'] for p in self.data['projects'] + games), name)
            self.assertEqual(len(seen), 13 + len(games), name)

    def test_program_count_comes_from_the_catalog_not_from_the_text(self):
        import copy
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from catalog_page import marquee_sub, apps_count
        fewer = copy.deepcopy(self.data)
        fewer['projects'] = fewer['projects'][:-1]
        fewer['catalog_games'] = []                       # count only the applications here; games add to the hero number
        gone = self.data['projects'][-1]['repo']
        for lang, word in (('de', 'Anwendungen'), ('en', 'applications'), ('ru', 'приложений')):
            self.assertIn('20 ' + word, marquee_sub(lang, 20))
            self.assertIn('19 ' + word, marquee_sub(lang, 19))
            self.assertNotIn('20 ', marquee_sub(lang, 19))
            self.assertEqual(apps_count(21, 'ru'), '21 приложение')
            self.assertEqual(apps_count(22, 'ru'), '22 приложения')
            page = docs.catalog(fewer, lang)
            self.assertIn('12 ' + word, page)
            self.assertNotIn('13 ' + word, page)
            # The banner picture still says 14 until it is rebuilt (validate reports that); the text must already say 12.
            readme = re.sub(r'<picture>.*?</picture>', '', docs.profile_readme(fewer, lang))
            self.assertIn('12 ' + word, readme)
            self.assertNotIn('13 ' + word, readme)
            self.assertNotIn('card-' + gone + '-', readme)

    def test_readme_table_names_open_the_program_site_and_source_is_separate(self):
        for name, lang in (('README.md', 'de'), ('README.en.md', 'en'), ('README.ru.md', 'ru')):
            table = self.files[name].split('|---|---|---|', 1)[1].split('##', 1)[0]
            for p in self.data['projects']:
                site = self.data['catalog_websites'][p['repo']][lang]
                row = next(r for r in table.splitlines() if r.startswith('| [%s](' % p['name']))
                self.assertTrue(row.startswith('| [%s](%s)' % (p['name'], site)), (name, p['repo']))
                self.assertIn('(%s)' % p['source_url'], row, (name, p['repo']))

    def test_german_readme_uses_sie(self):
        text = self.files['README.md']
        self.assertNotRegex(text, r'\b(Lade|Gib|nutze|dein\w*|dich|dir)\b')
        self.assertIn('Laden Sie', text)

    def test_built_with_lists_every_technology_once(self):
        tokens = {t for stack in self.data['catalog_stacks'].values() for t in stack.split(' · ')}
        for name in ('README.md', 'README.en.md', 'README.ru.md'):
            tail = self.files[name].rsplit('\n### ', 1)[1].splitlines()[2]
            self.assertEqual(sorted(tail.split(' · ')), sorted(tokens), name)

    def test_readme_language_switcher_uses_the_new_names(self):
        for name in ('README.md', 'README.en.md', 'README.ru.md'):
            first = self.files[name].splitlines()[0]
            self.assertIn('<a href="README.md">Deutsch</a>', first)
            self.assertIn('<a href="README.en.md">English</a>', first)
            self.assertIn('<a href="README.ru.md">Русский</a>', first)

    def test_marquee_has_two_opposite_tracks_with_every_program_site(self):
        for name, lang in (('index.html', 'de'), ('index-en.html', 'en'), ('index-ru.html', 'ru')):
            html = self.files[name]
            section = html.split('id="marquee"', 1)[1].split('id="catalog"', 1)[0]
            ts = tags(section)
            tracks = [a for t, a in ts if t == 'div' and 'marquee-track' in a.get('class', '').split()]
            self.assertEqual(len(tracks), 2, name)
            rows = [a for t, a in ts if t == 'div' and 'marquee' in a.get('class', '').split()]
            self.assertEqual(sorted(a['class'] for a in rows), ['marquee marquee-forward', 'marquee marquee-reverse'], name)
            hidden = [a for t, a in ts if t == 'div' and a.get('aria-hidden') == 'true']
            self.assertEqual(len(hidden), 2, name)
            links = [a for t, a in ts if t == 'a']
            self.assertEqual(len(links), 26, name)
            live = [a for a in links if a.get('tabindex') != '-1']
            copies = [a for a in links if a.get('tabindex') == '-1']
            self.assertEqual(len(live), 13, name)
            self.assertEqual(len(copies), 13, name)
            expected = {self.data['catalog_websites'][p['repo']][lang] for p in self.data['projects']}
            self.assertEqual({a['href'] for a in live}, expected, name)
            self.assertEqual(len(expected), 13, name)

    def test_marquee_pauses_on_hover_and_focus_and_respects_reduced_motion(self):
        css = (ROOT / 'assets' / 'catalog.css').read_text(encoding='utf-8')
        self.assertRegex(css, r'\.marquee:hover\s+\.marquee-track')
        self.assertRegex(css, r'\.marquee:focus-within\s+\.marquee-track')
        reduced = css.split('prefers-reduced-motion:reduce', 1)[1]
        self.assertIn('.marquee', reduced)
        self.assertIn('animation:none', reduced.replace(' ', ''))

    def test_open_graph_tags_use_the_studio_banner_of_the_language(self):
        base = 'https://popovantondev.github.io/popovantondev/'
        for name, lang, locale, url in (('index.html', 'de', 'de_DE', 'index.html'),
                                        ('index-en.html', 'en', 'en_US', 'index-en.html'),
                                        ('index-ru.html', 'ru', 'ru_RU', 'index-ru.html')):
            meta = {}
            for t, a in tags(self.files[name].split('</head>', 1)[0]):
                if t == 'meta' and (a.get('property') or a.get('name')):
                    meta[a.get('property') or a.get('name')] = a.get('content')
            self.assertEqual(meta['og:type'], 'website', name)
            self.assertEqual(meta['og:locale'], locale, name)
            self.assertEqual(meta['og:url'], base + url, name)
            self.assertEqual(meta['og:image'], base + 'assets/profile-studio-%s.png' % lang, name)
            self.assertEqual((meta['og:image:width'], meta['og:image:height']), ('2048', '768'), name)
            self.assertTrue(meta['og:image:alt'], name)
            self.assertTrue(meta['og:title'] and meta['og:description'], name)
            self.assertEqual(meta['twitter:card'], 'summary_large_image', name)
            self.assertTrue((ROOT / 'assets' / ('profile-studio-%s.png' % lang)).is_file())

    def test_piano_card_sits_right_of_the_peakmp3_card_in_one_row(self):
        for name, lang in (('index.html', 'de'), ('index-en.html', 'en'), ('index-ru.html', 'ru')):
            html = self.files[name]
            row = html.split('class="demo-feature-row"', 1)[1].split('id="marquee"', 1)[0]
            links = [a for t, a in tags(row) if t == 'a' and 'peak-demo-feature' in a.get('class', '').split()]
            games = self.data.get('catalog_games', [])
            self.assertEqual(len(links), 2 + len(games), name)  # browser games: one wide card under the two
            peak, piano = links[:2]
            self.assertEqual([a['href'] for a in links[2:]], [g['play_url'] for g in games], name)
            self.assertIn('/PeakMP3/', peak['href'], name)
            self.assertEqual(piano['href'], 'https://popovantondev.github.io/VirtualPianoArranger/play-%s.html' % lang, name)
            imgs = [a for t, a in tags(row) if t == 'img' and a.get('class') != 'demo-m-art']
            arts = [a['src'] for t, a in tags(row) if t == 'img' and a.get('class') == 'demo-m-art']
            self.assertEqual(arts, ['assets/peakmp3-demo-thumb-%s.webp' % lang, 'assets/piano-demo-keys.svg'] + [self.data['catalog_icons'][g['repo']] for g in games], name)  # phone card pictures
            self.assertEqual(row.count('class="demo-m"'), 2 + len(games), name)  # phone cards: real text instead of the 7 px SVG text
            for art in arts:
                self.assertTrue((ROOT / art).is_file(), art)
            self.assertEqual([a['src'] for a in imgs], ['assets/peakmp3-demo-%s.svg' % lang, 'assets/piano-demo-%s.svg' % lang] + ['assets/%s-demo-%s.svg' % (g['repo'], lang) for g in games], name)
            self.assertEqual({(a['width'], a['height']) for a in imgs[:2]}, {('1400', '520')}, name)
            self.assertEqual({(a['width'], a['height']) for a in imgs[2:]}, {('2800', '520')} if games else set(), name)  # full row, same type size
            self.assertTrue((ROOT / 'assets' / ('piano-demo-%s.svg' % lang)).is_file())
        css = (ROOT / 'assets' / 'catalog.css').read_text(encoding='utf-8')
        self.assertRegex(css, r'\.demo-feature-row\{display:grid;grid-template-columns:repeat\(2')
        self.assertRegex(css, r'max-width:760px\)\{\s*\.demo-feature-row\{grid-template-columns:1fr')
        self.assertRegex(css, r'\.hint-touch\{display:none\}')  # swipe hint of the ticker only on touch / reduced motion

    def test_generated_pages_validate_against_the_files_on_disk(self):
        errors = docs.validate(self.data, self.files)
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
