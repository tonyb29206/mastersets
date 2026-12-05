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
        cards[numkey(local)] = {'local': local, 'name': en_name(csrc), 'variants': parse_variants(csrc),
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
    sets.append([s['id'], s['name'], s['series'], date, s.get('printedTotal') or s.get('total') or '', ds['id'] if ds else '', ds['serie'] if ds else ''])
    path = os.path.join(PT, 'cards', 'en', s['id'] + '.json')
    if not os.path.exists(path): continue
    for c in json.load(open(path, encoding='utf-8')):
        stats['cards'] += 1
        dc = ds and ds['cards'].get(numkey(c['number']))
        if dc: dc['used'] = True
        if dc and dc['name'] and clean(dc['name']).split(' ')[0] != clean(c['name']).split(' ')[0] and clean(dc['name']) not in clean(c['name']) and clean(c['name']) not in clean(dc['name']):
            dc = None; stats['name_mismatch'] += 1
        core, extra = [], []
        if dc and dc['variants']:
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

# ---------------- cards only TCGdex has ----------------
def dex_row(set_index, set_code, dc, date):
    core, extra = [], []
    for v in (dc['variants'] or []):
        k, is_core = variant(v); (core if is_core else extra).append(k)
    if not core: core = guess(dc['rarity'], date)
    core = list(dict.fromkeys(core)); extra = [k for k in dict.fromkeys(extra) if k not in core]
    num = dc['local']
    row = [set_index, num, dc["name"] or "?", num, dc['rarity'], dc['cat'] or 'P', dc['dex'], core, extra, 't', dc['local']]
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
    sets.append([ds['id'], ds['name'], ds['serieName'], ds['date'], ds['total'] or len(en), ds['id'], ds['serie']])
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
SUBTYPE = {'normal': 'normal', 'holofoil': 'holofoil', 'reverse holofoil': 'reverseHolofoil', '1st edition': '1stEditionNormal',
           '1st edition normal': '1stEditionNormal', '1st edition holofoil': '1stEditionHolofoil', 'unlimited': 'normal',
           'unlimited normal': 'normal', 'unlimited holofoil': 'holofoil'}
SKIP_GROUP = re.compile(r'jumbo', re.I)
def tcgcsv_get(path):
    import urllib.request, time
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
def species_in(name, sp_list):
    t = ' ' + clean(name) + ' '
    best = [i + 1 for i, n in sp_list if (' ' + n + ' ') in t]
    return best[-1:] if best else []
def add_tcgplayer(sets, cards, guessed, species, stats):
    groups = tcgcsv_get('/groups')
    if not groups: print('TCGCSV: no groups, skipped'); return
    sp_list = sorted(((i, clean(n)) for i, n in enumerate(species)), key=lambda x: len(x[1]))
    by_num_name = {}
    for ci, c in enumerate(cards): by_num_name.setdefault((numkey(c[3]), clean(c[2])), []).append(ci)
    in_set = {}
    for ci, c in enumerate(cards): in_set.setdefault(c[0], {}).setdefault(numkey(c[3]), []).append(ci)
    for g in sorted(groups, key=lambda g: g.get('publishedOn') or ''):
        gid, gname = g['groupId'], g['name']
        if SKIP_GROUP.search(gname): continue
        prods = tcgcsv_get(f'/{gid}/products'); prices = tcgcsv_get(f'/{gid}/prices') or []
        if not prods: continue
        subs, market = {}, {}
        for p in prices:
            st = (p.get('subTypeName') or 'Normal'); key = SUBTYPE.get(st.lower(), 'x:' + st)
            subs.setdefault(p['productId'], []).append(key)
            if p.get('marketPrice') is not None: market.setdefault(p['productId'], {})[key] = round(p['marketPrice'], 2)
        items = []
        for p in prods:
            ext = {e.get('name'): e.get('value') for e in (p.get('extendedData') or [])}
            num = (ext.get('Number') or '').strip()
            if not num or (ext.get('Rarity') or '').lower() == 'code card': continue
            full = num; num = num.split('/')[0].strip()
            name = re.sub(r'\s+-\s+' + re.escape(ext.get('Number', '').strip()) + r'\s*$', '', p['name']).strip()
            name = re.sub(r'\s+-\s+[A-Za-z]*\d+[a-z]?(/[A-Za-z]*\d+)?\s*$', '', name)
            items.append((p['productId'], name, num, ext.get('Rarity') or '', ext.get('Card Type') or '', full))
        if not items: continue
        stats['tcg_groups'] += 1
        votes = Counter()
        for _, name, num, _, _, _ in items:
            for ci in by_num_name.get((numkey(num), clean(name)), []): votes[cards[ci][0]] += 1
        target = None
        if votes:
            si, n = votes.most_common(1)[0]
            if n >= max(2, 0.5 * len(items)) or (len(items) <= 2 and n == len(items)): target = si
        if target is None:
            sets.append([f'tcg{gid}', gname, 'TCGplayer extras', (g.get('publishedOn') or '2000-01-01')[:10], '', '', ''])
            target = len(sets) - 1; stats['tcg_new_sets'] += 1; new_set = True
        else:
            new_set = False; stats['tcg_matched_groups'] += 1
        sid = sets[target][0]
        for pid, name, num, rar, ctype, full in items:
            pr = list(dict.fromkeys(subs.get(pid, [])))
            nk = numkey(num)
            mine = [] if new_set else in_set.get(target, {}).get(nk, [])
            if len(mine) > 1: mine = [ci for ci in mine if clean(cards[ci][2]) == clean(name)] or mine[:1]
            if mine:
                c = cards[mine[0]]
                while len(c) < 13: c.append('' if len(c) not in (6, 7, 8) else [])
                c[11] = pid; c[12] = market.get(pid, {})
                if mine[0] in guessed and pr: c[7] = pr; guessed.discard(mine[0]); stats['tcg_printings_fixed'] += 1
                stats['tcg_cards_linked'] += 1
                continue
            row = [target, str(pid) if new_set else num, name, full if new_set else num, rar, 'T' if re.search(r'trainer|supporter|item|stadium|tool', ctype, re.I) else ('E' if ctype.strip().lower() == 'energy' else 'P'),
                   species_in(name, sp_list), pr or ['normal'], [], 'g', '', pid, market.get(pid, {})]
            cards.append(row); in_set.setdefault(target, {}).setdefault(nk, []).append(len(cards) - 1)
            stats['tcg_cards_added'] += 1

species = {}
for r in csv.DictReader(open(os.path.join(PA, 'data/v2/csv/pokemon_species_names.csv'), encoding='utf-8')):
    if r['local_language_id'] == '9': species[int(r['pokemon_species_id'])] = r['name']
dex = [species[i] for i in sorted(species)]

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
out = {'v': max(s[3] for s in sets), 'built': __import__('datetime').date.today().isoformat(), 'sets': sets, 'cards': cards, 'dex': dex, 'cameos': cameo_map}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(dict(stats), 'species', len(dex), 'KB', os.path.getsize(OUT) // 1024)
