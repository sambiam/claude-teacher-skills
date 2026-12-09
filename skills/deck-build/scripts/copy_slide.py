"""Copy whole slides between PowerPoint files, keeping images and formatting.

python-pptx has no built-in slide copy. This module adds one. It is used to
build a lesson deck by lifting a proven slide pattern out of an exemplar deck
and then editing its text, rather than rebuilding the layout from scratch and
hoping it lands in the same place.

Two functions matter:

    copy_slide(src_slide, dest_prs, layout=None)   -> new slide in dest_prs
    clone_slide(prs, slide, index=None)            -> duplicate within one deck

Both preserve pictures, groups, tables, connectors and equation runs by deep
copying the shape XML and remapping every relationship id that the copied XML
refers to. Chart and OLE parts are copied as parts too, so calculator
screenshots and pasted equations survive.

Layout choice: if you don't pass a layout, the destination layout is matched
by name against the source slide's layout, falling back to the first layout
whose placeholder set covers the source's placeholders, and finally to the
first layout in the deck. Matching by name matters because these decks share a
Google Slides theme family, so 'Section header' in one file means the same
thing in another, and placeholder inheritance (title font, size, colour) only
works when the placeholder finds a same-idx partner on the layout.
"""

from __future__ import annotations

import copy
import io
import posixpath
import re

from pptx import Presentation
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn

_IMAGE_RELTYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
)

# Attributes anywhere in slide XML that hold a relationship id.
_REL_ATTRS = (
    qn("r:embed"),
    qn("r:id"),
    qn("r:link"),
    qn("r:pict"),
    qn("r:dm"),
    qn("r:lo"),
    qn("r:qs"),
    qn("r:cs"),
)


def _iter_rel_attrs(element):
    """Yield (element, attribute_name) for every r:* reference in the tree."""
    for el in element.iter():
        for attr in _REL_ATTRS:
            if attr in el.attrib:
                yield el, attr


def _next_partname(package, template):
    """Find a free part name like '/ppt/media/image%d.png' in this package."""
    used = {part.partname.lower() for part in package.iter_parts()}
    n = 1
    while (template % n).lower() in used:
        n += 1
    return PackURI(template % n)


# Relationship types that point back up the tree. Following them would drag the
# entire source deck across and recurse forever, because a notes slide relates
# back to its slide, which relates back to its notes slide.
_SKIP_RELTYPES = ("/slideLayout", "/slideMaster", "/slide", "/notesMaster",
                  "/presentation", "/theme")


def _clone_part(src_part, dest_package, memo=None):
    """Copy a part's bytes into dest_package under a fresh, non-colliding name.

    Relating a source package's Part object directly into another package keeps
    its original part name, so two files called /ppt/media/image2.png end up in
    one archive and the whole deck fails to open. Cloning the blob under a new
    name is what makes cross-deck slide copying safe.

    Image parts are deduplicated by their bytes, so copying twenty slides that
    all show the same mini-whiteboard graphic does not produce twenty copies.
    """
    memo = {} if memo is None else memo
    key = id(src_part)
    if key in memo:
        return memo[key]

    blob = src_part.blob

    if str(src_part.partname).startswith("/ppt/media/"):
        for part in dest_package.iter_parts():
            if str(part.partname).startswith("/ppt/media/") and part.blob == blob:
                memo[key] = part
                return part

    ext = posixpath.splitext(str(src_part.partname))[1] or ".bin"
    directory = posixpath.dirname(str(src_part.partname))
    stem = re.sub(r"\d+$", "", posixpath.splitext(
        posixpath.basename(str(src_part.partname)))[0]) or "part"
    partname = _next_partname(dest_package, f"{directory}/{stem}%d{ext}")

    cloned = Part(partname, src_part.content_type, dest_package, blob)
    memo[key] = cloned

    # Parts can reference further parts — a chart references its workbook, an
    # OLE object references its preview image. Follow those edges so nothing
    # dangles, but never follow a reference back up to a slide or master.
    for rel in src_part.rels.values():
        if any(rel.reltype.endswith(skip) for skip in _SKIP_RELTYPES):
            continue
        if rel.is_external:
            cloned.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref)
        else:
            cloned.relate_to(
                _clone_part(rel.target_part, dest_package, memo), rel.reltype
            )

    return cloned


def _pick_layout(src_slide, dest_prs):
    src_name = src_slide.slide_layout.name
    for layout in dest_prs.slide_layouts:
        if layout.name == src_name:
            return layout

    # Fall back on a layout that carries at least the same placeholder types,
    # so inherited title formatting still resolves.
    src_types = {ph.placeholder_format.type for ph in src_slide.placeholders}
    if src_types:
        best, best_score = None, -1
        for layout in dest_prs.slide_layouts:
            types = {ph.placeholder_format.type for ph in layout.placeholders}
            score = len(src_types & types)
            if score > best_score:
                best, best_score = layout, score
        if best is not None:
            return best

    return dest_prs.slide_layouts[0]


def copy_slide(src_slide, dest_prs, layout=None):
    """Copy src_slide into dest_prs and return the new slide.

    The new slide is appended at the end; use move_slide() to reposition it.
    """
    layout = layout or _pick_layout(src_slide, dest_prs)
    dest_slide = dest_prs.slides.add_slide(layout)

    # python-pptx names a new slide part from the slide *count*, not from the
    # highest index in use. In a deck that has had slides deleted, that
    # collides with a surviving part and the saved file will not open. Rename
    # defensively rather than requiring callers to prune in a particular order.
    package = dest_slide.part.package
    existing = {
        str(p.partname).lower()
        for p in package.iter_parts()
        if p is not dest_slide.part
    }
    if str(dest_slide.part.partname).lower() in existing:
        dest_slide.part.partname = _next_partname(package, "/ppt/slides/slide%d.xml")

    # Drop the empty placeholders the layout supplied. The source slide brings
    # its own, and leaving both produces stacked ghost prompts on the slide.
    for shape in list(dest_slide.shapes):
        shape._element.getparent().remove(shape._element)

    rel_map = {}
    memo = {}
    for rel_id, rel in src_slide.part.rels.items():
        if any(rel.reltype.endswith(skip) for skip in _SKIP_RELTYPES):
            continue
        if rel.reltype.endswith("/notesSlide"):
            continue  # handled below, so the copy relates to its own notes part
        if rel.is_external:
            new_id = dest_slide.part.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref)
        else:
            cloned = _clone_part(rel.target_part, dest_slide.part.package, memo)
            new_id = dest_slide.part.relate_to(cloned, rel.reltype)
        rel_map[rel_id] = new_id

    spTree = dest_slide.shapes._spTree
    for shape in src_slide.shapes:
        new_el = copy.deepcopy(shape._element)
        for el, attr in _iter_rel_attrs(new_el):
            old = el.get(attr)
            if old in rel_map:
                el.set(attr, rel_map[old])
        spTree.append(new_el)

    # Speaker notes carry the teacher's timing and misconception cues, which is
    # usually the most valuable part of a proven slide.
    if src_slide.has_notes_slide:
        src_text = src_slide.notes_slide.notes_text_frame.text
        if src_text.strip():
            dest_slide.notes_slide.notes_text_frame.text = src_text

    return dest_slide


def clone_slide(prs, slide, index=None):
    """Duplicate a slide inside one deck, optionally inserting at index.

    This is the workhorse for building a variation sequence: make the first
    slide of an NPPPN or minimal-difference run properly, then clone it once
    per example and change only the mathematics.
    """
    new_slide = copy_slide(slide, prs, slide.slide_layout)
    if index is not None:
        move_slide(prs, new_slide, index)
    return new_slide


def move_slide(prs, slide, index):
    """Move an existing slide to a new zero-based position."""
    sldIdLst = prs.slides._sldIdLst
    target = None
    # Locate by matching the slide part through the presentation's rels.
    for sldId in list(sldIdLst):
        if prs.part.related_part(sldId.rId) is slide.part:
            target = sldId
            break
    if target is None:
        raise ValueError("slide is not part of this presentation")
    sldIdLst.remove(target)
    sldIdLst.insert(index, target)


def delete_slide(prs, slide):
    """Remove a slide from the deck."""
    sldIdLst = prs.slides._sldIdLst
    for sldId in list(sldIdLst):
        if prs.part.related_part(sldId.rId) is slide.part:
            prs.part.drop_rel(sldId.rId)
            sldIdLst.remove(sldId)
            return
    raise ValueError("slide is not part of this presentation")


def drop_named(slide, *names):
    """Delete the shapes called `names` from a copied slide (pictures that belonged to the
    source lesson, such as a meme or a padlock). Returns how many were removed; raises if a
    name is not on the slide, so a renamed shape is noticed rather than silently kept."""
    found = 0
    for name in names:
        hits = [sh for sh in slide.shapes if sh.name == name]
        if not hits:
            raise KeyError(f"no shape named {name!r}; shapes: {[sh.name for sh in slide.shapes]}")
        for sh in hits:
            sh._element.getparent().remove(sh._element)
            found += 1
    return found


def replace_text(shape, mapping, keep_format=True):
    """Swap text inside a shape while keeping its run formatting.

    Editing a copied slide by assigning to text_frame.text destroys the font,
    size and colour that made the pattern worth copying. This walks the runs
    instead and only substitutes the characters, so a 40pt navy title stays a
    40pt navy title.

    mapping is {old_substring: new_substring}, applied per run.
    """
    if not shape.has_text_frame:
        return
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            text = run.text
            for old, new in mapping.items():
                if old in text:
                    text = text.replace(old, new)
            if text != run.text:
                run.text = text


def set_text(shape, new_text):
    """Replace all text in a shape, inheriting the first run's formatting."""
    if not shape.has_text_frame:
        return
    tf = shape.text_frame
    paras = tf.paragraphs
    if not paras or not paras[0].runs:
        tf.text = new_text
        return
    first = paras[0].runs[0]
    first.text = new_text
    for run in paras[0].runs[1:]:
        run._r.getparent().remove(run._r)
    for para in list(paras[1:]):
        para._p.getparent().remove(para._p)


_TEMPLATE_CT = (
    "application/vnd.openxmlformats-officedocument.presentationml.template.main+xml"
)
_DECK_CT = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
)


def open_template(path, working_copy=None):
    """Open a .potx (or .pptx) and return a Presentation you can build into.

    python-pptx refuses .potx outright, so a template that PowerPoint is happy
    with is unusable from a script. This rewrites the content type into a
    working .pptx copy and opens that, leaving the original template untouched.
    """
    import shutil
    import zipfile

    if not str(path).lower().endswith(".potx"):
        return Presentation(path)

    working_copy = working_copy or re.sub(r"\.potx$", "_working.pptx", str(path), flags=re.I)
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(
        working_copy, "w", zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(_TEMPLATE_CT.encode(), _DECK_CT.encode())
            zout.writestr(item, data)
    return Presentation(working_copy)


def save_as_template(prs, path):
    """Save a Presentation as a .potx PowerPoint will offer under New."""
    import zipfile

    tmp = str(path) + ".tmp.pptx"
    prs.save(tmp)
    with zipfile.ZipFile(tmp) as zin, zipfile.ZipFile(
        path, "w", zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(_DECK_CT.encode(), _TEMPLATE_CT.encode())
            zout.writestr(item, data)
    import os

    os.remove(tmp)


def find_pattern(patterns_prs, keyword):
    """Return the pattern slide whose speaker-note label contains keyword.

    slide-patterns.pptx labels every slide in its notes ('PATTERN: NPPPN
    CATEGORICAL — ...'), so a build script can ask for the pattern it wants by
    name instead of hard-coding a slide number that shifts when the pattern
    deck is edited.
    """
    keyword = keyword.lower()
    for slide in patterns_prs.slides:
        if not slide.has_notes_slide:
            continue
        if keyword in slide.notes_slide.notes_text_frame.text.lower():
            return slide
    raise KeyError(
        f"no pattern matching {keyword!r}; available: "
        + "; ".join(
            s.notes_slide.notes_text_frame.text.split("—")[0].strip()
            for s in patterns_prs.slides
            if s.has_notes_slide
        )
    )


def render_math(latex, path, fontsize=44, color="#03045E", dpi=300):
    """Render a LaTeX snippet to a transparent PNG.

    The mathematics on these slides is stored as *pictures*, not as text or as
    equation objects — it was pasted in from an equation editor. That means
    set_text and replace_text cannot touch it, and a copied pattern will keep
    showing the source deck's equation until the picture itself is swapped.
    This renders a replacement in the house navy at slide scale.

        render_math(r"\\frac{3}{4} + \\frac{1}{6}", "eq.png")

    Use plain mathtext syntax (no \\begin{}, no packages). Check the rendered
    PNG before trusting it; mathtext silently renders some malformed input.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f"${latex}$", fontsize=fontsize, color=color)
    fig.savefig(
        path, dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.05
    )
    plt.close(fig)
    return path


def replace_picture(slide, shape, image_path, fit="height"):
    """Swap a picture for another, keeping its position on the slide.

    fit="height" keeps the top-left corner and the height, scaling the width to
    the new image's aspect ratio — right for an equation that grows sideways.
    fit="box"    keeps the original box exactly, which distorts unless the
                 aspect ratios match.
    fit="centre" keeps the centre point and the height.
    """
    from PIL import Image

    left, top, width, height = shape.left, shape.top, shape.width, shape.height
    cx = left + width // 2

    with Image.open(image_path) as im:
        aspect = im.width / im.height

    if fit == "box":
        new_w, new_h = width, height
        new_l, new_t = left, top
    else:
        new_h = height
        new_w = int(height * aspect)
        new_t = top
        new_l = cx - new_w // 2 if fit == "centre" else left

    shape._element.getparent().remove(shape._element)
    return slide.shapes.add_picture(image_path, new_l, new_t, new_w, new_h)


def audit_slide(slide):
    """List what on a slide still needs changing after copying a pattern.

    A copied pattern arrives carrying the source lesson's content — the
    permutations wording, 2x + 7 = 5, a triangle from the sine rule lesson.
    Anything left behind ships to a class, so check every slide against this
    before saving.

    Returns (text_shapes, picture_shapes) so a build script can assert it has
    handled each one.
    """
    texts, pictures = [], []
    for shape in slide.shapes:
        if shape.shape_type == 13:  # PICTURE
            pictures.append(shape)
        elif shape.has_text_frame and shape.text_frame.text.strip():
            texts.append(shape)
    return texts, pictures


def describe(path):
    """Print an index of slides, layouts and shape names for a deck.

    Run this before copying so you pick the right source slide by pattern
    rather than by guessing at slide numbers.
    """
    prs = Presentation(path)
    print(f"{path}  |  {len(prs.slides)} slides")
    print("layouts:", [layout.name for layout in prs.slide_layouts])
    for i, slide in enumerate(prs.slides, 1):
        print(f"\n--- slide {i}  layout={slide.slide_layout.name}")
        for shape in slide.shapes:
            text = ""
            if shape.has_text_frame:
                text = " / ".join(
                    p.text for p in shape.text_frame.paragraphs if p.text.strip()
                )[:120]
            kind = "PIC" if shape.shape_type == 13 else str(shape.shape_type)
            print(f"    {kind} {shape.name!r} :: {text}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        describe(sys.argv[1])
    else:
        print(__doc__)
