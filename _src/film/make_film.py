#!/usr/bin/env python3
"""Megaf Group tanıtım filmi (dikey 720x1280) — sitenin güncel içeriğinden otomatik üretilir.

Kullanım:  python3 _src/film/make_film.py [--force] [dil1,dil2,...]
Sitedeki her dil için media/promo_<dil>.mp4 ve img/poster_<dil>.jpg üretir.
Metinler sitenin sözlüğünden (window.__T), görüntüler media/ klasöründeki bölüm videolarından alınır.
Girdiler değişmediyse o dili atlar (_src/film/hashes.json).
"""
import hashlib, html, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FILM = os.path.join(ROOT, '_src', 'film')
MEDIA = os.path.join(ROOT, 'media')
W, H, FPS = 720, 1280, 30
LANGS = ['en', 'ru', 'uz', 'tr', 'de', 'fr', 'it', 'zh', 'ko', 'ar']
SEG = 5.3  # bölüm sahnesi süresi (sn)

# (bölüm, etiket anahtarı, başlık anahtarı, açıklama anahtarı, video, başlangıç sn)
SCENES = [
    ('production', 'n_prod', 'p_h', 'p_p', 'dowelbar_{L}.mp4', 26.0),
    ('engineering', None, 'eng_h', 'eng_p', 'fabrication.mp4', 9.5),
    ('paving', 'n_pave', 'pv_h', 'pv_p', 'paver.mp4', 1.0),
    ('formpaving', 'n_fpav', 'fp_h', 'fp_p', 'formpaving_{L2}.mp4', 8.0),
    ('sawing', 'n_saw', 'sw_h', 'sw_p', 'saw.mp4', 0.3),
    ('sealing', 'n_seal', 'se_h', 'se_p', 'sealing.mp4', 1.0),
    ('drilling', 'n_drill', 'dr_h', 'dr_p', 'megafdrill.mp4', 3.0),
    ('forms', 'n_forms', 'fm_h', 'fm_p', 'formmachine_{L}.mp4', 13.0),
    ('form450', None, 'f4_h', 'f4_p', 'form450_{L2}.mp4', 2.0),
    ('breaking', 'n_break', 'br_h', 'br_p', 'breaker.mp4', 0.5),
]


def sh(*a):
    subprocess.run(list(a), check=True)


def first_sentence(t, n=150):
    t = (t or '').strip()
    m = re.search(r'(.+?[.!?。！？])(\s|$)', t)
    s = m.group(1) if m else t
    return s if len(s) <= n else s[:n - 1].rsplit(' ', 1)[0] + '…'


def load_dicts():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.route('**/*', lambda r: r.abort() if r.request.resource_type in ('media', 'image', 'font', 'stylesheet') or '/api/' in r.request.url else r.continue_())
        pg.goto('file://' + os.path.join(ROOT, 'en', 'index.html'))
        T = pg.evaluate('window.__T'); b.close()
    return T


CSS = open(os.path.join(FILM, 'fonts.css')).read() + r'''
html,body{margin:0;width:720px;height:1280px;overflow:hidden;background:transparent}
*{box-sizing:border-box}
body{font-family:Manrope,'Noto Sans CJK SC','Noto Sans CJK KR','Noto Sans Arabic','DejaVu Sans',sans-serif;color:#eef2f8}
.bg{position:absolute;inset:0;background:radial-gradient(120% 70% at 50% 0%,#14284a 0%,#0b1628 55%,#070f1c 100%)}
.top{position:absolute;left:52px;right:52px;top:96px}
.tag{display:inline-block;background:#e8892b;color:#fff;font-weight:700;font-size:20px;letter-spacing:.12em;padding:8px 14px 7px;border-radius:4px;text-transform:uppercase}
h2{font-family:Unbounded,Manrope,'Noto Sans CJK SC','Noto Sans CJK KR','Noto Sans Arabic',sans-serif;font-weight:800;font-size:46px;line-height:1.12;margin:22px 0 0;letter-spacing:-.01em}
.win{position:absolute;left:0;right:0;border-top:2px solid rgba(232,137,43,.7);border-bottom:2px solid rgba(232,137,43,.7)}
.bot{position:absolute;left:52px;right:52px;bottom:118px;font-size:26px;line-height:1.42;color:#c9d4e3;max-height:150px;overflow:hidden}
.logo{position:absolute;left:52px;bottom:50px;font-family:Unbounded,sans-serif;font-weight:800;font-size:22px;letter-spacing:.03em}
.logo b{color:#e8892b;font-weight:800}
.page{position:absolute;right:52px;bottom:52px;font-size:18px;color:#7f8fa6;letter-spacing:.08em}
.big{font-family:Unbounded,sans-serif;font-weight:800;font-size:74px;letter-spacing:.02em;line-height:1}
.big b{color:#e8892b;font-weight:800}
.stat{border-top:1px solid rgba(255,255,255,.14);padding:26px 0 24px}
.stat .v{font-family:Unbounded,Manrope,sans-serif;font-weight:800;font-size:56px;color:#e8892b;line-height:1}
.stat .l{font-size:25px;color:#c9d4e3;margin-top:10px;line-height:1.35}
.card{border:1px solid rgba(255,255,255,.14);background:rgba(20,40,74,.55);border-radius:16px;padding:26px 28px;margin-top:22px}
.card h3{font-family:Unbounded,Manrope,'Noto Sans CJK SC','Noto Sans CJK KR','Noto Sans Arabic',sans-serif;font-size:27px;margin:0 0 10px;color:#fff;line-height:1.25}
.card p{margin:0;font-size:22px;line-height:1.45;color:#c9d4e3}
.c{font-size:30px;line-height:1.7}
[dir=rtl] .top,[dir=rtl] .bot{text-align:right}
'''


def page(lang, body):
    d = ' dir="rtl"' if lang == 'ar' else ''
    return f'<!doctype html><html lang="{lang}"{d}><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>'


def esc(s):
    return html.escape(str(s or ''))


def render_pngs(T, lang, out):
    """Her sahne için 720x1280 PNG katman üret. Dönüş: [(tür, dosya, ek bilgi)]"""
    d = T[lang]; e = T['en']
    g = lambda k: d.get(k) or e.get(k) or ''
    scenes = []
    nav = {k: g(k) for k in d if k.startswith('n_')}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': W, 'height': H})
        os.chdir(FILM)

        def shot(name, body, transparent=True):
            fn = os.path.join(out, name + '.png')
            tmp = os.path.join(FILM, '_tmp.html'); open(tmp, 'w', encoding='utf-8').write(page(lang, body))
            pg.goto('file://' + tmp); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(120)
            pg.screenshot(path=fn, omit_background=transparent); os.remove(tmp); return fn

        logo = '<div class="logo">MEGAF <b>GROUP</b></div><div class="page">MEGAFGROUP.COM</div>'
        # 1 giriş: hero video + başlık
        scenes.append(('intro', shot('00_intro', f'<div class="top" style="top:150px"><div class="big">MEGAF<br><b>GROUP</b></div></div>'
                                     f'<div class="bot" style="font-family:Unbounded,Manrope,sans-serif;font-weight:700;color:#fff;font-size:36px;line-height:1.25">{esc(g("h1"))}</div>{logo}'),
                       {'video': 'hero.mp4', 'ss': 0.0, 'dur': 6.0, 'y': 430, 'h': 405}))
        # 2 rakamlar
        st = ''.join(f'<div class="stat"><div class="v">{esc(g(f"s{i}v"))}</div><div class="l">{esc(g(f"s{i}"))}</div></div>' for i in range(1, 5))
        scenes.append(('card', shot('01_stats', f'<div class="bg"></div><div class="top" style="top:150px"><span class="tag">{esc(g("n_about"))}</span><div style="margin-top:30px">{st}</div></div>{logo}', False), {'dur': 5.0}))
        # 3 bölümler
        for i, (sec, tagk, hk, pk, vid, ss) in enumerate(SCENES):
            L2 = 'ru' if lang == 'uz' and ('formpaving' in vid or 'form450' in vid) else lang
            vf = vid.replace('{L}', lang).replace('{L2}', L2)
            if not os.path.exists(os.path.join(MEDIA, vf)):
                vf = vid.replace('{L}', 'en').replace('{L2}', 'en')
            tag = nav.get(tagk, '') if tagk else ''
            tagh = f'<span class="tag">{esc(tag)}</span>' if tag else ''
            scenes.append(('sec', shot(f'{10+i:02d}_{sec}', f'<div class="top">{tagh}<h2>{esc(g(hk))}</h2></div>'
                                       f'<div class="bot">{esc(first_sentence(g(pk), 120))}</div>{logo}'),
                           {'video': vf, 'ss': ss, 'dur': SEG, 'y': 400, 'h': 560}))
        # 4 ekipler
        team = ''.join(f'<div class="card"><h3>{esc(g(h))}</h3><p>{esc(first_sentence(g(pp), 190))}</p></div>' for h, pp in [('sv24_h', 'sv24_p'), ('tech_h', 'tech_p')])
        scenes.append(('card', shot('30_team', f'<div class="bg"></div><div class="top" style="top:150px"><h2>{esc(g("team_h"))}</h2>{team}</div>{logo}', False), {'dur': 6.0}))
        # 5 kapanış
        det = dict((a, b2) for a, b2 in (d.get('det') or e.get('det') or []))
        contact = (f'<div class="c" style="margin-top:44px">+7 701 865 51 01<br>+90 534 397 89 13<br>Megaf.Group@gmail.com<br>'
                   f'<span style="color:#e8892b;font-weight:700">megafgroup.com</span></div>')
        scenes.append(('card', shot('40_outro', f'<div class="bg"></div><div class="top" style="top:260px"><div class="big">MEGAF<br><b>GROUP</b></div>'
                                    f'<h2 style="font-size:38px;margin-top:40px">{esc(g("c_h"))}</h2>{contact}</div>', False), {'dur': 6.0}))
        b.close()
    return scenes


def ff_scene(kind, png, info, out):
    common = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '27', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-an']
    dur = info['dur']; fade = f"fade=t=in:st=0:d=0.35,fade=t=out:st={dur - 0.35}:d=0.35"
    if kind == 'card':
        sh('ffmpeg', '-v', 'error', '-y', '-loop', '1', '-t', str(dur), '-i', png,
           '-vf', f"scale={W}:{H},zoompan=z='1+0.0006*on':d=1:s={W}x{H}:fps={FPS},{fade}", *common, out)
        return
    vid = os.path.join(MEDIA, info['video']); y, bh = info['y'], info['h']
    # video kutuya sığdırılır (genişlik 720 / yükseklik bh), arka plan koyu lacivert
    fc = (f"color=c=0x0b1628:s={W}x{H}:r={FPS}:d={dur}[bg];"
          f"[0:v]trim=start={info['ss']}:duration={dur},setpts=PTS-STARTPTS,fps={FPS},"
          f"scale=w={W}:h={bh}:force_original_aspect_ratio=decrease,setsar=1[v];"
          f"[bg][v]overlay=x=(W-w)/2:y={y}+({bh}-h)/2:shortest=1[b];"
          f"[1:v]format=rgba[t];[b][t]overlay=0:0,{fade},format=yuv420p[o]")
    sh('ffmpeg', '-v', 'error', '-y', '-stream_loop', '-1', '-i', vid, '-loop', '1', '-t', str(dur), '-i', png,
       '-filter_complex', fc, '-map', '[o]', '-t', str(dur), *common, out)


def build(lang, T):
    tmp = tempfile.mkdtemp(prefix=f'film_{lang}_')
    scenes = render_pngs(T, lang, tmp)
    parts = []
    for i, (kind, png, info) in enumerate(scenes):
        o = os.path.join(tmp, f'p{i:02d}.mp4'); ff_scene(kind, png, info, o); parts.append(o)
    lst = os.path.join(tmp, 'list.txt'); open(lst, 'w').write(''.join(f"file '{x}'\n" for x in parts))
    total = sum(s[2]['dur'] for s in scenes)
    out = os.path.join(MEDIA, f'promo_{lang}.mp4')
    music = os.path.join(MEDIA, 'music.mp3')
    sh('ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-stream_loop', '-1', '-i', music,
       '-filter_complex', f"[1:a]atrim=0:{total},afade=t=in:st=0:d=1,afade=t=out:st={total - 2.5}:d=2.5,volume=0.85[a]",
       '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-t', str(total), '-movflags', '+faststart', out)
    # kapak: bölümlerden birinin karesi
    sh('ffmpeg', '-v', 'error', '-y', '-ss', '14', '-i', out, '-frames:v', '1', '-q:v', '4', os.path.join(ROOT, 'img', f'poster_{lang}.jpg'))
    shutil.rmtree(tmp)
    return total


def input_hash(T, lang):
    h = hashlib.sha256()
    h.update(open(__file__, 'rb').read())
    h.update(json.dumps(T.get(lang), sort_keys=True, ensure_ascii=False).encode())
    for f in sorted(os.listdir(MEDIA)):
        if f.endswith('.mp4') and not f.startswith('promo_') and (('_' not in f) or f.rsplit('_', 1)[1] in (f'{lang}.mp4', 'ru.mp4', 'en.mp4')):
            st = os.stat(os.path.join(MEDIA, f)); h.update(f'{f}:{st.st_size}'.encode())
    return h.hexdigest()


def main():
    force = '--force' in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    langs = args[0].split(',') if args else LANGS
    T = load_dicts()
    hp = os.path.join(FILM, 'hashes.json')
    hashes = json.load(open(hp)) if os.path.exists(hp) else {}
    changed = []
    for l in langs:
        hv = input_hash(T, l)
        if not force and hashes.get(l) == hv and os.path.exists(os.path.join(MEDIA, f'promo_{l}.mp4')):
            print(l, 'değişmedi'); continue
        d = build(l, T); hashes[l] = hv; changed.append(l)
        print(l, f'{d:.1f} sn', flush=True)
        json.dump(hashes, open(hp, 'w'), indent=1)
    print('güncellenen:', ','.join(changed) or '-')


if __name__ == '__main__':
    main()
