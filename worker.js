// Megaf Group site Worker: statik siteyi sunar, ziyaretçi bildirimlerini Telegram'a gönderir.
// Gizli değişken (Cloudflare panelinden): TG_TOKEN (GT_TOKEN adı da kabul edilir)
const CHAT_DEFAULT = '8271412032';
const BOT_RE = /bot|crawl|spider|slurp|facebookexternalhit|preview|headless|lighthouse|python|curl|wget|monitor|uptime|indexer|scanner|scrap|fetch|claude|anthropic|gpt|openai|perplexity|bytespider|petalbot|inspectiontool|pagespeed|gtmetrix|pingdom|phantom|selenium|puppeteer|playwright|nexus 5x build\/mmb29p/i;
// Sunucu/bulut ağları: gerçek ziyaretçi buradan gelmez, gelenler tarayıcı botları ve güvenlik tarayıcılarıdır.
const DC_ASN = new Set([8075, 8068, 15169, 396982, 19527, 16509, 14618, 32934, 63293, 16276, 24940, 213230, 14061, 63949, 20473, 31898, 45102, 37963, 132203, 54113, 13335, 209, 51167, 12876, 9009, 60068, 212238, 62240, 40021, 36352, 55286, 53667, 46606, 26496, 398324, 14956, 136907, 45090, 23724]);
const DC_ORG = /amazon|google llc|microsoft|azure|meta platforms|facebook|ovh|hetzner|digitalocean|linode|akamai|vultr|choopa|oracle|alibaba|tencent|huawei cloud|palo alto|contabo|scaleway|leaseweb|m247|datacamp|cloudflare|fastly|zscaler|ionos|hostinger|hosting|data ?cent|colocation|servers?\b|\bvps\b|cloud/i;

// Bot / otomatik ziyaret mi? (Telegram'a hiç bildirim gitmez)
function isBot(request) {
  const ua = request.headers.get('user-agent') || '';
  const cf = request.cf || {};
  if (!ua || BOT_RE.test(ua)) return 'ua';
  if (cf.verifiedBotCategory) return 'verified-bot';           // Cloudflare'in tanıdığı botlar (Google, Bing, Meta önizleme...)
  const bm = cf.botManagement || {};
  if (bm.verifiedBot || (typeof bm.score === 'number' && bm.score > 0 && bm.score < 30)) return 'bot-score';
  if (DC_ASN.has(+cf.asn) || DC_ORG.test(cf.asOrganization || '')) return 'datacenter';
  // Masaüstü Chrome/Edge kimliği olup tarayıcı ipuçlarını (sec-ch-ua) göndermeyen istek: sahte/otomatik tarayıcı
  if (/Chrome\/\d/.test(ua) && !/Android|Mobile|iPhone|iPad|CriOS|SamsungBrowser|Telegram|Instagram|FBAN|FBAV/.test(ua) && !request.headers.get('sec-ch-ua')) return 'no-client-hints';
  return '';
}
const FLAG = c => c && c.length === 2 ? String.fromCodePoint(...[...c.toUpperCase()].map(x => 127397 + x.charCodeAt(0))) : '🌍';
const esc = s => String(s ?? '').replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
const clip = (s, n) => String(s ?? '').slice(0, n);

function device(ua) {
  let os = /Windows NT 10/.test(ua) ? 'Windows 10/11' : /Windows/.test(ua) ? 'Windows'
    : /iPhone/.test(ua) ? 'iPhone (iOS ' + ((ua.match(/OS (\d+)_/) || [])[1] || '?') + ')'
    : /iPad/.test(ua) ? 'iPad' : /Android/.test(ua) ? 'Android ' + ((ua.match(/Android ([\d.]+)/) || [])[1] || '')
    : /Mac OS X/.test(ua) ? 'Mac' : /Linux/.test(ua) ? 'Linux' : 'Bilinmiyor';
  const model = (ua.match(/Android [\d.]+; ([^;)]+?)(?: Build|\))/) || [])[1];
  if (model && !/^K$/.test(model)) os += ' · ' + model.trim();
  const br = /YaBrowser/.test(ua) ? 'Yandex' : /Edg\//.test(ua) ? 'Edge' : /OPR\//.test(ua) ? 'Opera'
    : /SamsungBrowser/.test(ua) ? 'Samsung' : /Chrome\//.test(ua) ? 'Chrome' : /Firefox\//.test(ua) ? 'Firefox'
    : /Safari\//.test(ua) ? 'Safari' : 'Diğer';
  const kind = /iPad|Tablet/i.test(ua) ? 'Tablet' : /Mobi|Android|iPhone/i.test(ua) ? 'Telefon' : 'Bilgisayar';
  const inApp = /Instagram/.test(ua) ? ' (Instagram içinden)' : /FBAN|FBAV/.test(ua) ? ' (Facebook içinden)'
    : /Telegram/.test(ua) ? ' (Telegram içinden)' : /WhatsApp/.test(ua) ? ' (WhatsApp içinden)' : '';
  return { kind, os, br: br + inApp };
}

function source(ref, utm) {
  if (utm) return 'Reklam/kampanya: ' + utm;
  if (!ref) return 'Doğrudan giriş (adresi yazdı ya da kayıtlı linkten)';
  try {
    const u = new URL(ref), h = u.hostname.replace(/^www\./, '');
    if (/megafgroup/.test(h)) return 'Site içi';
    const name = /google\./.test(h) ? 'Google' : /yandex\./.test(h) ? 'Yandex' : /bing\./.test(h) ? 'Bing'
      : /instagram/.test(h) ? 'Instagram' : /facebook|fb\.com/.test(h) ? 'Facebook' : /t\.me|telegram/.test(h) ? 'Telegram'
      : /whatsapp/.test(h) ? 'WhatsApp' : /linkedin/.test(h) ? 'LinkedIn' : /youtube/.test(h) ? 'YouTube' : h;
    const q = u.searchParams.get('q') || u.searchParams.get('text');
    return name + (q ? ` — aradığı: "${clip(q, 80)}"` : '');
  } catch (e) { return clip(ref, 80); }
}

async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/${method}`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ chat_id: env.TG_CHAT, parse_mode: 'HTML', disable_web_page_preview: true, ...body }),
  });
  try { return await r.json(); } catch (e) { return {}; }
}

const fmtDur = s => s < 60 ? `${s} sn` : `${Math.floor(s / 60)} dk ${s % 60} sn`;
const nowStr = () => new Date().toLocaleString('tr-TR', { timeZone: 'Asia/Almaty', dateStyle: 'short', timeStyle: 'short' });

// Ziyaret özeti metnini üretir ('end' olayı ve otomatik zaman aşımı aynı metni kullanır).
const MIN_SECONDS = 20; // bu süreden kısa ziyaretler için hiç mesaj gönderilmez

function visitDuration(rec) {
  const snap = rec.snap || {};
  if (snap.dur) return +snap.dur;
  return Math.max(0, Math.round(((rec.lastSeen || 0) - (rec.started || 0)) / 1000));
}

// Tek, birleşik ziyaret mesajı: nereden geldiği, girdiği sayfa, gezdiği bölümler, süre.
function fullMessage(id, rec, autoClosed) {
  const dur = visitDuration(rec);
  const v = rec.visits || {};
  const lines = [
    `📊 <b>megafgroup.com — ziyaret</b> ${id}${autoClosed ? ' <i>(otomatik kapandı)</i>' : ''}`,
    `📍 ${FLAG(rec.flag)} ${esc(rec.place || 'bilinmiyor')}${rec.postal ? ' (' + esc(rec.postal) + ')' : ''}${rec.map || ''}`,
    `↪️ Geldiği yer: ${esc(rec.src || 'doğrudan')}`,
    `📄 Açtığı sayfa: ${esc(clip(rec.path || '', 60))}`,
    v.n > 1 ? `🔁 ${v.n}. ziyareti (ilk: ${esc(new Date(v.first).toLocaleDateString('tr-TR', { timeZone: 'Asia/Almaty' }))})` : '🆕 İlk ziyareti',
    `⏱ Kaldığı süre: ${fmtDur(dur)}`,
    ...(rec.contacts || []).map(c => `☎️ İletişim: ${esc(c.what)}${c.msg ? ' — <i>' + esc(clip(c.msg, 200)) + '</i>' : ''}`),
    `🕒 ${nowStr()}`,
  ];
  return lines.join('\n');
}

// Süre eşiğini geçtiyse tek mesajı gönderir.
async function finishVisit(env, id, rec, autoClosed) {
  if (visitDuration(rec) >= MIN_SECONDS) {
    await tg(env, 'sendMessage', { text: fullMessage(id, rec, autoClosed) });
  }
}

const VKEY = vid => 'v:' + clip(vid, 8);
// Açık ziyaretler KV'de 30 dk TTL ile tutulur; nabız gelmeyince cron kapatır.
async function kvPut(env, vid, obj) { if (env.VISITS) try { await env.VISITS.put(VKEY(vid), JSON.stringify(obj), { expirationTtl: 1800 }); } catch (e) {} }
async function kvGet(env, vid) { if (!env.VISITS) return null; try { const r = await env.VISITS.get(VKEY(vid)); return r ? JSON.parse(r) : null; } catch (e) { return null; } }
async function kvDel(env, vid) { if (env.VISITS) try { await env.VISITS.delete(VKEY(vid)); } catch (e) {} }

async function visit(request, env) {
  const ua = request.headers.get('user-agent') || '';
  const origin = request.headers.get('origin') || '';
  const bot = isBot(request);
  if (bot) { console.log('visit skip: ' + bot); return { skip: 'bot' }; }
  try { if (origin && !/megafgroup\.(com|pages\.dev|workers\.dev)$|megafgroup/.test(new URL(origin).hostname)) return { skip: 'origin' }; } catch (e) {}
  let d = {};
  try { d = await request.json(); } catch (e) { return { skip: 'body' }; }
  const cf = request.cf || {};
  const id = `#${clip(d.vid, 8)}`;

  // Girişte MESAJ YOK: ziyaretçinin tüm bilgisi KV'de tutulur, çıkışta tek mesaj gider.
  if (d.type === 'start') {
    const place = [cf.city, cf.region, cf.country].filter(Boolean).join(', ') || 'bilinmiyor';
    const map = cf.latitude && cf.longitude ? ` · <a href="https://maps.google.com/?q=${cf.latitude},${cf.longitude}">harita</a>` : '';
    await kvPut(env, d.vid, {
      started: Date.now(), lastSeen: Date.now(),
      place, flag: cf.country || '', postal: cf.postalCode || '', map,
      src: source(d.ref, d.utm), path: d.path || '', visits: d.visits || {},
      snap: {}, contacts: [],
    });
    return {};
  }

  if (d.type === 'ping') {
    const s = await kvGet(env, d.vid);
    if (s) { s.lastSeen = Date.now(); s.snap = { dur: d.dur, secs: d.secs, events: d.events, depth: d.depth }; await kvPut(env, d.vid, s); }
    return {};
  }

  if (d.type === 'click') {
    const s = await kvGet(env, d.vid);
    if (s) { (s.contacts = s.contacts || []).push({ what: d.what, msg: d.msg || '' }); s.lastSeen = Date.now(); await kvPut(env, d.vid, s); }
    return {};
  }

  if (d.type === 'end') {
    const s = await kvGet(env, d.vid);
    await kvDel(env, d.vid);
    if (s) { s.snap = { dur: d.dur, secs: d.secs, events: d.events, depth: d.depth }; s.lastSeen = Date.now(); await finishVisit(env, id, s, false); }
    return {};
  }
  return {};
}

// Cron: nabzı kesilen (90 sn sesini çıkarmayan) ziyaretleri kapatıp özet gönderir.
async function sweep(env) {
  if (!env.VISITS || !env.TG_TOKEN) return;
  const now = Date.now();
  let cursor;
  do {
    const list = await env.VISITS.list({ prefix: 'v:', cursor });
    cursor = list.list_complete ? null : list.cursor;
    for (const k of list.keys) {
      const raw = await env.VISITS.get(k.name);
      if (!raw) continue;
      let s; try { s = JSON.parse(raw); } catch (e) { await env.VISITS.delete(k.name); continue; }
      if (now - (s.lastSeen || 0) > 150000) {
        await finishVisit(env, '#' + k.name.slice(2), s, true);
        await env.VISITS.delete(k.name);
      }
    }
  } while (cursor);
}

async function tgSetup(env) {
  const h = { 'content-type': 'text/plain; charset=utf-8' };
  if (!env.TG_TOKEN) return new Response('TG_TOKEN henüz eklenmemiş.', { headers: h });
  if (env.TG_CHAT) return new Response('Kurulum tamam.', { headers: h });
  return new Response('Sohbet numarası eksik.', { headers: h });
}

// === Derin kesim işaretleme aracı (saha + canlı izleme) ===
// Her plan için sahip (silme/temizleme yetkili) anahtarı. Saha linki anahtarsız.
const KESIM_OWNERS = { arazi1: 'uSARFGwMPkFT' };
const jsonRes = (o, status = 200) => new Response(JSON.stringify(o), {
  status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' },
});

async function kesim(request, env, url) {
  if (!env.VISITS) return jsonRes({ error: 'kv-missing' }, 500);
  const plan = (url.searchParams.get('p') || '').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 40);
  if (!plan) return jsonRes({ error: 'no-plan' }, 400);
  const key = 'kesim:' + plan;

  if (request.method === 'GET') {
    const raw = await env.VISITS.get(key);
    const data = raw ? JSON.parse(raw) : { segs: [], v: 0 };
    return jsonRes(data);
  }
  if (request.method !== 'POST') return jsonRes({ error: 'method' }, 405);

  let body;
  try { body = await request.json(); } catch (e) { return jsonRes({ error: 'bad-json' }, 400); }
  const op = body.op;
  const owner = KESIM_OWNERS[plan];
  const isOwner = owner && body.token === owner;

  const raw = await env.VISITS.get(key);
  const data = raw ? JSON.parse(raw) : { segs: [], v: 0 };

  if (op === 'add') {
    const s = body.seg || {};
    const nums = ['x1', 'y1', 'x2', 'y2'].map(k => +s[k]);
    if (nums.some(n => !isFinite(n))) return jsonRes({ error: 'bad-seg' }, 400);
    const seg = {
      id: String(s.id || Date.now() + '-' + Math.random().toString(36).slice(2, 7)).slice(0, 40),
      x1: nums[0], y1: nums[1], x2: nums[2], y2: nums[3],
      by: String(s.by || '').slice(0, 40), t: Date.now(),
    };
    if (data.segs.length >= 5000) return jsonRes({ error: 'full' }, 400);
    if (!data.segs.some(x => x.id === seg.id)) data.segs.push(seg);
  } else if (op === 'del') {
    const id = String(body.id || '');
    const idx = data.segs.findIndex(x => x.id === id);
    if (idx < 0) return jsonRes({ error: 'not-found' }, 404);
    // Tek çizgi silme herkese açık (işçi eski/yanlış çizgileri de silebilsin).
    // Toplu "Temizle" ise aşağıda yalnız sahibe açık.
    data.segs.splice(idx, 1);
  } else if (op === 'clear') {
    if (!isOwner) return jsonRes({ error: 'forbidden' }, 403);
    data.segs = [];
  } else {
    return jsonRes({ error: 'bad-op' }, 400);
  }
  data.v = (data.v || 0) + 1;
  await env.VISITS.put(key, JSON.stringify(data));
  return jsonRes(data);
}

function kesimManifest(url) {
  const p = (url.searchParams.get('p') || 'arazi1').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 40);
  const r = url.searchParams.get('r') === 'boss' ? 'boss' : 'saha';
  const t = (url.searchParams.get('t') || '').replace(/[^a-zA-Z0-9_\-]/g, '').slice(0, 40);
  const qs = new URLSearchParams({ p });
  if (r === 'boss') { qs.set('r', 'boss'); if (t) qs.set('t', t); }
  const name = r === 'boss' ? 'Derin Kesim — İzleme' : 'Derin Kesim — Saha';
  const short = r === 'boss' ? 'Kesim İzle' : 'Kesim Saha';
  const manifest = {
    id: '/kesim/#' + r,
    name, short_name: short,
    start_url: '/kesim/?' + qs.toString(),
    scope: '/kesim/',
    display: 'standalone',
    orientation: 'any',
    background_color: '#0f1115',
    theme_color: '#171a21',
    icons: [
      { src: '/kesim/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/kesim/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
    ],
  };
  return new Response(JSON.stringify(manifest), {
    headers: { 'content-type': 'application/manifest+json', 'cache-control': 'no-store' },
  });
}

function normEnv(env0) {
  return Object.assign({}, env0, {
    TG_TOKEN: env0.TG_TOKEN || env0.GT_TOKEN,
    TG_CHAT: env0.TG_CHAT || env0.GT_CHAT || CHAT_DEFAULT,
  });
}

async function contact(request, env) {
  const J = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
  if (request.method !== 'POST') return J({ ok: false }, 405);
  let d; try { d = await request.json(); } catch (e) { return J({ ok: false }, 400); }
  if (d.site) return J({ ok: true }); // bot tuzağı
  const f = k => clip(String(d[k] ?? '').trim(), k === 'msg' ? 2000 : 120);
  const name = f('name'), surname = f('surname'), email = f('email'), phone = f('phone'), msg = f('msg');
  if (!name || !surname || !msg || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || phone.replace(/\D/g, '').length < 5) return J({ ok: false }, 400);
  if (!env.TG_TOKEN) return J({ ok: false }, 503);
  const cf = request.cf || {};
  const loc = [cf.city, cf.country].filter(Boolean).join(', ');
  const tel = phone.replace(/[^\d+]/g, '');
  const text = `📩 <b>YENİ İLETİŞİM TALEBİ</b> — megafgroup.com\n\n` +
    `👤 <b>${esc(name)} ${esc(surname)}</b>\n` +
    `📧 ${esc(email)}\n` +
    `📞 <a href="tel:${esc(tel)}">${esc(phone)}</a>\n\n` +
    `💬 <b>Ne için:</b>\n${esc(msg)}\n\n` +
    `🌐 Dil: ${esc(clip(d.lang, 5).toUpperCase())}${loc ? ' · ' + FLAG(cf.country) + ' ' + esc(loc) : ''}`;
  const r = await tg(env, 'sendMessage', { text });
  return J({ ok: !!r.ok }, r.ok ? 200 : 502);
}

export default {
  async scheduled(event, env0, ctx) {
    ctx.waitUntil(sweep(normEnv(env0)));
  },
  async fetch(request, env0, ctx) {
    const env = normEnv(env0);
    const url = new URL(request.url);
    if (url.pathname === '/api/visit') {
      if (request.method !== 'POST') return new Response('ok');
      if (!env.TG_TOKEN) return new Response('{}', { headers: { 'content-type': 'application/json' } });
      // 'end' sendBeacon ile gelir, cevabı beklenmez; diğerlerinde mesaj numarası geri döner
      const p = visit(request, env).catch(() => ({}));
      const out = await p;
      return new Response(JSON.stringify(out || {}), { headers: { 'content-type': 'application/json' } });
    }
    if (url.pathname === '/api/geo') {
      const cf = request.cf || {};
      return new Response(JSON.stringify({ city: cf.city || '', country: cf.country || '' }),
        { headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
    }
    if (url.pathname === '/api/contact') return contact(request, env);
    if (url.pathname === '/api/tg-setup') return tgSetup(env);
    if (url.pathname === '/api/kesim') return kesim(request, env, url);
    if (url.pathname === '/api/kesim-manifest') return kesimManifest(url);
    return env.ASSETS.fetch(request);
  },
};
