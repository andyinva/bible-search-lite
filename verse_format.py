"""
verse_format.py - How copied, exported and printed verses are laid out.

Two settings (Settings window, "Copy & Export Options") decide the layout:

  include_code  Put the 3-letter translation code in front of a reference
                ("KJV Gen 3:1") or leave it off ("Gen 3:1").

  paragraph     List format (off, the default): one verse per line, each with
                its full reference.
                    KJV Gen 3:1 Now the serpent was more subtil ...
                    KJV Gen 3:2 And the woman said unto the serpent ...

                Paragraph format (on): a run of verses that follow one another
                (same translation, book and chapter, verse numbers in a row)
                becomes one paragraph. Only the first verse has the full
                reference; each verse after it has just its number.
                    KJV Gen 3:1 Now the serpent was more subtil ... 2 And the
                    woman said unto the serpent ... 3 But of the fruit ...

Every verse is a dictionary with the keys
    translation, book, chapter, verse, text   (and optionally comment)
A verse missing book/chapter/verse (for example a saved message) is always
shown on its own, with whatever 'reference' it carries.
"""


def reference_of(verse, include_code):
    """The full reference of one verse: "KJV Gen 3:1" or "Gen 3:1"."""
    if verse.get('book') is None or verse.get('chapter') is None or verse.get('verse') is None:
        return verse.get('reference', '')
    ref = f"{verse['book']} {verse['chapter']}:{verse['verse']}"
    if include_code and verse.get('translation'):
        ref = f"{verse['translation']} {ref}"
    return ref


def follows(prev, verse):
    """True when verse comes straight after prev in the same chapter of the same translation."""
    keys = ('translation', 'book', 'chapter', 'verse')
    if any(prev.get(k) is None or verse.get(k) is None for k in keys):
        return False
    try:
        return (prev['translation'] == verse['translation'] and prev['book'] == verse['book']
                and int(prev['chapter']) == int(verse['chapter'])
                and int(verse['verse']) == int(prev['verse']) + 1)
    except (TypeError, ValueError):
        return False


def runs(verses):
    """Split the verses, in the order given, into runs of verses that follow one another."""
    out = []
    for v in verses:
        if out and follows(out[-1][-1], v):
            out[-1].append(v)
        else:
            out.append([v])
    return out


def run_reference(run, include_code):
    """The reference of a whole run: "KJV Gen 3:1-3" (or the single verse's reference)."""
    first = reference_of(run[0], include_code)
    if len(run) == 1:
        return first
    return f"{first}-{run[-1]['verse']}"


def blocks(verses, include_code, paragraph):
    """
    The verses laid out as blocks, each a dictionary:
        reference   the full reference that starts the block ("KJV Gen 3:1")
        range       the reference of the whole block ("KJV Gen 3:1-3")
        parts       [(number or None, text), ...] - the first verse has None
                    (its reference is the block's), later verses their number
        comments    [(reference, comment), ...] for verses that have one
    In list format every verse is its own block.
    """
    groups = runs(verses) if paragraph else [[v] for v in verses]
    out = []
    for g in groups:
        parts = [(None if i == 0 else str(v['verse']), v.get('text', '')) for i, v in enumerate(g)]
        comments = [(reference_of(v, include_code), v['comment']) for v in g if v.get('comment')]
        out.append({'reference': reference_of(g[0], include_code),
                    'range': run_reference(g, include_code),
                    'parts': parts, 'comments': comments})
    return out


def plain_text(block):
    """One block as plain text: "KJV Gen 3:1 Now the ... 2 And the woman ..."."""
    pieces = [block['reference']]
    for number, text in block['parts']:
        if number:
            pieces.append(number)
        pieces.append(text)
    return ' '.join(p for p in pieces if p)


def body_text(block):
    """The text of a block without its opening reference: "Now the ... 2 And the woman ..."."""
    pieces = []
    for number, text in block['parts']:
        if number:
            pieces.append(number)
        pieces.append(text)
    return ' '.join(p for p in pieces if p)
