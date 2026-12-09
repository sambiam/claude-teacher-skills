"""Click-to-reveal entrance animations.

python-pptx has no animation support, so this writes the <p:timing> tree by
hand. Used for the backup questions on a check-for-understanding slide: the
class sees one question, and the next one only exists if they need it.

Each id in `shape_ids` becomes its own click. Entrance effects hide the shape
until its click arrives, so nothing else is needed to keep them off screen.
"""
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'

_APPEAR = 1          # presetID for the "Appear" entrance effect


def _click_group(ids, base):
    """One click revealing every shape in `ids` at once."""
    sets = ""
    n = base + 3
    for sid in ids:
        sets += (
            f'<p:set><p:cBhvr><p:cTn id="{n}" dur="1" fill="hold">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
            f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>style.visibility</p:attrName>'
            f'</p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="visible"/></p:to></p:set>')
        n += 1
    return (
        f'<p:par><p:cTn id="{base}" fill="hold">'
        f'<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
        f'<p:childTnLst>'
        f'<p:par><p:cTn id="{base + 1}" fill="hold">'
        f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
        f'<p:par><p:cTn id="{base + 2}" presetID="{_APPEAR}" presetClass="entr" '
        f'presetSubtype="0" fill="hold" grpId="0" nodeType="clickEffect">'
        f'<p:stCondLst><p:cond delay="0"/></p:stCondLst>'
        f'<p:childTnLst>{sets}</p:childTnLst></p:cTn></p:par>'
        f'</p:childTnLst></p:cTn></p:par>'
        f'</p:childTnLst></p:cTn></p:par>'), n


def click_reveal(slide, *groups):
    """click_reveal(slide, [id1], [id2, id3]) -> two clicks, second reveals two.

    Replaces any existing timing on the slide.
    """
    groups = [g if isinstance(g, (list, tuple)) else [g] for g in groups if g]
    if not groups:
        return
    body, base = "", 4
    for g in groups:
        xml, base = _click_group(list(g), base)
        body += xml

    timing = parse_xml(
        f'<p:timing {P}><p:tnLst>'
        f'<p:par><p:cTn id="1" dur="indefinite" restart="never" '
        f'nodeType="tmRoot"><p:childTnLst>'
        f'<p:seq concurrent="1" nextAc="seek">'
        f'<p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        f'<p:childTnLst>{body}</p:childTnLst></p:cTn>'
        f'<p:prevCondLst><p:cond evt="onPrev" delay="0">'
        f'<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        f'<p:nextCondLst><p:cond evt="onNext" delay="0">'
        f'<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        f'</p:seq></p:childTnLst></p:cTn></p:par>'
        f'</p:tnLst></p:timing>')

    sld = slide._element
    for old in sld.findall(qn("p:timing")):
        sld.remove(old)
    # <p:timing> must follow <p:cSld> and <p:clrMapOvr>
    sld.append(timing)
    return timing
