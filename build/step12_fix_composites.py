"""Step 12 (v1.2.2 / font 1.202): repair 15 composite glyphs of the v1.2.0 font and set the version.

v1.2.0's step 9 reordered the glyphs while some composites were still in compact (undecoded) form;
fontTools resolves a compact composite's component IDs against the glyph order current when it is
first decoded, so 15 composites (6 Khmer, 9 Myanmar, from MiSans via v1.1.1) ended up pointing at
Han Ext B glyphs. data/composite_fix_v122.json lists each broken glyph with the component it had in
v1.1.1 (matched by decomposed outline). Nothing else changes; step4's Target now decodes every glyph
on load, so rebuilds no longer hit this.

usage: python step12_fix_composites.py "PingFang-SF Medium.ttf"(v1.2.0) OUT.ttf
"""
import hashlib, json, os, re, sys
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = '1.202'
V120_SHA256 = 'bed268cbc22cee04ee92261718170eeecda358f6b949a83a04e59628496c59a4'


def main(inp, outp):
    h = hashlib.sha256(open(inp, 'rb').read()).hexdigest()
    if h != V120_SHA256:
        sys.exit('input is not the signed v1.2.0 font (sha256 %s)' % h)
    fix = json.load(open(os.path.join(HERE, 'data', 'composite_fix_v122.json')))['fix']
    f = TTFont(inp, recalcBBoxes=False, recalcTimestamp=False)
    glyf, hmtx, vmtx = f['glyf'], f['hmtx'], f['vmtx']
    for g in f.getGlyphOrder():
        glyf[g]
    vorg = f['VORG'].defaultVertOriginY
    for g, comps in fix.items():
        gl = glyf[g]
        assert gl.isComposite() and len(gl.components) == len(comps), g
        for c, (bad, good) in zip(gl.components, comps):
            assert c.glyphName == bad, (g, c.glyphName, bad)
            c.glyphName = good
        gl.recalcBounds(glyf)
        hmtx.metrics[g] = (hmtx.metrics[g][0], gl.xMin)
        vmtx.metrics[g] = (vmtx.metrics[g][0], vorg - gl.yMax)
    f['head'].fontRevision = float(VERSION)
    for r in f['name'].names:
        s = r.toUnicode()
        n = s.replace(';1.200;', ';%s;' % VERSION).replace('Version 1.200', 'Version ' + VERSION).replace('v1.2.0', 'v1.2.2')
        if n != s:
            r.string = n
    if 'DSIG' in f:
        f['DSIG'].usFlag = 1; f['DSIG'].usNumSigs = 0; f['DSIG'].signatureRecords = []
    f.save(outp)
    print('fixed %d composites -> %s' % (len(fix), outp))


if __name__ == '__main__':
    main(*sys.argv[1:3])
