"""Build one static page per language from _src/template.html.

Run from the repository root:  python3 _src/build.py
Needs Python Playwright with Chromium. Edit only _src/template.html, then rebuild.
Writes: /index.html (root, redirects visitors to their language), /<lang>/index.html,
sitemap.xml and robots.txt.
"""
import json, os, re, tempfile, html
from playwright.sync_api import sync_playwright

SITE = 'https://megafgroup.com'
LANGS = ['en', 'ru', 'uz', 'tr', 'de', 'fr', 'it', 'zh', 'ko', 'ar']
OG_LOCALE = {'en': 'en_US', 'ru': 'ru_RU', 'tr': 'tr_TR', 'de': 'de_DE', 'fr': 'fr_FR',
             'it': 'it_IT', 'zh': 'zh_CN', 'ko': 'ko_KR', 'ar': 'ar_QA', 'uz': 'uz_UZ'}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, '_src', 'template.html'), encoding='utf-8').read()

# Specific capabilities / machines, in English, so search engines associate the
# site with these exact terms (added to structured data on every language page).
CAPABILITIES = [
    "Concrete pavement subcontractor",
    "Airport runway and apron concrete works",
    "Concrete road construction and repair",
    "Dowel bar drilling (Megaf Drill)",
    "Dowel bar and tie bar installation",
    "Robotic dowel bar production",
    "Concrete joint sawing",
    "Deep concrete cutting",
    "Two-component joint sealing",
    "Old concrete breaking and slab removal",
    "Slipform and fixed-form concrete paving",
    "Diamond saw blade manufacturing",
    "Concrete side formwork manufacturing (L-450)",
    "On-site production of concrete pavement materials",
]


# Search-engine title and description per language (short, with the words clients search for).
SEO = {
    'en': ('Airport Runway & Concrete Road Contractor, Kazakhstan | Megaf Group',
           'Airport runway, apron and concrete road works: paving, joint sawing and sealing, dowel bars, concrete breaking. Own machines. Kazakhstan, Uzbekistan, Qatar.'),
    'ru': ('Бетонные работы на аэродромах и дорогах, Казахстан | Megaf Group',
           'Бетонные покрытия ВПП, перронов и дорог: нарезка и герметизация швов, дюбели, демонтаж бетона. Своя техника и бригады. Казахстан, Узбекистан, Катар.'),
    'uz': ('Aerodrom va beton yoʻl qurilishi, Qozogʻiston | Megaf Group',
           'Uchish-qoʻnish yoʻlaklari, perronlar va beton yoʻllar: choklarni kesish va germetiklash, dyubellar, beton buzish. Oʻz texnikamiz. Qozogʻiston, Oʻzbekiston, Qatar.'),
    'tr': ('Havalimanı Pisti ve Beton Yol Yüklenicisi, Kazakistan | Megaf Group',
           'Havalimanı pisti, apron ve beton yol işleri: derz kesimi ve dolgusu, dowel bar, beton kırma. Kendi makinelerimiz ve ekiplerimiz. Kazakistan, Özbekistan, Katar.'),
    'de': ('Flughafen- und Betonstraßenbau, Kasachstan | Megaf Group',
           'Betondecken für Start- und Landebahnen, Vorfelder und Straßen: Fugenschneiden, Fugenverguss, Dübel, Betonabbruch. Eigene Maschinen. Kasachstan, Usbekistan, Katar.'),
    'fr': ('Pistes d’aéroport et routes en béton, Kazakhstan | Megaf Group',
           'Chaussées béton pour pistes, aires de trafic et routes : sciage et scellement des joints, goujons, démolition. Machines propres. Kazakhstan, Ouzbékistan, Qatar.'),
    'it': ('Piste aeroportuali e strade in calcestruzzo, Kazakistan | Megaf Group',
           'Pavimentazioni in calcestruzzo per piste, piazzali e strade: taglio e sigillatura giunti, barrotti, demolizione. Macchine proprie. Kazakistan, Uzbekistan, Qatar.'),
    'zh': ('哈萨克斯坦机场跑道与混凝土道路施工 | Megaf Group',
           '机场跑道、停机坪和混凝土道路施工：切缝与灌缝、传力杆、旧混凝土破除。自有设备和施工队伍。服务哈萨克斯坦、乌兹别克斯坦、卡塔尔。'),
    'ko': ('카자흐스탄 공항 활주로·콘크리트 도로 시공 | Megaf Group',
           '공항 활주로, 계류장, 콘크리트 도로 시공: 줄눈 절단 및 실링, 다웰바, 기존 콘크리트 파쇄. 자체 장비와 시공팀. 카자흐스탄, 우즈베키스탄, 카타르.'),
    'ar': ('مقاول مدارج المطارات والطرق الخرسانية في كازاخستان | Megaf Group',
           'رصف خرساني لمدارج المطارات والساحات والطرق: قطع الفواصل وعزلها، قضبان التوصيل، تكسير الخرسانة القديمة. معداتنا وفرقنا الخاصة. كازاخستان، أوزبكستان، قطر.'),
}


def head_tags(lang, d, canonical_path):
    title, desc = SEO[lang]
    url = SITE + canonical_path
    t = [f'<title>{html.escape(title)}</title>',
         f'<meta name="description" content="{html.escape(desc)}">',
         f'<link rel="canonical" href="{url}">']
    for l in LANGS:
        t.append(f'<link rel="alternate" hreflang="{l}" href="{SITE}/{l}/">')
    t.append(f'<link rel="alternate" hreflang="x-default" href="{SITE}/">')
    t += [f'<meta property="og:type" content="website">',
          f'<meta property="og:site_name" content="Megaf Group">',
          f'<meta property="og:title" content="{html.escape(title)}">',
          f'<meta property="og:description" content="{html.escape(desc)}">',
          f'<meta property="og:url" content="{url}">',
          f'<meta property="og:image" content="{SITE}/img/hero.jpg">',
          f'<meta property="og:locale" content="{OG_LOCALE[lang]}">',
          '<meta name="twitter:card" content="summary_large_image">']
    org = {
        "@context": "https://schema.org", "@type": "GeneralContractor",
        "name": "Megaf Group", "legalName": "ТОО «Megaf Group»", "url": SITE + "/",
        "image": SITE + "/img/hero.jpg", "logo": SITE + "/img/logo.jpg",
        "description": d['hsub'], "email": "Megaf.Group@gmail.com",
        "address": {"@type": "PostalAddress", "addressLocality": "Shymkent", "addressCountry": "KZ"},
        "areaServed": ["Kazakhstan", "Uzbekistan", "Central Asia", "Middle East", "Qatar", "Worldwide"],
        "knowsAbout": [x[1] for x in d['svc']] + CAPABILITIES,
        "makesOffer": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": c}} for c in CAPABILITIES],
        "inLanguage": lang,
    }
    catalog = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Megaf Group — concrete pavement services and machines",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1,
             "item": {"@type": "Service", "name": c, "provider": {"@type": "GeneralContractor", "name": "Megaf Group"},
                      "areaServed": "Worldwide", "serviceType": "Concrete pavement subcontracting"}}
            for i, c in enumerate(CAPABILITIES)]
    }
    t.append('<script type="application/ld+json">' + json.dumps(org, ensure_ascii=False) + '</script>')
    t.append('<script type="application/ld+json">' + json.dumps(catalog, ensure_ascii=False) + '</script>')
    return '\n'.join(t)


def main():
    pages = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang in LANGS:
            src = TPL.replace('<html lang="en">', f'<html lang="en" data-page="{lang}">', 1)
            with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False, encoding='utf-8') as f:
                f.write(src); tmp = f.name
            pg = b.new_page(viewport={'width': 1280, 'height': 900})
            errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto('file://' + tmp); pg.wait_for_timeout(600)
            if errs: raise SystemExit(f'{lang}: {errs}')
            d = pg.evaluate("(l)=>window.__T[l]", lang)
            out = pg.evaluate("'<!DOCTYPE html>\\n'+document.documentElement.outerHTML")
            pg.close(); os.unlink(tmp)
            pages[lang] = (out, d)
        b.close()
    for lang, (out, d) in pages.items():
        out = re.sub(r'<title>.*?</title>', lambda m: head_tags(lang, d, f'/{lang}/'), out, count=1, flags=re.S)
        os.makedirs(os.path.join(ROOT, lang), exist_ok=True)
        open(os.path.join(ROOT, lang, 'index.html'), 'w', encoding='utf-8').write(out)
    # root: English content for crawlers, visitors are sent to their language page by the script
    out, d = pages['en']
    out = out.replace(' data-page="en"', '', 1)
    out = re.sub(r'<title>.*?</title>', lambda m: head_tags('en', d, '/en/'), out, count=1, flags=re.S)
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(out)
    # sitemap with language alternates
    alts = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{SITE}/{l}/"/>' for l in LANGS)
    urls = ''.join(f'<url><loc>{SITE}/{l}/</loc>{alts}<xhtml:link rel="alternate" hreflang="x-default" href="{SITE}/"/></url>\n' for l in LANGS)
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + urls + '</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nDisallow: /_src/\n\nSitemap: {SITE}/sitemap.xml\n')
    print('built', ', '.join(LANGS))


if __name__ == '__main__':
    main()
