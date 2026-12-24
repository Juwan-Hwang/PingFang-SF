"""Step 10 (v1.2.1, font version now 1.202 / v1.2.2; PingFang SF Apple edition): use Apple's own fonts (macOS 27.2.1) wherever Apple has one.

usage: python step10_apple.py IN.ttf OUT.ttf [WORKDIR]
       PFSF_APPLE_SRC = directory holding the Apple fonts listed in data/apple_sources.sha256

For every script below, each code point the target maps whose script matches *and* that the
Apple font also maps is moved to the Apple font: the code point is unmapped from the target,
the glyphs no longer reachable are pruned (step 8's prune), and an Apple "part" built by
fill_parts.py is appended with step 9's machinery (outlines, gvar, layout registered under
the script's OpenType tags). Code points Apple does not cover keep their current glyphs and
layout. Variable Apple sources (SF Arabic, SF India, SF Armenian/Georgian, Thonburi UI) stay
variable on the target's wght axis; the static families (Khmer/Lao Sangam,
Noto Sans Myanmar, Apple SD Gothic Neo, Hiragino Sans) are not point-compatible across
weights, so one face matching PingFang Medium is used and those scripts are static.
"""
import re
import json, os, sys, time
from fontTools.ttLib import TTFont
from fontTools import unicodedata as ud

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
VERSION = '1.202'
LIMIT = 65535
T0 = time.time()


def log(*a):
    print('[step10 %6.1fs]' % (time.time() - T0), *a, flush=True)


def shs_cps():
    return [int(l.split('\t')[0][2:], 16) for l in open(os.path.join(HERE, 'data', 'shs_vf_glyphs.tsv'))
            if l.startswith('U+')]


# Not used: Kailasa (Tibetan) has no GSUB at all and Sinhala Sangam MN's GSUB lacks the ZWJ
# conjuncts (ශ්‍රී) -- both shape only through AAT morx on Apple platforms, so on Windows/Linux
# they would render broken stacks; Tibetan keeps MiSans and Sinhala keeps Noto Sans Sinhala.
# (id, ud.script or 'SHS', source file, face, wmap, OpenType scripts, features)
PARTS = [
    ('apple_SFArabic',   'Arab', 'SFArabic.ttf',          0, 'sf',     ['arab'],          None),
    ('apple_SFBangla',   'Beng', 'SFIndia.ttc',           0, 'sf',     ['bng2', 'beng'],  None),
    ('apple_SFDeva',     'Deva', 'SFIndia.ttc',           1, 'sf',     ['dev2', 'deva'],  None),
    ('apple_SFGujarati', 'Gujr', 'SFIndia.ttc',           2, 'sf',     ['gjr2', 'gujr'],  None),
    ('apple_SFGurmukhi', 'Guru', 'SFIndia.ttc',           3, 'sf',     ['gur2', 'guru'],  None),
    ('apple_SFKannada',  'Knda', 'SFIndia.ttc',           4, 'sf',     ['knd2', 'knda'],  None),
    ('apple_SFMalayalam','Mlym', 'SFIndia.ttc',           5, 'sf',     ['mlm2', 'mlym'],  None),
    ('apple_SFOdia',     'Orya', 'SFIndia.ttc',           6, 'sf',     ['ory2', 'orya'],  None),
    ('apple_SFTamil',    'Taml', 'SFIndia.ttc',           7, 'sf',     ['tml2', 'taml'],  None),
    ('apple_SFTelugu',   'Telu', 'SFIndia.ttc',           8, 'sf',     ['tel2', 'telu'],  None),
    ('apple_ThonburiUI', 'Thai', 'ThonburiUI.ttc',        0, 'sf',     ['thai'],          None),
    ('apple_KhmerSangam','Khmr', 'KhmerSangamMN.ttf',     0, 'static', ['khmr'],          None),
    ('apple_LaoSangam',  'Laoo', 'LaoSangamMN.ttf',       0, 'static', ['lao '],          None),
    ('apple_NotoMyanmar','Mymr', 'NotoSansMyanmar.ttc',   5, 'static', ['mym2', 'mymr'],  None),
    # Noto Sans Myanmar is kept exactly as Apple ships it: real text reaches 1004/-537, past
    # PingFang's -340 descent, so lines overlap at tight line-height -- the same as Apple's own
    # file under any fixed CSS line-height (decided 2026-12-22).
    ('apple_SFArmenian', 'Armn', 'SFArmenian.ttf',        0, 'sf',     ['armn'],          None),
    ('apple_SFGeorgian', 'Geor', 'SFGeorgian.ttf',        0, 'sf',     [],                None),
    ('apple_SDGothicNeo','Hang', 'AppleSDGothicNeo.ttc',  2, 'static', [],                None),
    ('apple_HiraginoW4', 'SHS',  'HiraginoSans-W4.ttc',   0, 'static', ['hani', 'kana'],  ['vert', 'vrt2']),
]


PART_OPTS = {}  # per-part fill_parts options (scale, yshift); none used


def make_specs(cmap, src_root):
    shs = set(shs_cps())
    specs, taken = [], set()
    for pid, sc, fn, face, wmap, scripts, feats in PARTS:
        src = TTFont(os.path.join(src_root, fn), fontNumber=face, lazy=True)
        scm = src.getBestCmap()
        if sc == 'SHS':
            want = [c for c in cmap if c in shs]
        else:
            want = [c for c in cmap if ud.script(c) == sc]
        cps = sorted(c for c in want if c in scm and c not in taken)
        taken.update(cps)
        s = {'id': pid, 'src': fn, 'face': face, 'wmap': wmap, 'scripts': scripts, 'cps': cps,
             'script': sc, 'kept_old': len(want) - len(cps)}
        if feats:
            s['features'] = feats
        s.update(PART_OPTS.get(pid, {}))
        specs.append(s)
        log('%-20s %-4s %5d of %5d cps -> Apple, %d keep current source' % (pid, sc, len(cps), len(want), len(want) - len(cps)))
    return specs


def trim_cps(cmap):
    """Code points of the v1.2 fill tranches removed to make room (data/apple_trim.json)."""
    trim = json.load(open(os.path.join(HERE, 'data', 'apple_trim.json')))
    plan = json.load(open(os.path.join(HERE, 'data', 'fillplan.json')))
    out = []
    for t in plan['tranches']:
        if not t['in_plan']:
            continue
        srcs = t['sources'] if isinstance(t['sources'], dict) else eval(t['sources'])
        cps = [int(c, 16) for v in srcs.values() for c in v]
        n = trim['trim_tail'].get(str(t['rank']))
        if t['rank'] in trim['drop_ranks']:
            sel = cps
        elif n:
            assert len(srcs) == 1, t['rank']
            sel = cps[len(cps) - n:]
        else:
            continue
        sel = [c for c in sel if c in cmap]
        log('drop rank %d %-28s %4d cps' % (t['rank'], t['category'], len(sel)))
        out += sel
    return out


def main(inp, outp, work=None):
    work = work or os.path.join(HERE, '..', 'build_work', 'apple')
    os.makedirs(work, exist_ok=True)
    src_root = os.environ['PFSF_APPLE_SRC']
    os.environ['PFSF_FILL_SRC'] = src_root
    import fill_parts
    fill_parts.SRC_ROOT = src_root
    from step8_cleanup import unmap, prune
    from step6_notdef_metrics import recalc_metrics

    f = TTFont(inp, recalcBBoxes=False, recalcTimestamp=False)
    n0, cm0 = len(f.getGlyphOrder()), dict(f.getBestCmap())
    specs = make_specs(cm0, src_root)
    json.dump({'plan': specs}, open(os.path.join(work, 'apple_specs.json'), 'w'), indent=1)
    # 1. unmap + prune
    allcps = [c for s in specs for c in s['cps']]
    dropped = trim_cps(cm0)
    assert not set(dropped) & set(allcps)
    unmap(f, allcps + dropped)
    from fontTools.varLib.hvar import add_HVAR
    prune(f)
    n1 = len(f.getGlyphOrder())
    log('unmapped %d cps; glyphs %d -> %d (%d freed)' % (len(allcps), n0, n1, n0 - n1))
    del f['HVAR']; add_HVAR(f)
    pruned = os.path.join(work, 'pruned.ttf')
    f.save(pruned)
    # 2. parts
    parts_dir = os.path.join(work, 'parts')
    report = {'glyphs_in': n0, 'glyphs_pruned': n1, 'dropped_cps': len(dropped), 'parts': []}
    for s in specs:
        if not s['cps']:
            continue
        if not os.path.exists(os.path.join(parts_dir, s['id'] + '.json')) or os.environ.get('FORCE') == '1':
            fill_parts.build_part(s, parts_dir)
    # 3. integrate (step 9's machinery)
    from step4_integrate import Target, integrate
    from layout_merge import LayoutMerger, translate_tables
    from step9_fill import dflt_as_script
    target = Target(pruned)
    f = target.f
    f.recalcBBoxes = False
    for tag in f.keys():
        if tag != 'GlyphOrder':
            f[tag]
    merger = LayoutMerger(axis_count=len(f['fvar'].axes))
    merger.add_source(translate_tables(f, {g: g for g in target.go}), fv_conditions_fn=lambda c: c)
    for s in specs:
        if not s['cps']:
            continue
        pid = s['id']
        P = TTFont(os.path.join(parts_dir, pid + '.ttf'))
        name_map, modes = {}, {}
        for g in P.getGlyphOrder():
            if g == '.notdef':
                name_map[g], modes[g] = '.notdef', 'keep'
                continue
            n = target.unique('%s.%s' % (pid, g))
            target.names.add(n)
            name_map[g], modes[g] = n, 'new'
        integrate(target, P, name_map, modes, pid)
        added = 0
        for cp, g in sorted(P.getBestCmap().items()):
            if cp in set(s['cps']) and cp not in target.cmap:
                target.add_cmap(cp, name_map[g]); added += 1
        if s.get('scripts'):
            tabs = translate_tables(P, name_map)
            dflt_as_script(tabs, s['scripts'])
            merger.add_source(tabs, scripts_filter=s['scripts'], override_classes=False)
        info = json.load(open(os.path.join(parts_dir, pid + '.json')))
        report['parts'].append({'id': pid, 'script': s['script'], 'src': s['src'], 'face': s['face'],
                                'glyphs': len(P.getGlyphOrder()) - 1, 'codepoints': added,
                                'kept_old_source': s['kept_old'], 'variable': info['variable']})
        log('   %s: +%d glyphs, +%d cps, total %d' % (pid, len(P.getGlyphOrder()) - 1, added, len(target.go)))
    if len(target.go) > LIMIT:
        log('OVER LIMIT by %d glyphs' % (len(target.go) - LIMIT))
        sys.exit(3)
    seen, order = {'.notdef'}, ['.notdef']
    for cp in sorted(target.cmap):
        g = target.cmap[cp]
        if g not in seen:
            seen.add(g); order.append(g)
    order += [g for g in target.go if g not in seen]
    target.go = order
    f.setGlyphOrder(target.go)
    target.glyf.glyphOrder = target.go
    merger.build(f)
    log('layout merged: GSUB lookups', len(f['GSUB'].table.LookupList.Lookup),
        'GPOS lookups', len(f['GPOS'].table.LookupList.Lookup))
    for g in target.changed:
        target.glyf[g].recalcBounds(target.glyf)
    vorg = f['VORG'].defaultVertOriginY
    for g in target.changed:
        gl = target.glyf[g]
        target.vmtx.metrics[g] = (1000, (vorg - gl.yMax) if gl.numberOfContours != 0 else 0)
        adv = target.hmtx.metrics[g][0]
        target.hmtx.metrics[g] = (adv, getattr(gl, 'xMin', 0) if gl.numberOfContours != 0 else 0)
    del f['HVAR']; add_HVAR(f)
    f['OS/2'].recalcUnicodeRanges(f)
    recalc_metrics(f)
    set_names(f)
    if 'DSIG' not in f:      # empty placeholder for signing (prune drops it)
        from fontTools.ttLib import newTable
        d = newTable('DSIG'); d.ulVersion = 1; d.usNumSigs = 0; d.signatureRecords = []
        f['DSIG'] = d
    f['DSIG'].usFlag = 1
    report['glyphs_out'] = len(target.go)
    report['codepoints_out'] = len(target.cmap)
    report['codepoints_in'] = len(cm0)
    f.save(outp)
    json.dump(report, open(outp + '.step10.json', 'w'), indent=1, ensure_ascii=False)
    log('saved', outp, os.path.getsize(outp), 'glyphs', len(target.go), 'cps', len(target.cmap))


APPLE_LIST_EN = ('SF Arabic, SF India, Thonburi UI, Khmer Sangam MN, Lao Sangam MN, Noto Sans Myanmar, '
                 'SF Armenian, SF Georgian, Apple SD Gothic Neo, Hiragino Sans')
COPY = {
    0x409: (' v1.2.1: wherever macOS 27.2.1 ships a font for the script, its glyphs are taken from Apple\'s copy: '
            'SF Arabic, SF India, SF Armenian, SF Georgian, Thonburi UI (c) Apple Inc.; Khmer Sangam MN, Lao Sangam MN '
            '(c) 2010 Murasu Systems; Apple SD Gothic Neo (c) 2014 Sandoll Communications; Hiragino Sans '
            '(c) 1993-2019 SCREEN Graphic Solutions; Noto Sans Myanmar (c) 2015 Google Inc. (as shipped in macOS).'),
    0x804: (' v1.2.1：凡 macOS 27.2.1 自带该文字字体的，改用苹果所带字体：SF Arabic、SF India、SF Armenian、SF Georgian、'
            'Thonburi UI © Apple Inc.；Khmer Sangam MN、Lao Sangam MN © 2010 Murasu Systems；Apple SD Gothic Neo © 2014 Sandoll；冬青黑体 Hiragino Sans '
            '© 1993-2019 SCREEN Graphic Solutions；Noto Sans Myanmar © 2015 Google（macOS 所带版本）。'),
}
COPY[0x404] = (COPY[0x804].replace('凡', '凡').replace('改用苹果所带字体', '改用蘋果所帶字型').replace('综合研究所', '綜合研究所')
               .replace('冬青黑体', '冬青黑體').replace('所带版本', '所帶版本'))


def set_names(f):
    f['head'].fontRevision = float(VERSION)
    for n in list(f['name'].names):
        s = n.toUnicode()
        if n.nameID == 3:
            n.string = re.sub(r';1\.20\d;', ';%s;' % VERSION, s)
        elif n.nameID == 5:
            n.string = ('Version %s; PingFang SF Apple v1.2.2, merged from PingFang UI 21.4d1e1, SF Pro, Apple fonts of macOS 27.2.1 '
                        '(%s), MiSans, Source Han Sans, TH-Hak, Pretendard, Plangothic, New York, SF Mono, Kefa, Apple Symbols, '
                        'Segoe UI Symbol, STIX Two, Noto' % (VERSION, APPLE_LIST_EN))
        elif n.nameID == 0 and n.platformID == 3 and n.langID in COPY and 'v1.2.1' not in s:
            n.string = s + COPY[n.langID]
    # separate family so it installs beside PingFang SF
    from step11_sc import rename
    rename(f, 'PingFang SF Apple', '苹方SF Apple', '蘋方SF Apple', 'PingFangSFApple')


if __name__ == '__main__':
    main(*sys.argv[1:])
