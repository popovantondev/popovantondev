"""Render and verify user-facing release summaries from public-release.json."""
from pathlib import Path
from html import escape, unescape
from html.parser import HTMLParser
import argparse, http.client, json, os, re, sys, time, urllib.error, urllib.request

ROOT=Path(__file__).resolve().parents[1]
LABELS={
 'ru':dict(download='Скачать',source='Исходники',guide='Инструкция',bug='Сообщить об ошибке',setup='Требования и ограничения',start='Первые шаги',files='Файлы приложения',checksum='Контрольные суммы',release='Выпуск',preview='Предварительный выпуск',source_status='Только исходники',catalog='Программы',intro='Приложения для повседневных задач. Выберите программу, проверьте требования и откройте руководство.',all='Все программы',os='Платформа',status='Статус',links='Ссылки',notice='Перед использованием прочитайте руководство и примечания к выпуску.',more='Дополнительные снимки',stack='Стек Telegram Media Sender',caption='Демонстрационный интерфейс; настоящий аккаунт Telegram не подключён.',lc_caption='Опубликованная демонстрация v2.4 с синтетическими данными.',details='Посмотреть интерфейс'),
 'de':dict(download='Herunterladen',source='Quellcode',guide='Anleitung',bug='Fehler melden',setup='Voraussetzungen und Grenzen',start='Erste Schritte',files='App-Dateien',checksum='Prüfsummen',release='Release',preview='Vorabversion',source_status='Nur Quellcode',catalog='Programme',intro='Anwendungen für alltägliche Aufgaben. Programm wählen, Voraussetzungen prüfen und die Anleitung öffnen.',all='Alle Programme',os='Plattform',status='Status',links='Links',notice='Vor der Nutzung die Anleitung und Release-Hinweise lesen.',more='Weitere Ansichten',stack='Technik von Telegram Media Sender',caption='Demo-Oberfläche; kein echtes Telegram-Konto verbunden.',lc_caption='Veröffentlichte Demo v2.4 mit synthetischen Daten.',details='Oberfläche ansehen'),
 'en':dict(download='Download',source='Source',guide='User guide',bug='Report a problem',setup='Requirements and limitations',start='First steps',files='Application files',checksum='Checksums',release='Release',preview='Preview',source_status='Source only',catalog='Applications',intro='Applications for everyday tasks. Choose a program, check its requirements and open the guide.',all='All applications',os='Platform',status='Status',links='Links',notice='Read the guide and release notes before use.',more='More screenshots',stack='Telegram Media Sender technology',caption='Demonstration interface; no real Telegram account connected.',lc_caption='Published v2.4 demonstration with synthetic data.',details='See the interface')}
START='<!-- public-release:start -->'
END='<!-- public-release:end -->'
LANGS=('de','en','ru')
def status(d,l):
    label=LABELS[l][{'release':'release','preview':'preview','source':'source_status'}[d['status']]]
    return label+' '+d['version'] if re.match(r'^\d',d['version']) else label
def actions(d,l,websites=None):
    t=LABELS[l]
    result=[(t['download'] if d['release_url'] else t['source'],d['release_url'] or d['source_url'])]
    website=d.get('navigation',{}).get(l,{}).get('website') or (websites or {}).get(d['repo'],{}).get(l)
    if website:
        result.append(({'ru':'О программе','de':'Über die App','en':'About the app'}[l],website))
        if d['repo']=='PeakMP3':result.append(({'ru':'Попробовать в браузере','de':'Im Browser testen','en':'Try in browser'}[l],website+'#demo'))
    return result+[(t['guide'],d['help_url'].format(lang=l)),(t['bug'],d['feedback_url'])]

def markdown(d,l):
    t=LABELS[l];out=[d['description'][l],'',f"**{d['platform']} · {status(d,l)}**",'', ' · '.join(f'**[{label}]({url})**' for label,url in actions(d,l)),'',f"**{t['setup']}:** {d['requirements'][l]}",'',f"**{t['start']}:** {d['start'][l]}"]
    if d['downloads']:
        out+=['',f"**{t['files']}:**"]
        assets={a['name']:a for a in d['assets']}
        out+=['',*[f"- [`{name}`]({assets[name]['url']})" for name in d['downloads']]]
        out+=['',f"**{t['checksum']}:** "+' · '.join(f"[`{name}`]({assets[name]['url']})" for name in d['checksums'])]
    return START+'\n'+'\n'.join(out)+'\n'+END
def html_summary(d,l):
    t=LABELS[l];e=escape
    out=[f'<section class="topic release-summary" aria-label="{e(t["start"])}">',f'<p>{e(d["description"][l])}</p>',f'<p><strong>{e(d["platform"])} · {e(status(d,l))}</strong></p>','<p class="release-actions">'+' '.join(f'<a class="release-link" href="{e(url)}">{e(label)}</a>' for label,url in actions(d,l))+'</p>',f'<p><strong>{e(t["setup"])}:</strong> {e(d["requirements"][l])}</p>',f'<p><strong>{e(t["start"])}:</strong> {e(d["start"][l])}</p>']
    if d['downloads']:
        assets={a['name']:a for a in d['assets']}
        out += [f'<h2>{e(t["files"])}</h2>','<ul>']+[f'<li><a href="{e(assets[name]["url"])}"><code>{e(name)}</code></a></li>' for name in d['downloads']]+['</ul>',f'<p><strong>{e(t["checksum"])}:</strong> '+' · '.join(f'<a href="{e(assets[n]["url"])}">{e(n)}</a>' for n in d['checksums'])+'</p>']
    out+=['</section>']
    return START+'\n'+'\n'.join(out)+'\n'+END
CSS='.release-summary code{overflow-wrap:anywhere}.release-actions{display:flex;gap:8px;flex-wrap:wrap}.release-link{display:inline-block;padding:9px 13px;border:1px solid #bdd1ed;border-radius:10px;background:#edf4ff;color:#0753ad;font-weight:650;text-decoration:none}.release-link:focus-visible{outline:3px solid #1677ff;outline-offset:3px}'
def replace_block(text,block):
    if START in text:
        return re.sub(re.escape(START)+'.*?'+re.escape(END),lambda _:block,text,flags=re.S)
    return None
def generated_app(d):
    generated={}
    for l,paths in d['readmes'].items():
        for name in paths:
            text=(ROOT/name).read_text(encoding='utf-8');new=replace_block(text,markdown(d,l))
            if new is None:
                # Keep the detailed documentation, illustrations and rights intact.
                match=re.search(r'^# .+$',text,re.M)
                if not match: raise ValueError('Missing project title: '+name)
                text=re.sub(r'^\[(?:User guide|Benutzerhandbuch|Руководство пользователя)\]\(https://popovantondev\.github\.io/[^\n]+\)\n\n','',text,flags=re.M)
                match=re.search(r'^# .+$',text,re.M)
                new=text[:match.end()]+'\n\n'+markdown(d,l)+text[match.end():]
            generated[name]=new
    for l,name in d['guides'].items():
        text=(ROOT/name).read_text(encoding='utf-8');new=replace_block(text,html_summary(d,l))
        if new is None:
            # Place the install summary after the hero, before screenshots and details.
            hero=re.search(r'<section\b[^>]*class="hero(?: [^"]*)?"[^>]*>.*?</section>',text,re.S)
            if not hero: raise ValueError('Missing guide hero: '+name)
            new=text[:hero.end()]+'\n'+html_summary(d,l)+'\n'+text[hero.end():]
        if CSS not in new: new=new.replace('</style>',CSS+'\n</style>',1)
        generated[name]=new
    return generated
SITE='https://popovantondev.github.io/popovantondev/'
def catalog_file(l):
    """German is the root language: index.html / README.md; the others carry a language suffix."""
    return 'index.html' if l=='de' else 'index-'+l+'.html'
def readme_file(l):
    return 'README.md' if l=='de' else 'README.'+l+'.md'
PROFILE_LABELS={
 'ru':dict(website='Сайт',demo='Попробовать в браузере',play='Играть в браузере',shared='{a} входит в установочный пакет {b}, поэтому ссылка «Скачать» у {a} ведёт на релиз {b}.'),
 'de':dict(website='Webseite',demo='Im Browser testen',play='Im Browser spielen',shared='{a} wird im Installationspaket von {b} ausgeliefert; der Download-Link von {a} führt deshalb zum Release von {b}.'),
 'en':dict(website='Website',demo='Try in browser',play='Play in the browser',shared='{a} ships inside the {b} installer, so the download link of {a} opens the {b} release.')}
def program_site(p,l,websites=None):
    """The program's own website; catalog_websites (curated in this repository) wins over mirrored navigation."""
    return (websites or {}).get(p['repo'],{}).get(l) or p.get('navigation',{}).get(l,{}).get('website') or p['source_url']
def profile_actions(p,l,websites=None):
    """Buttons of one program in the catalog and the README: (kind,label,url). Source code is always its own link."""
    t=LABELS[l];x=PROFILE_LABELS[l];site=program_site(p,l,websites)
    out=[]
    if p['release_url']:out.append(('download',t['download'],p['release_url']))
    out.append(('website',x['website'],site))
    out.append(('source',t['source'],p['source_url']))
    out.append(('guide',t['guide'],p['help_url'].format(lang=l)))
    if p['repo']=='PeakMP3':out.append(('demo',x['demo'],site+'#demo'))
    if p['repo']=='VirtualPianoArranger':out.append(('demo',x['play'],site.rsplit('/',1)[0]+f'/play-{l}.html'))
    out.append(('bug',t['bug'],p['feedback_url']))
    return out
def shared_note(d,l):
    """One sentence per program that ships inside another program's installer (PeakMP3)."""
    names={p['repo']:p['name'] for p in d['projects']}
    return [PROFILE_LABELS[l]['shared'].format(a=p['name'],b=names.get(p['shared_distribution']['repo'],p['shared_distribution']['repo'])) for p in d['projects'] if p.get('shared_distribution')]
def built_with(d,l):
    """Technologies from catalog_stacks, most used first; JavaScript keeps its link to Quick Answer."""
    counts={}
    for stack in d['catalog_stacks'].values():
        for token in stack.split(' · '):counts[token]=counts.get(token,0)+1
    quick=next(p for p in d['projects'] if p['repo']=='QuickAnswer')
    site=program_site(quick,l,d.get('catalog_websites'))
    return ' · '.join(f'[JavaScript — {quick["name"]}]({site})' if token=='JavaScript' else token for token in sorted(counts,key=lambda k:-counts[k]))
PROFILE_MANIFEST='docs/readme/manifest.json'
def profile_manifest():
    """Pictures of the profile README (built by GitHubPolish tools/readme_kit/profile_kit.py, committed here so this check runs alone)."""
    path=ROOT/PROFILE_MANIFEST
    if not path.is_file():raise ValueError(PROFILE_MANIFEST+' is missing: build the profile pictures (GitHubPolish readme_kit profile_kit.py)')
    return json.loads(path.read_text(encoding='utf-8'))
def profile_picture(manifest,raw,kind,l,href):
    """<a><picture> with the dark source; width, height and alt come from the manifest (alt names the program or the card)."""
    pick=lambda theme:next((i for i in manifest['images'] if i['kind']==kind and i['lang']==l and i['theme']==theme),None)
    light,dark=pick('light'),pick('dark')
    if not light or not dark:raise ValueError(f'{PROFILE_MANIFEST}: no {kind} picture for {l} in both themes')
    return f'<a href="{escape(href)}"><picture><source media="(prefers-color-scheme: dark)" srcset="{raw+dark["path"]}"><img src="{raw+light["path"]}" width="{light["width"]}" alt="{escape(light["alt"])}"></picture></a>'
def profile_wide_picture(manifest,raw,kind,narrow,l,href):
    """Long card on desktop, the ordinary demo card on a phone (<= 600 px): first matching <source> wins."""
    pick=lambda k,theme:next((i for i in manifest['images'] if i['kind']==k and i['lang']==l and i['theme']==theme),None)
    wl,wd,nl,nd=pick(kind,'light'),pick(kind,'dark'),pick(narrow,'light'),pick(narrow,'dark')
    if not all((wl,wd,nl,nd)):raise ValueError(f'{PROFILE_MANIFEST}: no {kind}/{narrow} pictures for {l} in both themes')
    return (f'<a href="{escape(href)}"><picture><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="{raw+nd["path"]}">'
            f'<source media="(max-width: 600px)" srcset="{raw+nl["path"]}"><source media="(prefers-color-scheme: dark)" srcset="{raw+wd["path"]}">'
            f'<img src="{raw+wl["path"]}" width="{wl["width"]}" alt="{escape(wl["alt"])}"></picture></a>')
def profile_readme(d,l):
    sys.path.insert(0,str(ROOT/'tools'))
    from catalog_page import apps_count,marquee_sub,CATS,GAME,DEMO,games,total
    from kit_programs import CATEGORIES
    t=LABELS[l];e=escape;websites=d.get('catalog_websites');n=total(d)
    manifest=profile_manifest();raw='https://raw.githubusercontent.com/popovantondev/'+d['repo']+'/main/'
    copy={
        'en':{'intro':'I build desktop tools for studying, working with media and managing everyday tasks on macOS and Windows.','count':'The catalog currently lists {apps}.','catalog':'Browse applications & guides','try':'Try it now','all':'All applications','table':'Links to downloads, guides and bug reports','screens':'Interface previews','help':'Downloads & support','help_text':'Open a program’s guide for requirements and first steps. Download the application from Releases, not the source-code ZIP. Preview releases are still being developed; source-only projects have no ready-to-install package.','support':'For help or a bug report, use “Report a problem” in the application row. Include the application version, operating system and steps to reproduce the problem.','tech':'Built with'},
        'ru':{'intro':'Разрабатываю приложения для учёбы, работы с медиа и повседневных задач на macOS и Windows.','count':'В каталоге сейчас {apps}.','catalog':'Каталог программ и руководств','try':'Попробовать сразу','all':'Все программы','table':'Ссылки на загрузку, инструкции и сообщения об ошибках','screens':'Посмотреть интерфейсы','help':'Загрузка и помощь','help_text':'В руководстве каждой программы указаны требования и первые шаги. Скачивайте приложение из Releases, а не ZIP с исходниками. Preview — предварительные версии; для проектов со статусом «Только исходники» готового установочного пакета нет.','support':'Для вопроса или сообщения об ошибке откройте «Сообщить об ошибке» в строке программы. Укажите версию программы, ОС и действия, после которых возникла проблема.','tech':'Технологии'},
        'de':{'intro':'Ich entwickle Desktop-Anwendungen fürs Lernen, für Medien und für alltägliche Aufgaben unter macOS und Windows.','count':'Im Katalog stehen derzeit {apps}.','catalog':'Anwendungen und Anleitungen entdecken','try':'Gleich ausprobieren','all':'Alle Anwendungen','table':'Links zu Download, Anleitung und Fehlermeldung','screens':'Oberflächen ansehen','help':'Downloads und Hilfe','help_text':'Die Anleitung jeder Anwendung enthält Voraussetzungen und erste Schritte. Laden Sie die Anwendung aus Releases herunter, nicht das Quellcode-ZIP. Preview-Versionen werden noch entwickelt; Projekte mit dem Status „Nur Quellcode“ haben kein fertiges Installationspaket.','support':'Für Fragen oder Fehlerberichte nutzen Sie „Fehler melden“ in der Zeile der Anwendung. Geben Sie die Programmversion, das Betriebssystem und die Schritte zum Nachstellen an.','tech':'Technologien'}
    }[l]
    catalog_url=SITE+catalog_file(l)
    links=lambda p:' · '.join(f'[{label}]({url})' for kind,label,url in profile_actions(p,l,websites) if kind!='website')
    out=['<p align="right">'+' · '.join(f'<a href="{readme_file(x)}">{name}</a>' for x,name in (('ru','Русский'),('de','Deutsch'),('en','English')))+'</p>','',
         profile_picture(manifest,raw,'banner',l,catalog_url),'',
         copy['intro']+' '+copy['count'].format(apps=apps_count(n,l)),'',f'**[→ {copy["catalog"]}]({catalog_url})**','']
    if any(p['repo']=='PeakMP3' for p in d['projects']):
        demo=program_site(next(p for p in d['projects'] if p['repo']=='PeakMP3'),l,websites)+'#demo'
        piano=f'https://popovantondev.github.io/VirtualPianoArranger/play-{l}.html'
        # Two cards side by side: PeakMP3 on the left, the piano on the right (they wrap under each other on a phone).
        out+=[f'## {copy["try"]}','','<p>',profile_picture(manifest,raw,'demo-peakmp3',l,demo),profile_picture(manifest,raw,'demo-piano',l,piano),
             # Browser games: a long card as wide as the two demos, in the SAME paragraph so it wraps under them with the same gap as between them (Anton 02.12).
             *[profile_wide_picture(manifest,raw,'wide-'+g['repo'],'demo-'+g['repo'],l,g['play_url']) for g in games(d)],'</p>','']
    out+=[f'## {copy["all"]}','']
    for category in ('lernen','medien','werkzeuge','daten','spiele'):
        cards=[p for p in d['projects']+games(d) if d['catalog_categories'][p['repo']]==category]
        if not cards:continue
        out+=[f'### {CATS[category][l]}','','<p>',*[profile_picture(manifest,raw,'card-'+p['repo'],l,program_site(p,l,websites)) for p in cards],'</p>','']
    # The long table stays as text for readers, search and assistive tech; the cards above are its picture.
    out+=['<details>',f'<summary>{copy["table"]}</summary>','',f'| {t["catalog"]} | {t["os"]} / {t["status"]} | {t["links"]} |','|---|---|---|']
    for p in d['projects']:
        out.append(f'| [{p["name"]}]({program_site(p,l,websites)}) | {p["platform"]}<br>{status(p,l)} | {links(p)} |')
    for g in games(d):
        x=GAME[l];out.append(f'| [{g["name"]}]({websites[g["repo"]][l]}) | {g["platform"]}<br>{x["status"]} | [{x["play"]}]({g["play_url"]}) · [{t["source"]}]({g["source_url"]}) · [{t["bug"]}]({g["feedback_url"]}) |')
    out+=['',*[f'*{note}*' for note in shared_note(d,l)],'','</details>','']
    # Preview pictures of the programs are linked, not embedded: the profile keeps its picture weight small.
    names={p['repo']:p['name'] for p in d['projects']}
    previews=[f'[{names[i["repo"]]}](https://raw.githubusercontent.com/popovantondev/{i["repo"]}/main/{i["path"]})' for i in manifest.get('previews',[]) if i['lang']==l and i['repo'] in names]
    out+=[f'## {copy["screens"]}','',' · '.join(previews),'']
    out+=[f'## {copy["help"]}','',copy['help_text'],'',copy['support'],'',f'### {copy["tech"]}','',built_with(d,l),'',t['notice'],'']
    return '\n'.join(out)
REDIRECT_NAMES={'ru':'RU','de':'DE','en':'EN'}
def legacy_catalog():
    """index-de.html used to be the German catalog; it now forwards to the German root page."""
    langs=' · '.join(f'<a href="{catalog_file(x)}" lang="{x}" hreflang="{x}">{REDIRECT_NAMES[x]}</a>' for x in ('ru','de','en'))
    return f'''<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><script>location.replace('index.html'+location.hash)</script><meta http-equiv="refresh" content="0; url=index.html"><link rel="canonical" href="{SITE}index.html"><meta name="robots" content="noindex"><title>popovantondev — Weiterleitung</title></head>
<body><p>Diese Seite ist umgezogen: <a href="index.html">zum Anwendungskatalog</a>.</p><p>{langs}</p></body></html>
'''
def catalog(d,l):
    sys.path.insert(0,str(ROOT/'tools'))
    from catalog_page import render
    return render(d,l,LABELS,status,lambda p,lang:profile_actions(p,lang,d.get('catalog_websites')),shared_note(d,l))

def generated(d):
    if 'projects' not in d:
        pages=generated_app(d)
        for l in LANGS:
            t=LABELS[l]
            headings={'ru':['Изменения','Совместимость','Установка','Ограничения','Контрольные суммы'],'de':['Änderungen','Kompatibilität','Installation','Grenzen','Prüfsummen'],'en':['Changes','Compatibility','Installation','Limitations','Checksums']}[l]
            changes={'ru':'Изменения версии:','de':'Änderungen dieser Version:','en':'Version changes:'}[l]
            pages['docs/release-notes.'+l+'.md']='\n'.join([f'# {d["name"]} · {status(d,l)}','',f'## {headings[0]}','',changes+' '+d['source_url']+'/commits/main/','',f'## {headings[1]}','',d['platform'],'',f'## {headings[2]}','',d['start'][l],'',f'## {headings[3]}','',d['requirements'][l],'',f'## {headings[4]}','',(' · '.join(f'[{n}]({next(a["url"] for a in d["assets"] if a["name"]==n)})' for n in d['checksums']) or t['source_status']),''])
        return pages
    return {**{readme_file(l):profile_readme(d,l) for l in LANGS},**{catalog_file(l):catalog(d,l) for l in LANGS},'index-de.html':legacy_catalog()}
class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.images=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a' and a.get('href'):self.links.append(a['href'])
        if tag=='img' and a.get('src'):self.images.append(a['src'])
        if tag in ('source','img') and a.get('srcset'):
            for candidate in a['srcset'].split(','):
                parts=candidate.split()
                if parts and not parts[0].startswith('data:'):self.images.append(parts[0])
def fetch_bytes(request, attempts=3):
    """Retry temporary transport errors; permanent HTTP errors still fail."""
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                http.client.IncompleteRead, http.client.RemoteDisconnected):
            if attempt == attempts - 1:
                raise
        time.sleep(attempt + 1)

def distribution_errors(p):
    shared=p.get('shared_distribution')
    if not shared:
        if p.get('release_url') and not p.get('tag'):
            return [p['repo']+': release without an own tag requires shared_distribution']
        return []
    errors=[]
    repo=shared.get('repo','');version=shared.get('version','');tag=shared.get('tag','')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',repo) or repo in ('.','..'):
        errors.append(p['repo']+': invalid shared distribution repository')
    expected='https://github.com/popovantondev/'+repo+'/releases/tag/'+tag
    if p.get('tag') is not None:errors.append(p['repo']+': shared distribution must not impersonate an own release tag')
    if not version or tag!='v'+version:errors.append(p['repo']+': shared distribution version/tag mismatch')
    if shared.get('release_url')!=expected or p.get('release_url')!=expected:errors.append(p['repo']+': shared release URL mismatch')
    if shared.get('application_versions',{}).get(p['repo'])!=p['version']:errors.append(p['repo']+': shared distribution application version mismatch')
    prefix='https://github.com/popovantondev/'+repo+'/releases/download/'+tag+'/'
    for asset in p.get('assets',[]):
        if asset['url']!=prefix+asset['name']:errors.append(p['repo']+': shared asset URL mismatch '+asset['name'])
    return errors

def release_target(p):
    shared=p.get('shared_distribution')
    return (shared['repo'],shared['tag']) if shared else (p['repo'],p['tag'])

def validate(d,files,online=False,published=False):
    errors=[]
    projects=d.get('projects',[d])
    for p in projects:
        errors.extend(distribution_errors(p))
        expected='https://popovantondev.github.io/'+p['repo']+'/Guide-{lang}.html'
        if p['help_url']!=expected:errors.append(p['repo']+': guide URL must target localized published HTML')
        if p['feedback_url'] not in (p['source_url']+'/issues/new/choose', p['source_url']+'/issues/new'):errors.append(p['repo']+': incorrect feedback destination')
        if p['status']=='source' and (p['release_url'] or p['downloads']):errors.append(p['repo']+': source-only project advertises a release')
        if p['tag'] and p['release_url']!=p['source_url']+'/releases/tag/'+p['tag']:errors.append(p['repo']+': release URL/tag mismatch')
        for field in ('description','requirements','start'):
            if set(p[field])!=set(LANGS):errors.append(p['repo']+': incomplete localization '+field)
    if 'projects' in d:
        try:manifest=profile_manifest()
        except ValueError as exc:errors.append(str(exc))
        else:
            listed=len(projects)+len(d.get('catalog_games',[]))
            if manifest.get('programs')!=listed:errors.append(f'{PROFILE_MANIFEST}: the banner shows {manifest.get("programs")} programs but the catalog has {listed}: rebuild the profile pictures')
    for name,expected in files.items():
        text=(ROOT/name).read_text(encoding='utf-8')
        if text!=expected:errors.append(name+': regenerate release summary')
        links=Links();links.feed(text)
        for href in links.links+re.findall(r'(?<!!)\[[^\]]+\]\(([^\s)]+)',text):
            # Nothing public may point to the personal about pages (owner's rule).
            if 'projects' in d and re.search(r'(?:^|/)about(?:-[a-z]{2})?\.html',href):errors.append(name+': links to an about page '+href)
            if href.startswith(('#','mailto:')) or '://' in href:continue
            path=(ROOT/name).parent/unescape(href.split('#',1)[0].split('?',1)[0])
            if not path.exists():errors.append(name+': missing local link '+href)
        images=links.images+re.findall(r'!\[[^\]]*\]\(([^\s)]+)',text)
        for src in images:
            if src.startswith('https://raw.githubusercontent.com/popovantondev/'+d['repo']+'/main/'):
                src=src.split('/main/',1)[1];path=ROOT/src
            elif '://' not in src:path=(ROOT/name).parent/src
            else:continue
            if not path.is_file():errors.append(name+': missing image '+src)
        if name.endswith('.html'):
            l=re.search(r'<html[^>]*lang="([^"]+)"',text).group(1)
            for other in LANGS:
                target='Guide-'+other+'.html' if 'projects' not in d else catalog_file(other)
                if target not in links.links:errors.append(name+': missing language link '+target)        # Restrict this guard to public descriptions, not functional application prompts.
        visible=unescape(re.sub(r'<[^>]*>',' ',text))
        if re.search(r'(?:made|built|generated|created)\s+(?:with|by|using)\s+(?:ChatGPT|Codex|OpenAI)|(?:сделан\w*|создан\w*|сгенерирован\w*)\s+(?:через|с помощью)\s+(?:ChatGPT|Codex)|(?:erstellt|generiert)\s+(?:mit|durch)\s+(?:ChatGPT|Codex)|imagegen\s+prompt|PORTFOLIO(?:\.|_).*(?:VIDEO|SCENARIO)',visible,re.I):errors.append(name+': internal production content')
    for path in ROOT.rglob('*'):
        if '.git' in path.parts:continue
        if path.name=='AGENTS.md' or (path.is_file() and re.match(r'PORTFOLIO.*\.(?:md|txt)$',path.name,re.I)):errors.append('Internal document: '+str(path.relative_to(ROOT)))
    if 'projects' not in d:
        for item in d.get('version_files',[]):
            text=(ROOT/item['path']).read_text(encoding='utf-8')
            match=re.search(item['pattern'],text,re.M)
            if not match or match.group(1)!=d['version']:errors.append(item['path']+': application/documentation version mismatch')
        if d['tag'] and not d['tag'].startswith('v'+d['version']):errors.append('Release tag/version mismatch')
    if online:
        headers={'Accept':'application/vnd.github+json','User-Agent':'public-documentation-check'}
        if os.environ.get('GITHUB_TOKEN'):headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
        for p in projects:
            if distribution_errors(p):continue
            release_repo,release_tag=release_target(p)
            if not release_tag:continue
            url='https://api.github.com/repos/popovantondev/'+release_repo+'/releases/tags/'+release_tag
            try:
                r=json.loads(fetch_bytes(urllib.request.Request(url,headers=headers)))
                if r['draft'] or r['prerelease']!=(p['status']=='preview'):errors.append(p['repo']+': incorrect release status')
                actual={a['name']:a for a in r['assets']}
                for n in p['downloads']+p['checksums']:
                    a=next(a for a in p['assets'] if a['name']==n)
                    if n not in actual or actual[n]['size']!=a['size'] or actual[n]['browser_download_url']!=a['url']:errors.append(p['repo']+': release asset mismatch '+n)
            except Exception as exc:errors.append(p['repo']+': release check failed: '+str(exc))
        if 'projects' in d:
            for p in projects:
                url='https://raw.githubusercontent.com/popovantondev/'+p['repo']+'/main/public-release.json'
                try:
                    current=json.loads(fetch_bytes(url))
                    for field in ('version','platform','tag','status','downloads','help_url','feedback_url','description','requirements','release_url','assets'):
                        if current[field]!=p[field]:errors.append(p['repo']+': catalog differs from project metadata: '+field)
                    if current.get('shared_distribution')!=p.get('shared_distribution'):errors.append(p['repo']+': catalog differs from project metadata: shared_distribution')
                except Exception as exc:errors.append(p['repo']+': catalog metadata check failed: '+str(exc))
        if published:
            for p in projects:
                for l in LANGS:
                    url=p['help_url'].format(lang=l)
                    try:
                        body=fetch_bytes(url).decode('utf-8')
                        if '<html' not in body.lower() or f'lang="{l}"' not in body:errors.append(url+': not the intended localized HTML page')
                        if p['version'] not in body:errors.append(url+': published version mismatch')
                    except Exception as exc:errors.append(url+': '+str(exc))
    return errors
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--write',action='store_true');parser.add_argument('--online',action='store_true');parser.add_argument('--published',action='store_true');parser.add_argument('--refresh-catalog',action='store_true');args=parser.parse_args()
    d=json.loads((ROOT/'public-release.json').read_text(encoding='utf-8'))
    if args.refresh_catalog:
        if 'projects' not in d:parser.error('--refresh-catalog applies only to the profile repository')
        refreshed=[]
        for p in d['projects']:
            refreshed.append(json.loads(fetch_bytes('https://raw.githubusercontent.com/popovantondev/'+p['repo']+'/main/public-release.json')))
        d['projects']=refreshed;(ROOT/'public-release.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    files=generated(d)
    if args.write:
        for name,text in files.items():(ROOT/name).write_text(text,encoding='utf-8',newline='\n')
    errors=validate(d,files,args.online,args.published)
    for error in errors:print(error)
    if errors:raise SystemExit(1)
    print(f'Public documentation verified: {len(files)} pages; {len(d.get("projects",[d]))} projects.')
if __name__=='__main__':main()
