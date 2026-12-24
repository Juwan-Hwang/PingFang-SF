"""Step 11 (v1.2.1; font version now 1.202 / v1.2.2): mainland (SC) glyph edition of a built PingFang SF font.

usage: python step11_sc.py IN.ttf OUT.ttf FAMILY_EN FAMILY_ZHS FAMILY_ZHT PSFAMILY
       (font version is set to 1.202 / v1.2.2; an empty DSIG placeholder with flags=1 is kept for signing)
       PFSF_PF_TTC = PingFangUI.tahoe.26.4.1.wght.wdth.ttc (ACT-02/PingFangUI-VF 21.4d1e1)

All faces of PingFang UI share one glyph set; the SC face's cmap points 9,383 code points at
mainland forms where the TC face (this font's base) points at Taiwan forms. For every such
code point whose glyph in IN is still PingFang UI's TC glyph, the SC glyph (outline, gvar,
advance) is used instead: an identical glyph already in the font is reused, otherwise it is
added. The TC glyphs that are no longer reachable are pruned. If the result exceeds 65,535
glyphs, the lowest-frequency code points of fill tranche 70 (Han Ext B-J, data/fillplan.json)
are removed from the end, one glyph each. Families are renamed so the SC edition installs
beside the TC one. Taiwan/HK/JA locl forms of the swapped characters are not kept (no room).
"""
import json, os, re, sys, time
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
LIMIT = 65535
T0 = time.time()


def log(*a):
    print('[step11 %6.1fs]' % (time.time() - T0), *a, flush=True)


def rank70_tail(cmap):
    plan = json.load(open(os.path.join(HERE, 'data', 'fillplan.json')))
    t = [t for t in plan['tranches'] if t['rank'] == 70][0]
    srcs = t['sources'] if isinstance(t['sources'], dict) else eval(t['sources'])
    cps = [int(c, 16) for v in srcs.values() for c in v]
    return [c for c in reversed(cps) if c in cmap]


def rename(f, fam_en, fam_zhs, fam_zht, psfam):
    """Replace the font's current family names (name ID 1 per language, PS prefix of ID 6)."""
    name = f['name']
    cur = {0x409: name.getName(1, 3, 1, 0x409).toUnicode(),
           0x804: name.getName(1, 3, 1, 0x804).toUnicode(),
           0x404: name.getName(1, 3, 1, 0x404).toUnicode()}
    cur_ps = name.getName(6, 3, 1, 0x409).toUnicode().split('-')[0]
    pairs = [(cur_ps, psfam), (cur[0x409], fam_en), (cur[0x804], fam_zhs), (cur[0x404], fam_zht)]
    for r in name.names:
        s = r.toUnicode()
        n = s
        for a, b in pairs:
            if a in n and b not in n:
                n = n.replace(a, b)
        if n != s:
            r.string = n


VERSION = '1.202'


def set_version(f):
    f['head'].fontRevision = float(VERSION)
    for r in f['name'].names:
        s = r.toUnicode()
        n = re.sub(r'1\.20\d', VERSION, s); n = re.sub(r'v1\.2\.\d', 'v1.2.2', n)
        if n != s:
            r.string = n
    if 'DSIG' not in f:
        from fontTools.ttLib import newTable
        d = newTable('DSIG'); d.ulVersion = 1; d.usNumSigs = 0; d.signatureRecords = []
        f['DSIG'] = d
    f['DSIG'].usFlag = 1     # signtool hashes with flags=1 (see font-dsig-signer README)


def main(inp, outp, fam_en, fam_zhs, fam_zht, psfam):
    from step4_integrate import Target, ghash
    from step8_cleanup import unmap, prune
    from step6_notdef_metrics import recalc_metrics
    from fontTools.varLib.hvar import add_HVAR
    pf_path = os.environ['PFSF_PF_TTC']
    sc, tc = TTFont(pf_path, fontNumber=0), TTFont(pf_path, fontNumber=1)
    cs, ct = sc.getBestCmap(), tc.getBestCmap()
    diff = sorted(c for c in ct if c in cs and sc.getGlyphID(cs[c]) != tc.getGlyphID(ct[c]))

    f = TTFont(inp, recalcBBoxes=False, recalcTimestamp=False)
    cm0 = dict(f.getBestCmap())
    n0 = len(f.getGlyphOrder())
    cps = [c for c in diff if c in cm0 and ghash(f, cm0[c]) == ghash(tc, ct[c])]
    log('SC/TC differ on %d cps; %d still use the PingFang UI TC glyph here' % (len(diff), len(cps)))
    sc_hash = {c: ghash(sc, cs[c]) for c in cps}
    unmap(f, cps)
    prune(f)
    n1 = len(f.getGlyphOrder())
    log('unmapped; glyphs %d -> %d' % (n0, n1))
    del f['HVAR']; add_HVAR(f)
    tmp = outp + '.pruned.ttf'
    f.save(tmp)

    target = Target(tmp)
    for tag in target.f.keys():   # decompile everything now: the glyph order changes below
        if tag != 'GlyphOrder':
            target.f[tag]
    th = target.hashes()
    new_for, reused, added = {}, 0, 0
    comps = 0
    for c in cps:
        g = cs[c]
        h = sc_hash[c]
        if h in th and th[h]:
            target.add_cmap(c, th[h][0]); reused += 1
            continue
        if g not in new_for:
            if sc['glyf'][g].isComposite():
                comps += 1
                for comp in sc['glyf'][g].components:
                    ch = ghash(sc, comp.glyphName)
                    if comp.glyphName not in new_for and not th.get(ch):
                        n = target.unique('sc.' + comp.glyphName)
                        new_for[comp.glyphName] = n
                        target.put_glyph(n, sc, comp.glyphName, {}, True)
                        th[ch] = [n]; added += 1
                cmap_names = {comp.glyphName: (new_for.get(comp.glyphName) or th[ghash(sc, comp.glyphName)][0])
                              for comp in sc['glyf'][g].components}
            else:
                cmap_names = {}
            n = target.unique('sc.' + g)
            target.put_glyph(n, sc, g, cmap_names, True)
            new_for[g] = n
            th[h] = [n]; added += 1
        target.add_cmap(c, new_for[g])
    log('mapped %d cps: %d reuse an existing glyph, %d glyphs added (%d composite); total %d'
        % (len(cps), reused, added, comps, len(target.go)))

    over = len(target.go) - LIMIT
    dropped = []
    if over > 0:
        # one glyph per Han Ext B code point; re-prune after unmapping
        dropped = rank70_tail(target.cmap)[:over]
        log('over by %d: dropping %d lowest-frequency Ext-B code points (fill rank 70)' % (over, len(dropped)))
    f = target.f
    f.setGlyphOrder(target.go)
    target.glyf.glyphOrder = target.go
    for g in target.changed:
        target.glyf[g].recalcBounds(target.glyf)
    del f['HVAR']            # rebuilt below; the decoded copy has no entries for the added glyphs
    if dropped:
        unmap(f, dropped)
        for c in dropped:
            target.cmap.pop(c, None)
        prune(f)
    # glyph order: as step 9, by first mapped code point (keeps cmap format 4 small)
    go = f.getGlyphOrder()
    cm = f.getBestCmap()
    seen, order = {'.notdef'}, ['.notdef']
    for c in sorted(cm):
        g = cm[c]
        if g not in seen:
            seen.add(g); order.append(g)
    order += [g for g in go if g not in seen]
    f.setGlyphOrder(order)
    f['glyf'].glyphOrder = order
    assert len(order) <= LIMIT, len(order)
    add_HVAR(f)
    recalc_metrics(f)
    set_version(f)
    rename(f, fam_en, fam_zhs, fam_zht, psfam)
    f.save(outp)
    os.remove(tmp)
    rep = {'in': inp, 'sc_cps': len(cps), 'reused': reused, 'added': added, 'dropped_ext_b': len(dropped),
           'glyphs_out': len(order), 'codepoints_out': len(cm)}
    json.dump(rep, open(outp + '.step11.json', 'w'), indent=1)
    log('saved', outp, rep)


if __name__ == '__main__':
    main(*sys.argv[1:])
