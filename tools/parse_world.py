#!/usr/bin/env python3
"""Parse the administrative atlas and section 04/23.2 from the The Three Seals: Light of 742 source document.
source document into js/world.js for the strategy map.

Usage: python3 tools/parse_world.py [source.md]
"""
import json
import os
import re
import sys
import html

DEFAULT_SRC = os.path.join(os.path.dirname(__file__), '..', '..', 'Three-Meterai',
                          'Jianghu_Tiga_Meterai_Lengkap (1).md')
OUT = os.path.join(os.path.dirname(__file__), '..', 'js', 'world.js')

EMPIRE_META = {
    'B': {
        'name': 'Kekaisaran Aliansi 9 Kerajaan Barat',
        'short': 'Aliansi Barat',
        'code': 'B',
        'capital': 'Jiuyuejing',
        'capitalDetail': 'Kota Sembilan Perjanjian',
        'honor': 'Mahkota Sembilan Simpul',
        'founded': '312 TM melalui Piagam Danau Cermin',
        'symbol': 'sembilan simpul emas mengelilingi cawan biru',
        'ruler': 'Ji Wenlan',
        'rulerTitle': 'Kaisar Aliansi',
        'rulerAge': 58,
        'reign': 'Terpilih 737 TM untuk masa jabatan dua belas tahun',
        'government': 'Konfederasi bermahkota; sembilan raja memilih pemegang mahkota imperial.',
        'kingdomCount': 9,
        'population': '2,1 juta',
        'standing': 11000,
        'levies': 24000,
        'color': '#3f5f45',
        'light': '#dce5d8',
    },
    'U': {
        'name': 'Kekaisaran Pengembara Utara',
        'short': 'Pengembara Utara',
        'code': 'U',
        'capital': 'Beiting',
        'capitalDetail': 'Kota Panji Musim Dingin',
        'honor': 'Persatuan Panji Langit Terbuka',
        'founded': 'Penyatuan terakhir 487 TM, setelah Musim Dingin Tanpa Anak Kuda',
        'symbol': 'tiga ekor kuda di bawah bintang putih',
        'ruler': 'Temur Qulan',
        'rulerTitle': 'Kaisar-Khan',
        'rulerAge': 46,
        'reign': 'Dipilih 734 TM dalam Dewan Panji',
        'government': 'Persekutuan tiga kerajaan pengembara; kaisar dipilih dalam Dewan Panji.',
        'kingdomCount': 3,
        'population': '600 ribu',
        'standing': 3000,
        'levies': 9000,
        'color': '#2f4a5a',
        'light': '#d7e0e4',
    },
    'T': {
        'name': 'Kekaisaran Timur Raya',
        'short': 'Timur Raya',
        'code': 'T',
        'capital': 'Taijing',
        'capitalDetail': 'Kota Fajar Agung',
        'honor': 'Takhta Seribu Saluran',
        'founded': 'Dinasti Wei berdiri 421 TM setelah runtuhnya Dinasti Rong',
        'symbol': 'naga bersisik gandum melingkari matahari',
        'ruler': 'Wei Zhaoren',
        'rulerTitle': 'Kaisar',
        'rulerAge': 63,
        'reign': 'Berkuasa sejak 713 TM; Dinasti Wei',
        'government': 'Monarki turun-temurun dengan tiga kerajaan bawahan berotonomi terbatas.',
        'kingdomCount': 3,
        'population': '1,8 juta',
        'standing': 14000,
        'levies': 30000,
        'color': '#8c2f24',
        'light': '#e8d9d4',
    },
}


def clean(s):
    s = html.unescape(s or '').strip()
    return re.sub(r'\s+', ' ', s)


def split_row(line):
    return [clean(c) for c in line.strip().strip('|').split('|')]


def bold_fields(line):
    """Parse '**Label:** value **Label2:** value' into a dict."""
    parts = re.split(r'\*\*', line)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        label = parts[i].strip().rstrip(':').strip().lower()
        value = clean(parts[i + 1])
        if label and value:
            out[label] = value
    return out


def parse_empires_and_kingdoms(lines):
    """Section 04 tables: 3 empires and 15 kingdoms."""
    # Empire summary rows in 4.1
    empires = {e['code']: dict(e) for e in EMPIRE_META.values()}
    start = next(i for i, l in enumerate(lines) if l.startswith('### 4.1'))
    end = next(i for i, l in enumerate(lines) if i > start and l.startswith('### 4.2'))
    for l in lines[start:end]:
        if not l.startswith('|') or set(l.replace('|', '').replace('-', '').strip()) == set():
            continue
        c = split_row(l)
        if len(c) >= 6 and re.match(r'^[BUT]$', c[1]):
            e = empires[c[1]]
            e['name'] = clean(c[0].replace('**', ''))
            e['capital'] = clean(c[2].split(',')[0]).replace('**', '')
            e['government'] = clean(c[3])
            e['kingdomCount'] = int(re.sub(r'[^\d]', '', c[4]) or 0)
            e['population'] = clean(c[5])

    # Kingdom rows in 4.2, 4.3, 4.4
    kingdoms = {}
    for heading in ('### 4.2', '### 4.3', '### 4.4'):
        try:
            s = next(i for i, l in enumerate(lines) if l.startswith(heading))
        except StopIteration:
            continue
        e = next(i for i, l in enumerate(lines) if i > s and l.startswith('### 4.5'))
        for l in lines[s:e]:
            if not l.startswith('|') or set(l.replace('|', '').replace('-', '').strip()) == set():
                continue
            c = split_row(l)
            if len(c) < 5 or not re.match(r'^[BUT]\d\d$', c[0]):
                continue
            code = c[0]
            kingdoms[code] = {
                'code': code,
                'name': clean(c[1].replace('**', '')),
                'empire': code[0],
                'capital': clean(c[2].replace('**', '')),
                'ruler': clean(c[3]),
                'resources': clean(c[4]),
                'provinces': [],
            }
    # attach province codes later, in parse_provinces
    return list(empires.values()), list(kingdoms.values())


def parse_atlas(lines):
    """Parse the administrative atlas: provinces, kabupaten, kecamatan, desa."""
    start = next(i for i, l in enumerate(lines) if l.startswith('## 05. Atlas'))
    end = next(i for i, l in enumerate(lines) if i > start and l.startswith('## 06.'))
    block = lines[start:end]

    provinces = {}
    order = []
    current_prov = None
    current_kab = None

    def new_prov(code, name):
        nonlocal current_prov, current_kab
        current_kab = None
        current_prov = {
            'code': code,
            'name': clean(name),
            'center': '',
            'terrain': '',
            'livelihood': '',
            'conflict': '',
            'formed': '',
            'kabupaten': [],
        }
        provinces[code] = current_prov
        order.append(code)

    for l in block:
        m = re.match(r'^##### ([BUT]\d\d-P\d) — Provinsi (.+)$', l)
        if m:
            new_prov(m.group(1), m.group(2))
            continue
        m = re.match(r'^###### ([BUT]\d\d-P\d-K\d) — Kabupaten (.+)$', l)
        if m:
            code, name = m.group(1), m.group(2)
            pcode = '-'.join(code.split('-')[:2])
            current_kab = {
                'code': code,
                'name': clean(name),
                'province': pcode,
                'kecamatan': [],
            }
            if current_prov and current_prov['code'] == pcode:
                current_prov['kabupaten'].append(current_kab)
            else:
                # kabupaten outside its province block (should not happen)
                current_prov = provinces.get(pcode)
                if current_prov:
                    current_prov['kabupaten'].append(current_kab)
            continue
        if l.startswith('| ') and current_kab:
            c = split_row(l)
            if len(c) >= 5 and re.match(r'^[BUT]\d\d-P\d-K\d-C\d$', c[0]):
                name_art = clean(c[1]).replace('**', '')
                if '—' in name_art:
                    name, art = [x.strip() for x in name_art.split('—', 1)]
                else:
                    name, art = name_art, ''
                current_kab['kecamatan'].append({
                    'code': c[0],
                    'name': clean(name),
                    'art': clean(art),
                    'desa': [clean(x) for x in c[2:5]],
                })
            continue
        if current_prov and l.startswith('**Pusat provinsi:**'):
            fields = bold_fields(l)
            current_prov['center'] = fields.get('pusat provinsi', '')
            current_prov['terrain'] = fields.get('bentang', '')
            current_prov['livelihood'] = fields.get('penghidupan', '')
            current_prov['conflict'] = fields.get('benih konflik', '')
            current_prov['formed'] = fields.get('dibentuk', '')
            continue
        # kingdom headers / other lines: leave current province intact
    return [provinces[c] for c in order]


def parse_factions(lines):
    """Section 23.2 table: who wants what."""
    start = next(i for i, l in enumerate(lines) if l.startswith('### 23.2'))
    end = next(i for i, l in enumerate(lines) if i > start and l.startswith('### 23.3'))
    out = []
    for l in lines[start:end]:
        if not l.startswith('|') or set(l.replace('|', '').replace('-', '').strip()) == set():
            continue
        c = split_row(l)
        if len(c) >= 4 and not c[0].lower().startswith('pihak'):
            out.append({
                'faction': clean(c[0]),
                'wants': clean(c[1]),
                'hidden': clean(c[2]),
                'cannot': clean(c[3]),
            })
    return out


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC
    lines = open(src, encoding='utf-8').read().split('\n')
    empires, kingdoms = parse_empires_and_kingdoms(lines)
    provinces = parse_atlas(lines)
    factions = parse_factions(lines)

    # attach provinces to kingdoms
    by_kingdom = {}
    for p in provinces:
        kcode = p['code'].split('-')[0]
        by_kingdom.setdefault(kcode, []).append(p['code'])
    for k in kingdoms:
        k['provinces'] = by_kingdom.get(k['code'], [])
        k['provinceCount'] = len(k['provinces'])
        k['kabupatenCount'] = sum(len(next(p for p in provinces if p['code'] == pc)['kabupaten']) for pc in k['provinces'])

    world = {
        'meta': {
            'startYear': 742,
            'startMonth': 1,
            'startDay': 1,
            'daysInYear': 360,
            'closingDays': 5,
            'leapYear': 744,
            'canonical': {'empires': 3, 'kingdoms': 15, 'provinces': 45, 'kabupaten': 135, 'kecamatan': 405, 'desa': 1215},
        },
        'empires': empires,
        'kingdoms': kingdoms,
        'provinces': provinces,
        'factions': factions,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('// Generated by tools/parse_world.py from the Three-Meterai source document.\n')
        f.write('window.TM_WORLD = ')
        json.dump(world, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')

    kec_count = sum(len(k['kecamatan']) for p in provinces for k in p['kabupaten'])
    desa_count = sum(len(d['desa']) for p in provinces for k in p['kabupaten'] for d in k['kecamatan'])
    print('empires', len(empires), 'kingdoms', len(kingdoms), 'provinces', len(provinces),
          'kabupaten', sum(len(p['kabupaten']) for p in provinces),
          'kecamatan', kec_count, 'desa', desa_count, 'factions', len(factions))
    print('sample province:', json.dumps(provinces[0], ensure_ascii=False)[:600])


if __name__ == '__main__':
    main()
