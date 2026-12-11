#!/usr/bin/env python3
"""Build cards.json for the Master Sets app.

Card list, numbers, rarity, Pokédex numbers, pictures: PokemonTCG/pokemon-tcg-data (GitHub).
Printings (normal / holo / reverse / Poké Ball / 1st Edition ...): tcgdex/cards-database (GitHub).
Pokémon names for Pokédex lists: PokeAPI/pokeapi species names.

usage: build_data.py PTCG_DIR TCGDEX_DIR POKEAPI_DIR OUT_JSON
"""
import csv, glob, json, os, re, sys, unicodedata
from collections import Counter

PT, DX, PA, OUT = sys.argv[1:5]

def clean(s):
    s = unicodedata.normalize('NFD', re.sub(r'[\u2010-\u2015&]', ' ', str(s))).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

def numkey(n):
    n = str(n).strip().upper()
    m = re.match(r'^([A-Z]*)0*(\d+)([A-Z]*)$', n)
    return f'{m.group(1)}{int(m.group(2))}{m.group(3)}' if m else n

def put(c, i, v):
    defaults = {6: [], 7: [], 8: [], 9: '', 10: '', 11: 0, 12: {}, 13: ''}
    while len(c) <= i: c.append(defaults.get(len(c), ''))
    c[i] = v

# ---------------- set categories (lists choose which kinds to include) ----------------
def classify(name, sid=''):
    n = name.lower()
    if 'world championship' in n: return 'wcd'
    if re.search(r'prize pack|league|professor program|player placement|holiday calendar|countdown calendar|championship', n): return 'stamp'
    if re.search(r'trainer kit|my first battle|battle academy|trading card game classic|tcg classic|deck exclusive|deck kit|first partner|starter|theme deck|battle stadium|trainer kit', n): return 'kit'
    if re.search(r"mcdonald|burger king|kids wb|miscellaneous|blister|alternate art|pikachu world|best of|southeast asia|e-reader sample|futsal|trick or trade|ash vs|poké card creator|poke card creator", n): return 'misc'
    if 'promo' in n or re.search(r'(^|-)p$', sid.lower()) or re.search(r'pop series', n): return 'promo'
    if re.search(r'energ', n): return 'energy'
    return 'main'

# ---------------- Japanese, Thai, Indonesian, Korean cards (TCGdex data-asia) ----------------
ASIA_LANGS = {'ja': 'Japanese', 'th': 'Thai', 'id': 'Indonesian', 'ko': 'Korean', 'zh-tw': 'Chinese (Trad.)', 'zh-cn': 'Chinese (Simp.)'}
SERIE_EN = {'SV': 'Scarlet & Violet', 'S': 'Sword & Shield', 'SM': 'Sun & Moon', 'XY': 'XY', 'XYb': 'XY', 'BW': 'Black & White', 'DP': 'Diamond & Pearl',
            'DPt': 'Platinum', 'L': 'LEGEND', 'ADV': 'ADV', 'PCG': 'PCG', 'e': 'e-Card', 'neo': 'neo', 'VS': 'VS', 'web': 'web', 'PMCG': 'Original series',
            'M': 'Mega Evolution', 'Miscellaneous': 'Miscellaneous'}
JA_PREFIX = [('ロケット団の', "Team Rocket's "), ('ヒスイ', 'Hisuian '), ('アローラ', 'Alolan '), ('ガラル', 'Galarian '), ('パルデア', 'Paldean '),
             ('メガ', 'Mega '), ('ダーク', 'Dark '), ('ライト', 'Light '), ('かがやく', 'Radiant '), ('ひかる', 'Shining '),
             ('カツラの', "Blaine's "), ('ヒビキの', "Ethan's "), ('シロナの', "Cynthia's "), ('Nの', "N's "), ('リーリエの', "Lillie's "),
             ('マリィの', "Marnie's "), ('ナンジャモの', "Iono's "), ('ホップの', "Hop's "), ('エリカの', "Erika's "), ('タケシの', "Brock's "),
             ('カスミの', "Misty's "), ('マチスの', "Lt. Surge's "), ('ナツメの', "Sabrina's "), ('キョウの', "Koga's "), ('サカキの', "Giovanni's "),
             ('スティーブンの', "Steven's "), ('アセロラの', "Acerola's "), ('ボタンの', "Penny's "), ('ペパーの', "Arven's "), ('ネモの', "Nemona's "),
             ('ダイゴの', "Steven's "), ('グラジオの', "Gladion's "), ('ククイの', "Kukui's "), ('アカギの', "Cyrus's "), ('フラダリの', "Lysandre's "),
             ('トレーナーの', "Trainer's "), ('アオキの', "Larry's "), ('ブラック', 'Black '), ('ホワイト', 'White '), ('アカツキ', 'Bloodmoon '), ('ゲンガーの', ''), ('ハルトの', ''), ('ダンデの', "Leon's "), ('キバナの', "Raihan's "), ('ルリナの', "Nessa's "), ('ナンジャモ', 'Iono'), ('リップの', "Tulip's "), ('ポピーの', "Poppy's "), ('ライムの', "Ryme's "), ('グルーシャの', "Grusha's "), ('みんなの', "Everyone's "), ('わるい', 'Dark '), ('いいひとの', ''), ('R団の', "Team Rocket's ")]
def name_dict(src, key='name'):
    m = re.search(r'\n\t' + key + r':\s*\{(.*?)\n\t\}', src, re.S)
    if not m: return {}
    out = {}
    for k, v1, v2 in re.findall(r'''\n\t\t'?([\w-]+)'?:\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')''', m.group(1)):
        out[k] = (v1 if v1 else v2).replace("\\'", "'")
    return out
def add_asia(sets, cards, stats, species_ja, dex_en):
    root = os.path.join(DX, 'data-asia')
    if not os.path.isdir(root): print('no data-asia folder, skipped Asian cards'); return
    ja_names = sorted(species_ja.items(), key=lambda kv: -len(kv[0]))
    forms = [('ヒート', 'Heat '), ('ウォッシュ', 'Wash '), ('フロスト', 'Frost '), ('スピン', 'Fan '), ('カット', 'Mow '),
             ('みどりのめん', 'Teal Mask '), ('いどのめん', 'Wellspring Mask '), ('かまどのめん', 'Hearthflame Mask '), ('いしずえのめん', 'Cornerstone Mask '),
             ('たいようのすがた', 'Sunny Form'), ('あまみずのすがた', 'Rainy Form'), ('ゆきぐものすがた', 'Snowy Form'), ('オリジン', 'Origin '),
             ('＆', ' & '), ('ＧＸ', 'GX'), ('ＥＸ', 'EX'), ('ｅｘ', 'ex'), ('ＶＭＡＸ', 'VMAX'), ('ＶＳＴＡＲ', 'VSTAR'), ('Ｖ', 'V')]
    def english(ja):
        if not ja: return ''
        t, hit = ja, False
        for jn, en in ja_names:
            if jn in t: t = t.replace(jn, ' ' + en + ' '); hit = True
        if not hit: return ''
        for jp, ep in JA_PREFIX + forms: t = t.replace(jp, ep)
        t = re.sub(r'\s+', ' ', t).strip()
        t = re.sub(r'\s+(ex|EX|GX|V|VMAX|VSTAR|LEGEND|BREAK|LV\.X)(?=\s|$)', r' \1', t)
        return t
    for f in sorted(glob.glob(os.path.join(root, '*', '*.ts'))):
        src = open(f, encoding='utf-8').read()
        sid = ts_str(src, r'\n\tid')
        if not sid: continue
        serie = os.path.basename(os.path.dirname(f))
        snames = name_dict(src)
        rd = name_dict(src, 'releaseDate') or {}
        rd_one = ts_str(src, r'\n\treleaseDate')
        oc = re.search(r'\n\tcardCount:\s*\{[^}]*?official:\s*(\d+)', src, re.S)
        per_lang = {}
        for cf in sorted(glob.glob(os.path.join(glob.escape(f[:-3]), '*.ts'))):
            csrc = open(cf, encoding='utf-8').read()
            names = name_dict(csrc)
            if not names: continue
            local = os.path.basename(cf)[:-3]
            dm = re.search(r'\n\tdexId:\s*\[([^\]]*)\]', csrc)
            dexn = [int(x) for x in re.findall(r'\d+', dm.group(1))] if dm else []
            rar = ts_str(csrc, r'\n\trarity') or ''; cat = (ts_str(csrc, r'\n\tcategory') or 'P')[:1].upper()
            core, extra = [], []
            for v in (parse_variants(csrc) or []):
                k, is_core = variant(v); (core if is_core else extra).append(k)
            core = list(dict.fromkeys(core)) or ['normal']; extra = [k for k in dict.fromkeys(extra) if k not in core]
            en = names.get('en') or (english(names.get('ja', '')) if cat == 'P' else '') or (names.get('id') if dexn else '') or (dex_en[dexn[0] - 1] if dexn and dexn[0] <= len(dex_en) and cat == 'P' else '') or names.get('ja') or names.get('id') or next(iter(names.values()))
            for lang in names:
                if lang not in ASIA_LANGS: continue
                per_lang.setdefault(lang, []).append([None, local, en, local, '' if rar.lower() == 'none' else rar, cat, dexn, core, extra, 't', local])
        for lang, rows in per_lang.items():
            date = (rd.get(lang) or rd.get('ja') or rd_one or next(iter(rd.values()), '') or '').replace('/', '-')
            disp = snames.get(lang) or snames.get('ja') or snames.get('en') or snames.get('id') or sid
            sets.append([f'{lang}-{sid}', disp, f"{ASIA_LANGS[lang]} · {SERIE_EN.get(serie, serie)} · {sid}", date or '2000-01-01',
                         int(oc.group(1)) if oc and int(oc.group(1)) else '', sid, serie, classify(disp + ' ' + snames.get('id', ''), sid), lang])
            si = len(sets) - 1
            for r in rows:
                r[0] = si
                while r and r[-1] in ('', []): r.pop()
                cards.append(r)
            stats['asia_sets'] += 1; stats['asia_cards_' + lang] += len(rows)

# ---------------- TCGdex printings ----------------
def ts_str(block, key):
    m = re.search(key + r'''\s*:\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')''', block)
    return (m.group(1) if m.group(1) is not None else m.group(2)).replace("\\'", "'").replace('\\"', '"') if m else None

def en_name(src):
    m = re.search(r'\n\tname:\s*\{(.*?)\n\t\}', src, re.S)
    if m:
        return ts_str(m.group(1), r'\ben')
    return None

def pretty(s):
    special = {'pokeball': 'Poké Ball', 'masterball': 'Master Ball', 'loveball': 'Love Ball', 'friendball': 'Friend Ball',
               'quickball': 'Quick Ball', 'duskball': 'Dusk Ball', 'cracked-ice': 'Cracked Ice', '1999-2000-copyright': '1999-2000 Copyright',
               'shadowless-red-cheek': 'Shadowless Red Cheek', 'player-rewards-program': 'Player Rewards', 'set-logo': 'Set Logo Stamp',
               'pre-release': 'Prerelease Stamp', 'professor-program': 'Professor Program', 'player-reward': 'Player Reward',
               '25th-celebration': '25th Celebration Stamp', '30th-anniversary': '30th Anniversary Stamp', 'staff': 'Staff Stamp',
               'e-reader': 'e-Reader'}
    return special.get(s, ' '.join(w.capitalize() for w in s.replace('_', '-').split('-')))

EXTRA_FOILS = {'league', 'player-reward', 'professor-program'}
CORE_SUBTYPES = {'shadowless', 'shadowless-red-cheek', '1999-2000-copyright', 'unlimited'}

def variant(v):
    """-> (key, core?)"""
    t = v.get('type', 'normal'); foil = v.get('foil'); sub = v.get('subtype'); size = v.get('size')
    stamps = v.get('stamp', [])
    first = '1st-edition' in stamps
    others = [s for s in stamps if s != '1st-edition']
    finish = {'normal': '', 'holo': 'Holo', 'reverse': 'Reverse Holo'}.get(t, pretty(t))
    core = not size and not others and (not sub or sub in CORE_SUBTYPES) and foil not in EXTRA_FOILS
    plain = not foil and (not sub or sub == 'unlimited') and not size and not others
    if plain and t in ('normal', 'holo', 'reverse'):
        if first:
            key = {'normal': '1stEditionNormal', 'holo': '1stEditionHolofoil', 'reverse': 'x:1st Edition Reverse Holo'}[t]
        else:
            key = {'normal': 'normal', 'holo': 'holofoil', 'reverse': 'reverseHolofoil'}[t]
        return key, True
    parts = []
    if first: parts.append('1st Edition')
    if sub and sub != 'unlimited': parts.append(pretty(sub))
    if foil: parts.append(pretty(foil))
    if finish: parts.append(finish)
    if size: parts.append(pretty(size))
    parts += [pretty(s) for s in others]
    label = ' '.join(parts) or 'Normal'
    return 'x:' + label, core

def parse_variants(src):
    m = re.search(r'\n\tvariants:\s*(\[.*?\n\t\]|\{.*?\n\t\})', src, re.S)
    if not m:
        return None
    v = m.group(1)
    if v.startswith('{'):   # old boolean style
        flags = {k: b == 'true' for k, b in re.findall(r'(\w+)\s*:\s*(true|false)', v)}
        out = []
        if flags.get('firstEdition'): out.append({'type': 'holo' if flags.get('holo') else 'normal', 'stamp': ['1st-edition']})
        for t in ('normal', 'holo', 'reverse'):
            if flags.get(t): out.append({'type': t})
        if flags.get('wPromo'): out.append({'type': 'normal', 'stamp': ['w-promo']})
        return out
    v = re.sub(r'thirdParty\s*:\s*\{[^{}]*\}\s*,?', '', v, flags=re.S)
    out = []
    for blk in re.findall(r'\{([^{}]*)\}', v, re.S):
        d = {}
        for k in ('type', 'foil', 'subtype', 'size'):
            val = ts_str(blk, r'\b' + k)
            if val: d[k] = val
        sm = re.search(r'stamp\s*:\s*\[([^\]]*)\]', blk)
        if sm: d['stamp'] = re.findall(r'''["']([^"']+)["']''', sm.group(1))
        if d: out.append(d)
    # a stamp on every printing of a card is part of the card's design (McDonald's 2021 25th Celebration Pikachu),
    # not a separate stamped version: drop it
    if out:
        common = set.intersection(*[set(d.get('stamp', [])) for d in out]) - {'1st-edition'}
        if common:
            for d in out:
                d['stamp'] = [x for x in d['stamp'] if x not in common]
                if not d['stamp']: d.pop('stamp')
            # a lone stamped printing (SWSH303 Illustration Contest 2022) says little about holo or not: let other data decide
            if len(out) == 1: out[0]['soft'] = True
    # TCGdex sometimes names the foil pattern of a card's only reverse holo (EX-era "energy" reverses).
    # That is the ordinary reverse holo, not a second one, so drop the pattern name.
    revs = [d for d in out if d.get('type') == 'reverse' and not d.get('stamp') and not d.get('size') and not d.get('subtype')]
    if len(revs) == 1 and revs[0].get('foil') and revs[0]['foil'] not in EXTRA_FOILS and any(d.get('type') in ('normal', 'holo') for d in out):
        revs[0].pop('foil')
    return out

dex_sets = {}      # clean(en name) -> info
for f in glob.glob(os.path.join(DX, 'data', '*', '*.ts')):
    if 'TCG Pocket' in f: continue
    src = open(f, encoding='utf-8').read()
    sid = ts_str(src, r'\n\tid'); name = en_name(src)
    if not sid or not name: continue
    serie_file = os.path.dirname(f) + '.ts'
    serie_id = ts_str(open(serie_file, encoding='utf-8').read(), r'\n\tid') if os.path.exists(serie_file) else ''
    folder = f[:-3]
    cards = {}
    for cf in glob.glob(os.path.join(glob.escape(folder), '*.ts')):
        csrc = open(cf, encoding='utf-8').read()
        local = os.path.basename(cf)[:-3]
        rar = ts_str(csrc, r'\n\trarity'); cat = ts_str(csrc, r'\n\tcategory') or ''
        dm = re.search(r'\n\tdexId:\s*\[([^\]]*)\]', csrc)
        nm = re.search(r'\n\tname:\s*\{(.*?)\n\t\}', csrc, re.S)
        eu = ''.join(ch for lg, ch in (('fr', 'f'), ('de', 'd'), ('it', 'i'), ('es', 's'), ('pt', 'p')) if nm and re.search(r'\n\t\t' + lg + r':', nm.group(1)))
        cards[numkey(local)] = {'local': local, 'name': en_name(csrc), 'variants': parse_variants(csrc), 'eu': eu,
                                'rarity': '' if (rar or '').lower() == 'none' else (rar or ''), 'cat': cat[:1].upper(),
                                'dex': [int(x) for x in re.findall(r'\d+', dm.group(1))] if dm else []}
    serie_name = en_name(open(serie_file, encoding='utf-8').read()) if os.path.exists(serie_file) else ''
    rd = ts_str(src, r'\n\treleaseDate') or ''
    oc = re.search(r'\n\tcardCount:\s*\{[^}]*?official:\s*(\d+)', src, re.S)
    dex_sets[clean(name)] = {'id': sid, 'serie': serie_id, 'cards': cards, 'name': name, 'serieName': serie_name or '',
                             'date': rd.replace('/', '-'), 'total': int(oc.group(1)) if oc and int(oc.group(1)) else ''}

ALIAS = {'base': 'base set', 'scarlet violet black star promos': 'svp black star promos', 'scarlet violet energies': 'scarlet violet energy',
         '30th celebration classic collection': '30th classic collection', 'pokemon futsal collection': 'pokemon futsal 2020'}
def find_dex_set(name):
    c = clean(name)
    c = ALIAS.get(c, re.sub(r'^hs ', '', c))
    if c in dex_sets: return dex_sets[c]
    for suf in (' trainer gallery', ' galarian gallery', ' shiny vault', ' radiant collection'):
        if c.endswith(suf.strip()) and c[:-len(suf.strip())].strip() in dex_sets:
            return dex_sets[c[:-len(suf.strip())].strip()]
    return None

# ---------------- heuristic printings when TCGdex has none ----------------
NO_REVERSE = re.compile(r'(ex|gx|v|vmax|vstar|break|prime|legend|lv x|star|secret|illustration|ultra|hyper|shiny|amazing|radiant|ace spec|double rare|rainbow|special|promo|mega|crown|trainer gallery)', re.I)
def guess(rarity, date):
    r = (rarity or '').lower()
    modern = date >= '2002-06-01'
    holo = 'holo' in r or NO_REVERSE.search(r)
    if not modern:
        return ['holofoil'] if 'holo' in r else ['normal']
    if r in ('common', 'uncommon', 'rare'):
        return ['normal', 'reverseHolofoil']
    if r == 'rare holo':
        return ['holofoil', 'reverseHolofoil']
    return ['holofoil'] if holo else ['normal']

# ---------------- build ----------------
sets_raw = sorted(json.load(open(os.path.join(PT, 'sets', 'en.json'), encoding='utf-8')), key=lambda s: (s['releaseDate'], s['id']))
sets, cards, guessed = [], [], set()
stats = Counter()
for s in sets_raw:
    date = s['releaseDate'].replace('/', '-')
    ds = find_dex_set(s['name'])
    stats['sets'] += 1; stats['sets_matched'] += bool(ds)
    if ds: ds['used'] = True; ds.setdefault('ptcg', s['id'])
    sets.append([s['id'], s['name'], s['series'], date, s.get('printedTotal') or s.get('total') or '', ds['id'] if ds else '', ds['serie'] if ds else '', classify(s['name'], s['id']), 'en'])
    path = os.path.join(PT, 'cards', 'en', s['id'] + '.json')
    if not os.path.exists(path): continue
    for c in json.load(open(path, encoding='utf-8')):
        stats['cards'] += 1
        dc = ds and ds['cards'].get(numkey(c['number']))
        if dc: dc['used'] = True
        if dc and dc['name'] and clean(dc['name']).split(' ')[0] != clean(c['name']).split(' ')[0] and clean(dc['name']) not in clean(c['name']) and clean(c['name']) not in clean(dc['name']):
            dc = None; stats['name_mismatch'] += 1
        core, extra = [], []
        if dc and dc['variants'] and not all(v.get('soft') for v in dc['variants']):
            stats['printings_tcgdex'] += 1
            for v in dc['variants']:
                k, is_core = variant(v)
                (core if is_core else extra).append(k)
        if not core:
            stats['printings_guessed'] += 1
            core = guess(c.get('rarity'), date); guessed.add(len(cards))
        core = list(dict.fromkeys(core)); extra = [k for k in dict.fromkeys(extra) if k not in core]
        img = c['images']['small']
        if img == f"https://images.pokemontcg.io/{s['id']}/{c['number']}.png": pic = 'p'
        elif img == f"https://images.scrydex.com/pokemon/{c['id']}/small": pic = 's'
        else: pic = img; stats['pic_other'] += 1
        row = [c['id'][len(s['id']) + 1:] if c['id'].startswith(s['id'] + '-') else '~' + c['id'], c['name'], c['number'], c.get('rarity', ''),
               c['supertype'][0], c.get('nationalPokedexNumbers', []), core]
        row += [extra, pic, dc['local'] if dc else '']
        while row and row[-1] in ('', [], 'p'): row.pop()
        cards.append([len(sets) - 1] + row)
        if dc and dc.get('eu'): put(cards[-1], 13, dc['eu'])

# ---------------- cards only TCGdex has ----------------
def dex_row(set_index, set_code, dc, date):
    core, extra = [], []
    for v in (dc['variants'] or []):
        k, is_core = variant(v); (core if is_core else extra).append(k)
    if not core: core = guess(dc['rarity'], date)
    core = list(dict.fromkeys(core)); extra = [k for k in dict.fromkeys(extra) if k not in core]
    num = dc['local']
    row = [set_index, num, dc["name"] or "?", num, dc['rarity'], dc['cat'] or 'P', dc['dex'], core, extra, 't', dc['local']]
    if dc.get('eu'): put(row, 13, dc['eu'])
    while row and row[-1] in ('', []): row.pop()
    return row
for ds in dex_sets.values():
    if not ds.get('used'): continue
    si = next(i for i, x in enumerate(sets) if x[0] == ds['ptcg'])
    for dc in ds['cards'].values():
        if dc.get('used') or not dc['name']: continue
        cards.append(dex_row(si, ds['ptcg'], dc, sets[si][3])); stats['tcgdex_extra_cards'] += 1
for ds in dex_sets.values():
    if ds.get('used'): continue
    en = [dc for dc in ds['cards'].values() if dc['name']]
    if not en or not ds['date']: continue
    sets.append([ds['id'], ds['name'], ds['serieName'], ds['date'], ds['total'] or len(en), ds['id'], ds['serie'], classify(ds['name'], ds['id']), 'en'])
    stats['tcgdex_extra_sets'] += 1
    for dc in en:
        cards.append(dex_row(len(sets) - 1, ds['id'], dc, ds['date'])); stats['tcgdex_extra_cards'] += 1


# ---------------- cameos (RotomAmiti's Cameo Pokémon Card Database) ----------------
CAMEO_FIX = {'twlight masquerade': 'twilight masquerade', 'base set': 'base', 'sv promos': 'scarlet violet black star promos',
             'wizards promos': 'wizards black star promos', 'wotc promos': 'wizards black star promos'}
FORM_PREFIX = re.compile(r'^(mega|primal|gigantamax|hisuian|galarian|alolan|paldean|origin forme|sky forme|crowned|dusk mane|dawn wings|ultra|black|white|aria|pirouette|eternal|ange|shadow|dark|light|shining|radiant|rapid strike|single strike|bloodmoon|team rocket s)\s+')
def cameo_rows_from(paths):
    rows = []
    for pth in paths:
        with open(pth, encoding='utf-8-sig', newline='') as fh:
            rows += list(csv.reader(fh))
    return rows
def match_cameos(rows, sets, cards, species):
    sp = {clean(n): i + 1 for i, n in enumerate(species)}
    by_name = {}
    for i, s in enumerate(sets):
        n = clean(s[1]); by_name.setdefault(n, []).append(i)
        if n.endswith(' black star promos'): by_name.setdefault(n[:-len(' black star promos')] + ' promos', []).append(i)
    in_set = {}
    for ci, c in enumerate(cards): in_set.setdefault(c[0], []).append(ci)
    def card_id(c):
        s = sets[c[0]][0]; return c[1][1:] if str(c[1]).startswith('~') else f'{s}-{c[1]}'
    def base_name(n):
        n = clean(re.sub(r'\[.*?\]|\(.*?\)', '', n))
        return n
    out, st = {}, Counter()
    dex, cname = 0, ''
    for r in rows:
        r = (r + [''] * 6)[:6]
        nd, cam, card, setn, num, note = [x.strip() for x in r]
        if nd.lower() == 'ndex': continue
        if nd.isdigit(): dex = int(nd)
        if cam:
            b = clean(cam)
            while FORM_PREFIX.match(b): b = FORM_PREFIX.sub('', b, 1)
            b = re.sub(r' (z|x|y)$', '', re.sub(r'\s*\(.*$', '', b))
            if b in sp: dex = sp[b]
        if card: cname = card
        if not dex or not setn: continue
        st['rows'] += 1
        if re.search(r'jumbo', note, re.I) or re.search(r'only (been )?released in (?!english)', note, re.I) or re.search(r'covered by text', note, re.I):
            st['skipped_not_english_card'] += 1; continue
        key = CAMEO_FIX.get(clean(setn), clean(setn))
        exact = by_name.get(key, [])
        sibs = [i for i, s in enumerate(sets) if clean(s[1]).startswith(key + ' ')]
        if not exact and not sibs: st['set_not_english'] += 1; continue
        n0 = numkey(num) if num else ''
        def find(pool_sets):
            hits = []
            for si in pool_sets:
                for ci in in_set.get(si, []):
                    k = numkey(cards[ci][3])
                    if n0 and (k == n0 or re.sub(r'^[A-Z]+', '', k) == n0 or k == re.sub(r'[A-Z]$', '', n0)): hits.append(ci)
            return hits
        hits = find(exact) or find(sibs)
        if len(hits) > 1:
            nb = base_name(cname); hh = [h for h in hits if base_name(cards[h][2]) == nb]
            hits = hh or hits[:1]
        if not hits and cname:
            nb = base_name(cname); hits = [ci for si in exact + sibs for ci in in_set.get(si, []) if base_name(cards[ci][2]) == nb][:1]
        if not hits: st['card_not_found'] += 1; continue
        nb = base_name(cname)
        import difflib
        same = lambda x: not nb or difflib.SequenceMatcher(None, nb, base_name(x)).ratio() >= .8 or nb.split(' ')[0] in base_name(x) or base_name(x).split(' ')[0] in nb
        if not same(cards[hits[0]][2]):
            alt = [ci for si in exact + sibs for ci in in_set.get(si, []) if same(cards[ci][2])]
            if alt:
                near = [ci for ci in alt if numkey(cards[ci][3]) == n0] or alt
                hits = near[:1]; st['fixed_by_name'] += 1
        c = cards[hits[0]]
        if not same(c[2]):
            st['name_mismatch'] += 1; st.setdefault('mismatch_examples', []).append(f'{cname} | {setn} {num} -> {c[2]}') if len(st.get('mismatch_examples', [])) < 12 else None
        out.setdefault(str(dex), {})[card_id(c)] = note[:60]
        st['matched'] += 1
    return out, st


# ---------------- TCGplayer catalog via TCGCSV (run weekly by the GitHub Action) ----------------
TCGCSV = os.environ.get('TCGCSV', '')
FINISH = {'holo': 'holofoil', 'holofoil': 'holofoil', 'non-holo': 'normal', 'non holo': 'normal', 'normal': 'normal',
          'reverse holo': 'reverseHolofoil', 'reverse holofoil': 'reverseHolofoil', '1st edition': '1stEditionNormal',
          '1st edition holo': '1stEditionHolofoil', '1st edition holofoil': '1stEditionHolofoil', 'unlimited': 'normal'}
FINISH_X = re.compile(r'^(cosmos|cracked ice|mirror|galaxy|sheen|confetti|tinsel|sparkle|crosshatch|water web|energy|poke ?ball|master ?ball|shadowless|unlimited holo|1st edition|staff|reverse)', re.I)
SUBTYPE = {'normal': 'normal', 'holofoil': 'holofoil', 'reverse holofoil': 'reverseHolofoil', '1st edition': '1stEditionNormal',
           '1st edition normal': '1stEditionNormal', '1st edition holofoil': '1stEditionHolofoil', 'unlimited': 'normal',
           'unlimited normal': 'normal', 'unlimited holofoil': 'holofoil'}
SKIP_GROUP = re.compile(r'jumbo', re.I)
def tcgcsv_get(path):
    import urllib.request, time
    err = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(TCGCSV + path, headers={'User-Agent': 'MasterSetsApp-weekly-sync (personal collection tracker; GitHub Actions)'})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode('utf-8'))
            time.sleep(0.3)
            return data.get('results', [])
        except Exception as e:
            time.sleep(3 * (attempt + 1)); err = e
    print('   TCGCSV failed for', path, err); return None
def split_product(raw):
    """'Hisuian Growlithe - 070/189 (Cosmos Holo)' -> ('Hisuian Growlithe', ['Cosmos Holo'])"""
    name, labels = raw.strip(), []
    while True:
        m = re.search(r'\s*[\(\[]([^\(\)\[\]]*)[\)\]]\s*$', name)
        if not m: break
        labels.insert(0, m.group(1).strip()); name = name[:m.start()].rstrip()
    m = re.search(r'\s+-\s+([^-]*\d[^-]*)$', name)                 # ' - 070/189', ' - BW48', ' - 2004'
    if m:
        tail = m.group(1).strip(); name = name[:m.start()].rstrip()
        if re.fullmatch(r'(19|20)\d\d', tail): labels.insert(0, tail)
    labels = [l for l in labels if l and not re.fullmatch(r'\d+[a-z]?', l, re.I) and l.lower() not in ('delta species',)]
    return name, labels
def match_name(n):
    return clean(re.sub(r'\s*[\(\[][^\)\]]*[\)\]]', '', n).replace('δ', ' ').replace('★', ' star '))
def canon_label(l):
    l = l.lower()
    if re.search(r'poke ?ball|pokeball', l): return 'x:Poké Ball Reverse Holo'
    if 'master ball' in l or 'masterball' in l: return 'x:Master Ball Reverse Holo'
    if re.search(r'energy (symbol )?(pattern|reverse)', l): return 'x:Energy Reverse Holo'
    if re.fullmatch(r'holo (common|uncommon|rare)', l.strip()): return 'holofoil'   # Detective Pikachu "(Holo Common)"
    if 'cosmos' in l: return 'x:Cosmos Reverse Holo' if 'reverse' in l else 'x:Cosmos Holo'
    if 'cracked ice' in l: return 'x:Cracked Ice Holo'
    return None
def label_key(label):
    l = label.lower().strip()
    if canon_label(l): return canon_label(l), True
    if l in FINISH: return FINISH[l], True
    if FINISH_X.match(l): return 'x:' + label.replace('Holofoil', 'Holo'), True
    return 'x:' + label, False
def species_in(name, sp_list):
    t = ' ' + clean(name) + ' '
    best = [i + 1 for i, n in sp_list if (' ' + n + ' ') in t]
    return best[-1:] if best else []
def add_tcgplayer(sets, cards, guessed, species, stats):
    groups = tcgcsv_get('/groups')
    if not groups: print('TCGCSV: no groups, skipped'); return
    sp_list = sorted(((i, clean(n)) for i, n in enumerate(species)), key=lambda x: len(x[1]))
    sp_names = {n for _, n in sp_list}
    first = lambda n: (match_name(n).split(' ') or [''])[0]
    vote_idx, in_set, set_size, by_full = {}, {}, Counter(), {}
    for ci, c in enumerate(cards):
        if sets[c[0]][8] != 'en': continue
        if sets[c[0]][7] in ('main', 'promo') and sets[c[0]][4]:
            by_full.setdefault((numkey(c[3]), str(sets[c[0]][4]), match_name(c[2])), []).append(ci)
        vote_idx.setdefault((numkey(c[3]), first(c[2])), set()).add(c[0])
        in_set.setdefault(c[0], {}).setdefault(numkey(c[3]), []).append(ci); set_size[c[0]] += 1
    for g in sorted(groups, key=lambda g: g.get('publishedOn') or ''):
        gid, gname = g['groupId'], g['name']
        if SKIP_GROUP.search(gname): continue
        prods = tcgcsv_get(f'/{gid}/products'); prices = tcgcsv_get(f'/{gid}/prices') or []
        if not prods: continue
        subs, market = {}, {}
        shadowless = 'shadowless' in gname.lower()
        SHADOW = {'1stEditionHolofoil': 'x:1st Edition Shadowless Holo', '1stEditionNormal': 'x:1st Edition Shadowless',
                  'holofoil': 'x:Shadowless Holo', 'normal': 'x:Shadowless'}
        for p in prices:
            st = (p.get('subTypeName') or 'Normal'); key = SUBTYPE.get(st.lower(), 'x:' + st)
            if shadowless: key = SHADOW.get(key, key)
            subs.setdefault(p['productId'], []).append(key)
            val = p.get('marketPrice') if p.get('marketPrice') is not None else (p.get('midPrice') if p.get('midPrice') is not None else p.get('lowPrice'))
            if val is not None: market.setdefault(p['productId'], {})[key] = round(val, 2)
        items = []
        for p in prods:
            ext = {e.get('name'): e.get('value') for e in (p.get('extendedData') or [])}
            full = (ext.get('Number') or '').strip()
            if not full or (ext.get('Rarity') or '').lower() == 'code card': continue
            name, labels = split_product(p['name'])
            labels = [l for l in labels if clean(l) not in sp_names or clean(l) == clean(name)]
            items.append(dict(pid=p['productId'], name=name, labels=labels, num=full.split('/')[0].strip(), full=full,
                              rar=ext.get('Rarity') or '', ctype=ext.get('Card Type') or ''))
        if not items: continue
        stats['tcg_groups'] += 1
        votes = Counter()
        for it in items:
            for si in vote_idx.get((numkey(it['num']), first(it['name'])), ()): votes[si] += 1
        target = None
        if votes and not re.search(r'miscellaneous', gname, re.I):     # a grab-bag group is never one set
            si, n = votes.most_common(1)[0]
            distinct = len({(numkey(it['num']), first(it['name'])) for it in items})
            if n >= max(2, 0.5 * min(distinct, set_size[si])) or (distinct <= 2 and n >= distinct): target = si
        new_set = target is None
        if new_set:
            sets.append([f'tcg{gid}', gname, 'TCGplayer extras', (g.get('publishedOn') or '2000-01-01')[:10], '', '', '', classify(gname), 'en'])
            target = len(sets) - 1; stats['tcg_new_sets'] += 1
        else:
            stats['tcg_matched_groups'] += 1
        for it in items:
            pid, nk = it['pid'], numkey(it['num'])
            pr = list(dict.fromkeys(subs.get(pid, [])))
            lab = [label_key(l) for l in it['labels']]
            if not new_set:
                mine = in_set.get(target, {}).get(nk, [])
                if len(mine) > 1: mine = [ci for ci in mine if match_name(cards[ci][2]) == match_name(it['name'])] or mine[:1]
                if mine:
                    c = cards[mine[0]]
                    if not lab:
                        if not shadowless or not (len(c) > 11 and c[11]): put(c, 11, pid)
                        put(c, 12, dict(c[12] if len(c) > 12 and c[12] else {}, **market.get(pid, {})))
                        if mine[0] in guessed and pr: c[7] = pr; guessed.discard(mine[0]); stats['tcg_printings_fixed'] += 1
                        elif 'reverseHolofoil' in pr and 'reverseHolofoil' not in c[7] and not shadowless:     # TCGplayer sells a reverse holo the printing data missed
                            c[7].append('reverseHolofoil'); stats['tcg_reverse_holo_added'] += 1
                    else:                                  # e.g. (Cosmos Holo), (Prerelease): another printing of this card
                        if mine[0] in guessed and any(core for _, core in lab):    # printings were only guessed: TCGplayer knows better
                            c[7] = []; guessed.discard(mine[0]); stats['tcg_printings_fixed'] += 1
                        for k, core in lab:
                            if core and k not in c[7]: c[7].append(k)
                            elif not core:
                                ex = c[8] if len(c) > 8 else []; put(c, 8, ex + [k] if k not in ex else ex)
                            pm = market.get(pid, {})
                            if pm: put(c, 12, dict(c[12] if len(c) > 12 and c[12] else {}, **{k: min(pm.values())}))
                        stats['tcg_printings_added'] += 1
                    stats['tcg_cards_linked'] += 1
                    continue
            # deck / blister exclusives such as a Cosmos Holo of a set card: add the finish to that set card
            if new_set and sets[target][7] in ('kit', 'misc') and any(isc for _, isc in lab) and '/' in it['full']:
                tot = str(int(re.sub(r'\D', '', it['full'].split('/')[1]) or 0)) if re.search(r'\d', it['full'].split('/')[1]) else ''
                home = by_full.get((nk, tot, match_name(it['name'])), [])
                if len(home) == 1:
                    c = cards[home[0]]
                    for k, isc in lab:
                        if isc and k not in c[7]: c[7].append(k)
                    pm = market.get(pid, {})
                    if pm: put(c, 12, dict(c[12] if len(c) > 12 and c[12] else {}, **{k: min(pm.values()) for k, isc in lab if isc}))
                    stats['tcg_exclusives_moved_to_set_card'] += 1
                    continue
            # store exclusives and stamped copies of a set card listed under Miscellaneous (Build-A-Bear, Best Buy...):
            # add them to that set card as one more printing, unless the card already has that printing
            if new_set and sets[target][7] in ('kit', 'misc') and lab and not any(isc for _, isc in lab) and '/' in it['full']:
                tot = str(int(re.sub(r'\D', '', it['full'].split('/')[1]) or 0)) if re.search(r'\d', it['full'].split('/')[1]) else ''
                home = by_full.get((nk, tot, match_name(it['name'])), [])
                if len(home) == 1:
                    c = cards[home[0]]; ex = list(c[8]) if len(c) > 8 and c[8] else []
                    key = 'x:' + ' '.join(it['labels'])
                    same = next((k for k in ex + c[7] if same_printing(k, key, sets[c[0]][1])), None)
                    if not same and sets[c[0]][0] in EX_STAMP_SETS and 'reverseHolofoil' in c[7] and re.search(r'stamp', key, re.I) \
                            and not pwords(re.sub(re.escape(sets[c[0]][1]), '', key, flags=re.I)):
                        same = 'reverseHolofoil'      # "(Delta Species Stamped)": TCGplayer lists the set's stamped reverse holo twice
                    stamps = [k for k in ex if re.search(r'stamp', k, re.I) and k not in (c[12] if len(c) > 12 and c[12] else {})]
                    if not same and re.search(r'exclusive', key, re.I) and not re.search(r'stamp|holo|promo', key, re.I) and len(stamps) == 1:
                        same = stamps[0]      # e.g. 151 Bulbasaur "(Best Buy Exclusive)" is its "Scarlet & Violet—151" stamped reverse holo
                    if same: key = same
                    else: ex.append(key); put(c, 8, ex)
                    pm = market.get(pid, {})
                    have = c[12] if len(c) > 12 and c[12] else {}
                    if pm and key not in have: put(c, 12, dict(have, **{key: min(pm.values())}))
                    stats['tcg_misc_moved_to_set_card'] += 1
                    continue
            # a card this set didn't have, or a card in a TCGplayer-only group
            core = [k for k, isc in lab if isc] or pr or ['normal']
            extra_lab = [l for (k, isc), l in zip(lab, it['labels']) if not isc]
            name = it['name'] + (f" ({', '.join(extra_lab)})" if new_set and extra_lab else '')
            ctype = it['ctype']
            row = [target, str(pid) if new_set else it['num'], name, it['full'] if new_set else it['num'], it['rar'],
                   'T' if re.search(r'trainer|supporter|item|stadium|tool', ctype, re.I) else ('E' if ctype.strip().lower() == 'energy' else 'P'),
                   species_in(it['name'], sp_list), list(dict.fromkeys(core)), [] if new_set else [k for k, isc in lab if not isc], 'g', '', pid, market.get(pid, {})]
            cards.append(row); in_set.setdefault(target, {}).setdefault(nk, []).append(len(cards) - 1)
            stats['tcg_cards_added'] += 1
    tidy_prices(sets, cards, stats)
PLAIN_WORDS = {'holo', 'holofoil', 'reverse', 'stamp', 'stamped', 'exclusive', 'promo', 'workshop', 'the', 'and', 'of', 'edition', 'league', 'pokemon', 'anniversary', 'mirror'}
def pwords(k):
    t = clean(k[2:] if k.startswith('x:') else k).replace('pokemon day', 'pokeday').replace('poke day', 'pokeday')
    return {w for w in t.split() if w not in PLAIN_WORDS and len(w) > 1 and not re.fullmatch(r'(19|20)\d\d|\d+(st|nd|rd|th)', w)}
def same_printing(a, b, set_name=''):
    """'x:Build A Bear' and 'x:Build-A-Bear Workshop Exclusive' are the same printing;
    so are 'x:Holo Set Logo Stamp' and 'x:Mega Evolution Stamped' on a Mega Evolution card"""
    if set_name:
        sn = clean(set_name)
        logo = lambda k: re.search(r'set logo', k, re.I) or clean(re.sub(r'(?i)\b(holo|reverse|stamp(ed)?)\b', '', k[2:] if k.startswith('x:') else k)) == sn
        if logo(a) and logo(b): return True
    wa, wb = pwords(a), pwords(b)
    return bool(wa) and bool(wb) and (wa <= wb or wb <= wa)
def tidy_prices(sets, cards, stats):
    for c in cards:
        if sets[c[0]][8] != 'en' or len(c) < 13 or not c[12]: continue
        pr, core = c[12], c[7]
        ex = c[8] if len(c) > 8 and c[8] else []
        labelled = [k for k in ex if k in pr]
        if sets[c[0]][7] == 'promo' and core == ['normal'] and 'normal' not in pr and not (len(c) > 11 and c[11]) and len(labelled) >= 2:
            base = next((k for k in labelled if not re.search(r'stamp', k, re.I)), None)
            if base:      # the unlabelled TCGplayer version is the plain card: use it instead of a separate "Normal"
                core[:] = [base]; c[8] = [k for k in ex if k != base]; stats['promo_normal_merged'] += 1
        elif sets[c[0]][7] == 'promo' and len(core) == 1 and core[0] not in pr and not (len(c) > 11 and c[11]) and len(labelled) == 1 and len(ex) == 1:
            # TCGplayer sells the card only under a name like "(Illustration Contest 2022)": that is this card, not another version
            pr[core[0]] = pr.pop(labelled[0]); c[8] = []; stats['promo_label_is_card'] += 1
        # 3: no reverse holos before mid-2002; drop one TCGplayer has never priced
        if sets[c[0]][3] < '2002-05-01' and 'reverseHolofoil' in core and 'reverseHolofoil' not in pr:
            core.remove('reverseHolofoil'); stats['price_fix_old_reverse_removed'] += 1
        # 2: a card with one printing gets its one TCGplayer price, whatever TCGplayer calls it
        missing = [v for v in core if v not in pr]
        if len(core) == 1 and missing:
            pr[core[0]] = min(pr.values()); stats['price_fix_single_printing'] += 1
        elif missing:
            std = {k: v for k, v in pr.items() if not k.startswith('x:')}
            for v in missing:
                if v == 'holofoil' and 'normal' in std and 'normal' not in core: pr[v] = std['normal']; stats['price_fix_holo_as_normal'] += 1
                elif v == 'normal' and 'holofoil' in std and 'holofoil' not in core: pr[v] = std['holofoil']; stats['price_fix_normal_as_holo'] += 1

species = {}
for r in csv.DictReader(open(os.path.join(PA, 'data/v2/csv/pokemon_species_names.csv'), encoding='utf-8')):
    if r['local_language_id'] == '9': species[int(r['pokemon_species_id'])] = r['name']
dex = [species[i] for i in sorted(species)]
species_ja = {}
for r in csv.DictReader(open(os.path.join(PA, 'data/v2/csv/pokemon_species_names.csv'), encoding='utf-8')):
    if r['local_language_id'] in ('1', '11') and int(r['pokemon_species_id']) in species: species_ja[r['name']] = species[int(r['pokemon_species_id'])]
add_asia(sets, cards, stats, species_ja, dex)

# EX Team Rocket Returns to EX Power Keepers: the reverse holos carry the set logo stamp in the artwork,
# so "Set Logo Stamp" printings there are the ordinary reverse holo, not another card.
EX_STAMP_SETS = {'ex7', 'ex8', 'ex9', 'ex10', 'ex11', 'ex12', 'ex13', 'ex14', 'ex15', 'ex16'}
for c in cards:
    if sets[c[0]][0] not in EX_STAMP_SETS or sets[c[0]][8] != 'en' or len(c) < 9: continue
    st = [x for x in c[8] if re.fullmatch(r'x:(Reverse Holo |Holo )?Set Logo Stamp', x)]
    if not st: continue
    c[8] = [x for x in c[8] if x not in st]
    if 'reverseHolofoil' not in c[7]: c[7].append('reverseHolofoil')
    stats['ex_set_logo_is_reverse'] += 1

# My First Battle: every card carries a deck marker (Pikachu, Bulbasaur...). A card in one deck is just that card;
# Potion and Switch come in all four decks, so those four are the printings.
DECKS = ('Pikachu', 'Bulbasaur', 'Squirtle', 'Charmander')
for c in cards:
    if sets[c[0]][0] != 'mfb' or len(c) < 9: continue
    deck = [x for x in c[8] if x in ['x:' + d for d in DECKS]]
    rest = [re.sub(r'\s+(%s)\b' % '|'.join(DECKS), '', x) for x in c[8] if x not in deck]
    if len(deck) > 1: c[7] = [x for x in c[7] if x != 'normal'] + ['x:' + d[2:] + ' Deck' for d in deck]
    c[8] = list(dict.fromkeys(rest)); stats['mfb_deck_markers'] += 1

if TCGCSV:
    add_tcgplayer(sets, cards, guessed, dex, stats)
for c in cards:
    while len(c) > 1 and c[-1] in ('', [], {}, 'p'): c.pop()
CAMEO_DIR = os.environ.get('CAMEO_DIR', '')
cameo_map, cst = ({}, {})
if CAMEO_DIR and glob.glob(os.path.join(CAMEO_DIR, '*.csv')):
    cameo_map, cst = match_cameos(cameo_rows_from(sorted(glob.glob(os.path.join(CAMEO_DIR, '*.csv')))), sets, cards, dex)
    print('cameos:', {k: v for k, v in cst.items() if k != 'mismatch_examples'})
    for e in cst.get('mismatch_examples', []): print('   check:', e)
out = {'v': max(s[3] for s in sets), 'built': __import__('datetime').date.today().isoformat(),
       'at': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'sets': sets, 'cards': cards, 'dex': dex, 'cameos': cameo_map}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(dict(stats), 'species', len(dex), 'KB', os.path.getsize(OUT) // 1024)
