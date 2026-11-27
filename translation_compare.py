#!/usr/bin/env python3
"""
translation_compare.py

Compare one Bible verse across many translations and describe the
differences in a compact form.  Used by the "Compare" search in Bible
Search Lite, which lists each King James verse once and shows underneath
it how the other translations word that verse.

The work is split into small classes, each with one job:

    WordNormalizer       Turns a word into a "key" used for comparing.
                         Optionally folds routine differences together
                         (thee/you, hath/has, LORD/Jehovah ...).
    VerseComparer        Compares the base verse (KJV) with the same verse
                         in other translations and returns the places
                         where they differ (a VerseComparison).
    ComparisonFormatter  Turns a VerseComparison into the short summary
                         line and the full detail list shown on screen.
    ComparisonSource     Reads verse texts for many translations from the
                         Bible Search Lite database (bibles.db).

Nothing here needs PyQt, and the comparison is worked out fresh from the
verse texts each time, so there is no extra database to build or ship.

Command line test (run from the Bible Search Lite folder):
    python3 translation_compare.py "Gen 1:2"
    python3 translation_compare.py "Joh 3:16" KJV ASV WEB YLT

Author: Andrew Hopkins
"""

import html
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from difflib import SequenceMatcher


# ---------------------------------------------------------------------------
# Settings shared by the classes below
# ---------------------------------------------------------------------------

# The translations compared by default.  This is the set chosen for the
# variations database: modern-spelling translations only, without the very
# old ones (Wycliffe, Tyndale, Geneva ...) whose spelling differs in nearly
# every word, and without the translations that are under copyright.
DEFAULT_COMPARE_TRANSLATIONS = [
    "ASV", "ERV", "DBT", "YLT", "WEB", "BSB", "ACV", "JPS", "ROT", "SLT",
    "NHE", "NHJ", "NHM", "NOY", "AND", "WNT", "TWE", "OEB", "OEC", "EDG",
]

# A translation whose wording is less similar to the base verse than this
# (0.0 = nothing in common, 1.0 = identical) is treated as "worded
# differently throughout".  Its whole verse is shown instead of chopping
# it into fragments that would not line up with the KJV phrases.
REWORDED_THRESHOLD = 0.50


# ---------------------------------------------------------------------------
# WordNormalizer
# ---------------------------------------------------------------------------

class WordNormalizer:
    """
    Turns a word as printed ("Thou," "LORD;" "cometh") into a comparison
    key ("you", "lord", "coms").  Two words count as "the same" when their
    keys are equal.

    With fold_routine=True a number of routine differences between old and
    modern English are folded together, so that they do not crowd out the
    differences that matter:

        thee / thou / ye        -> you
        thy / thine             -> your
        hath / hast             -> has / have
        shall / shalt           -> will
        unto                    -> to
        cometh / comes          -> same key
        Jehovah / Yahweh / LORD -> lord
    """

    # Old English word -> modern equivalent (both sides get the same key)
    ROUTINE_WORDS = {
        "thee": "you", "thou": "you", "ye": "you",
        "thy": "your", "thine": "your", "yours": "your",
        "thyself": "yourself",
        "hath": "has", "hast": "have",
        "doth": "does", "dost": "do", "didst": "did",
        "saith": "says", "sayest": "say",
        "shalt": "will", "shall": "will", "wilt": "will",
        "art": "are", "wast": "were",
        "unto": "to", "upon": "on",
        "shew": "show", "shewed": "showed", "sheweth": "shows",
        "spake": "spoke", "brethren": "brothers",
        "jehovah": "lord", "yahweh": "lord", "yhwh": "lord",
        "yah": "lord", "jah": "lord",
    }

    def __init__(self, fold_routine=True):
        """
        Args:
            fold_routine (bool): True to fold routine old/modern English
                differences together (see class docstring).
        """
        self.fold_routine = fold_routine

    def key(self, word):
        """
        Return the comparison key for one printed word.

        Args:
            word (str): A word as it appears in the verse, possibly with
                punctuation attached ("heaven," or "God's").

        Returns:
            str: The key, or "" when the token holds no letters or digits
                 (for example a lone dash).
        """
        # Lower case, straighten curly apostrophes, drop everything that
        # is not a letter, digit or apostrophe
        text = word.lower().replace("’", "'").replace("‘", "'")
        text = re.sub(r"[^a-z0-9']", "", text)
        text = text.strip("'")
        # Possessive endings: "god's" and "gods" compare as the same word
        if text.endswith("'s"):
            text = text[:-2] + "s"
        text = text.replace("'", "")

        if not text or not self.fold_routine:
            return text

        # Whole-word replacements first
        if text in self.ROUTINE_WORDS:
            return self.ROUTINE_WORDS[text]

        # Old verb endings: "cometh" and "comes" both become "coms".
        # The same rule is applied to every translation, so a word only
        # ever compares differently if the translations really differ.
        if len(text) >= 5 and text.endswith("eth"):
            return text[:-3] + "s"
        if len(text) >= 4 and text.endswith("es"):
            return text[:-2] + "s"
        return text


# ---------------------------------------------------------------------------
# Result objects
# ---------------------------------------------------------------------------

@dataclass
class Alternative:
    """One alternate wording for a KJV phrase."""
    text: str                                          # the other wording ("" = left out)
    translations: list = field(default_factory=list)   # e.g. ['WEB', 'BSB']

    @property
    def count(self):
        """How many translations use this wording."""
        return len(self.translations)


@dataclass
class Region:
    """One place in the verse where at least one translation differs."""
    start: int                 # first base word of the phrase (0 based)
    end: int                   # one past the last base word
    base_phrase: str           # the KJV words at this place
    alternatives: list = field(default_factory=list)   # Alternative objects, most used first
    same: list = field(default_factory=list)           # translations that agree with the KJV here

    @property
    def differing(self):
        """How many translations word this place differently."""
        return sum(alt.count for alt in self.alternatives)

    @property
    def top_count(self):
        """How many translations share the most popular alternative."""
        return self.alternatives[0].count if self.alternatives else 0


@dataclass
class VerseComparison:
    """Everything found when one verse was compared."""
    base_translation: str
    base_text: str
    regions: list = field(default_factory=list)     # Region objects in verse order
    reworded: list = field(default_factory=list)    # (translation, full text) worded differently throughout
    identical: list = field(default_factory=list)   # translations that read the same as the base
    compared: list = field(default_factory=list)    # every translation that had this verse

    @property
    def has_differences(self):
        """True when any translation differs from the base verse."""
        return bool(self.regions or self.reworded)


# ---------------------------------------------------------------------------
# VerseComparer
# ---------------------------------------------------------------------------

class VerseComparer:
    """
    Compares a base verse with the same verse in other translations.

    How it works, in plain steps:
      1. Each verse is split into words and each word gets a key
         (WordNormalizer).
      2. Each translation is lined up against the base verse word by word
         (Python's difflib does the lining up).
      3. Every stretch of base words that a translation words differently
         is noted.  Stretches from different translations that overlap
         are joined into one "region", so each region is a KJV phrase.
      4. For every region we read off what each translation says for
         exactly that phrase, and group the translations that say the
         same thing.

    A translation that is too different to line up sensibly (step 2 gives
    a low similarity) is not cut into pieces; it is listed whole.
    """

    def __init__(self, normalizer=None, reworded_threshold=REWORDED_THRESHOLD):
        """
        Args:
            normalizer (WordNormalizer, optional): How words are compared.
            reworded_threshold (float): See REWORDED_THRESHOLD above.
        """
        self.normalizer = normalizer or WordNormalizer()
        self.reworded_threshold = reworded_threshold

    # -- splitting text into words ----------------------------------------

    @staticmethod
    def clean_text(text):
        """
        Remove the search highlight markers from a verse text.

        The search engine marks matches as [word] or [base]{ending}; these
        must not take part in the comparison.
        """
        text = re.sub(r"\[([^\]]+)\]\{([^\}]+)\}", r"\1\2", text or "")
        text = re.sub(r"\[([^\]]+)\]", r"\1", text)
        return text

    def tokenize(self, text):
        """
        Split a verse into words.

        Returns:
            tuple: (display_words, keys).  display_words are the words as
            printed (punctuation still attached); keys are the comparison
            keys in the same order.  Tokens without letters are dropped.
        """
        text = self.clean_text(text)
        # Long dashes join two words in print; treat them as a space
        text = text.replace("—", " ").replace("–", " ").replace("--", " ")
        display_words, keys = [], []
        for token in text.split():
            key = self.normalizer.key(token)
            if key:
                display_words.append(token)
                keys.append(key)
        return display_words, keys

    @staticmethod
    def join_words(words):
        """Join display words into a phrase and trim punctuation at both ends."""
        phrase = " ".join(words)
        return phrase.strip(" ,;:.!?()[]\"'“”‘’")

    # -- the comparison ----------------------------------------------------

    def compare(self, base_text, other_texts, base_translation="KJV"):
        """
        Compare the base verse with the other translations.

        Args:
            base_text (str): The base verse (normally the KJV).
            other_texts (dict): translation abbreviation -> verse text.
                The order of the dict is the order translations are
                listed in the results.
            base_translation (str): Abbreviation of the base translation.

        Returns:
            VerseComparison
        """
        result = VerseComparison(base_translation=base_translation,
                                 base_text=self.clean_text(base_text))
        base_words, base_keys = self.tokenize(base_text)
        if not base_keys:
            return result

        # Step 2: line every translation up against the base verse.
        # aligned[abbr] = (display words, opcodes, list of differing spans)
        aligned = {}
        for abbr, text in other_texts.items():
            if abbr == base_translation or not text:
                continue
            words, keys = self.tokenize(text)
            if not keys:
                continue
            result.compared.append(abbr)

            matcher = SequenceMatcher(None, base_keys, keys, autojunk=False)
            if matcher.ratio() < self.reworded_threshold:
                # Too different to line up: show the whole verse instead
                result.reworded.append((abbr, self.clean_text(text).strip()))
                continue

            opcodes = matcher.get_opcodes()
            spans = [self._span_of(op, len(base_keys))
                     for op in opcodes if op[0] != "equal"]
            if not spans:
                result.identical.append(abbr)
                continue
            aligned[abbr] = (words, opcodes, spans)

        # Step 3: join overlapping spans from all translations into regions
        all_spans = sorted(span for (_, _, spans) in aligned.values() for span in spans)
        merged = []
        for start, end in all_spans:
            if merged and start < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)   # overlaps: extend
            else:
                merged.append([start, end])               # a new region

        # Step 4: read off each translation's wording for each region
        for start, end in merged:
            region = Region(start=start, end=end,
                            base_phrase=self.join_words(base_words[start:end]))
            base_key = " ".join(base_keys[start:end])
            groups = {}          # wording key -> Alternative
            for abbr, (words, opcodes, _) in aligned.items():
                t_start, t_end = self._map_region(opcodes, start, end, len(base_keys))
                t_words = words[t_start:t_end]
                t_key = " ".join(self.normalizer.key(w) for w in t_words)
                if t_key == base_key:
                    region.same.append(abbr)      # agrees with the KJV here
                    continue
                if t_key not in groups:
                    groups[t_key] = Alternative(text=self.join_words(t_words))
                groups[t_key].translations.append(abbr)
            # Translations that matched the whole verse also agree here
            region.same.extend(result.identical)
            # Most widely used wording first
            region.alternatives = sorted(groups.values(), key=lambda a: -a.count)
            if region.alternatives:
                result.regions.append(region)

        return result

    @staticmethod
    def _span_of(opcode, base_length):
        """
        Return the base-word span (start, end) that one difference covers.

        A plain insertion covers no base words, so it is widened to take
        in the base word before it (or the first word, at the very start
        of the verse).  That way an added word is always shown together
        with the KJV word it follows: "earth" -> "whole earth".
        """
        tag, i1, i2, _, _ = opcode
        if i1 == i2:                       # insertion
            if i1 > 0:
                return (i1 - 1, i1)
            return (0, min(1, base_length))
        return (i1, i2)

    def _map_region(self, opcodes, start, end, base_length):
        """
        Find which words of a translation stand in for base words
        start..end.

        Args:
            opcodes (list): The line-up of this translation against the
                base verse (from difflib).
            start, end (int): The region in base-word positions.
            base_length (int): Number of words in the base verse.

        Returns:
            tuple: (t_start, t_end) word positions in the translation.
        """
        t_start, t_end = None, None
        for opcode in opcodes:
            tag, i1, i2, j1, j2 = opcode
            if tag == "equal":
                # Matching words: take the part that lies inside the region
                lo, hi = max(start, i1), min(end, i2)
                if lo >= hi:
                    continue
                piece = (j1 + (lo - i1), j1 + (hi - i1))
            else:
                # A difference belongs to the region that contains its span
                span_start, span_end = self._span_of(opcode, base_length)
                if span_start < start or span_end > end:
                    continue
                piece = (j1, j2)
            t_start = piece[0] if t_start is None else min(t_start, piece[0])
            t_end = piece[1] if t_end is None else max(t_end, piece[1])
        if t_start is None:
            return (0, 0)
        return (t_start, t_end)


# ---------------------------------------------------------------------------
# ComparisonFormatter
# ---------------------------------------------------------------------------

class ComparisonFormatter:
    """
    Turns a VerseComparison into the two pieces of text shown under a
    verse in the search results:

        summary  One line with the differences most translations share,
                 e.g.  "without form: formless (5), waste (3)"
        detail   The full list, one line per KJV phrase, with the
                 translation codes, plus the translations that word the
                 whole verse differently.

    Both are returned as simple HTML for a QLabel.
    """

    # Small joining words. A place where the KJV phrase is only one of
    # these (for example "And" -> "Now") is of less interest, so it is
    # kept off the summary line while there are weightier differences.
    MINOR_WORDS = {
        "and", "but", "or", "for", "now", "then", "so", "that", "which",
        "who", "the", "a", "an", "of", "to", "in", "on", "at", "by",
        "with", "from", "as", "is", "was", "be", "it", "o", "yea",
    }

    # Colours used in the HTML
    PHRASE_COLOUR = "#1a4f8b"      # the KJV phrase
    CODE_COLOUR = "#888888"        # translation codes and counts
    MATCH_STYLE = "background-color: #90EE90; color: #006400; font-weight: bold;"

    def __init__(self, summary_regions=3, summary_alternatives=2):
        """
        Args:
            summary_regions (int): Most KJV phrases shown on the summary line.
            summary_alternatives (int): Most alternatives shown per phrase
                on the summary line.
        """
        self.summary_regions = summary_regions
        self.summary_alternatives = summary_alternatives

    # -- helpers -----------------------------------------------------------

    def _mark(self, text, match_words):
        """
        Escape text for HTML and highlight any searched-for words in it.

        Args:
            text (str): Plain text.
            match_words (set): Lower-case words the search matched.
        """
        if not match_words:
            return html.escape(text)
        pieces = []
        for token in text.split(" "):
            bare = re.sub(r"[^a-z0-9']", "", token.lower().replace("’", "'"))
            if bare and bare in match_words:
                pieces.append(f'<span style="{self.MATCH_STYLE}">{html.escape(token)}</span>')
            else:
                pieces.append(html.escape(token))
        return " ".join(pieces)

    @staticmethod
    def _contains_match(text, match_words):
        """True when text holds one of the searched-for words."""
        if not match_words:
            return False
        words = re.sub(r"[^a-z0-9' ]", "", text.lower().replace("’", "'")).split()
        return any(word in match_words for word in words)

    def hidden_region_count(self, comparison, match_words=None):
        """How many differing phrases the summary line leaves out."""
        shown = self._summary_regions(comparison, match_words or set())
        return len(comparison.regions) - len(shown)

    def _summary_regions(self, comparison, match_words):
        """
        Pick the phrases for the summary line.

        Order of preference: phrases holding a searched-for word, then
        phrases that are more than a small joining word, then the most
        widely shared alternative. The chosen phrases are put back into
        verse order.
        """
        def rank(region):
            has_match = any(self._contains_match(alt.text, match_words)
                            for alt in region.alternatives)
            words = re.sub(r"[^a-z ]", "", region.base_phrase.lower()).split()
            minor = all(word in self.MINOR_WORDS for word in words)
            return (0 if has_match else 1, 1 if minor else 0,
                    -region.top_count, region.start)

        chosen = sorted(comparison.regions, key=rank)[:self.summary_regions]
        return sorted(chosen, key=lambda region: region.start)

    # -- the two pieces of text ---------------------------------------------

    def summary_html(self, comparison, match_words=None, found_in=None):
        """
        Build the one-line summary.

        Args:
            comparison (VerseComparison): What was found for the verse.
            match_words (set, optional): Lower-case words the search
                matched, highlighted where they appear in an alternative.
            found_in (list, optional): Translations in which the search
                found this verse, given only when the KJV itself did NOT
                match.  Shown at the front of the line.

        Returns:
            str: HTML (no link; the caller adds the "more" link).
        """
        match_words = match_words or set()
        parts = []

        if found_in:
            parts.append(f'<span style="color: #b35c00;">Found in '
                         f'{html.escape(", ".join(found_in))} (not in the KJV wording)</span>')

        if not comparison.compared:
            parts.append('<span style="color: #888;">No other translation has this verse.</span>')
            return " &nbsp; ".join(parts)

        if not comparison.has_differences:
            parts.append(f'<span style="color: #888;">All {len(comparison.compared)} '
                         f'translations read the same here.</span>')
            return " &nbsp; ".join(parts)

        for region in self._summary_regions(comparison, match_words):
            # Prefer alternatives shared by two or more translations; if
            # there are none, show the single most used one.
            shared = [alt for alt in region.alternatives if alt.count >= 2]
            picks = (shared or region.alternatives)[:self.summary_alternatives]
            # An alternative holding a searched-for word is always shown
            for alt in region.alternatives:
                if alt not in picks and self._contains_match(alt.text, match_words):
                    picks.append(alt)
            wording = ", ".join(
                f'{self._mark(alt.text, match_words) if alt.text else "<i>left out</i>"}'
                f' <span style="color: {self.CODE_COLOUR};">({alt.count})</span>'
                for alt in picks)
            parts.append(f'<span style="color: {self.PHRASE_COLOUR};"><b>'
                         f'{html.escape(region.base_phrase)}</b></span>: {wording}')

        if not comparison.regions and comparison.reworded:
            parts.append(f'<span style="color: #888;">{len(comparison.reworded)} '
                         f'translation(s) word this verse differently throughout.</span>')

        return " &nbsp;&#8226;&nbsp; ".join(parts)

    def detail_html(self, comparison, match_words=None):
        """
        Build the full list of differences.

        One line per KJV phrase:
            KJV phrase -> wording (codes); wording (codes)
        followed by the translations that word the whole verse
        differently, and the ones that read the same as the KJV.

        Returns:
            str: HTML with <br> between lines.
        """
        match_words = match_words or set()
        lines = []

        for region in comparison.regions:
            alternatives = "; ".join(
                f'{self._mark(alt.text, match_words) if alt.text else "<i>left out</i>"}'
                f' <span style="color: {self.CODE_COLOUR};">'
                f'({html.escape(", ".join(alt.translations))})</span>'
                for alt in region.alternatives)
            lines.append(f'<span style="color: {self.PHRASE_COLOUR};"><b>'
                         f'{html.escape(region.base_phrase)}</b></span> &rarr; {alternatives}')

        if comparison.reworded:
            lines.append('<span style="color: #888;"><i>Worded differently throughout:</i></span>')
            for abbr, text in comparison.reworded:
                lines.append(f'<span style="color: {self.CODE_COLOUR};">{html.escape(abbr)}</span> '
                             f'{self._mark(text, match_words)}')

        if comparison.identical:
            lines.append(f'<span style="color: #888;"><i>Same as the '
                         f'{html.escape(comparison.base_translation)}:</i> '
                         f'{html.escape(", ".join(comparison.identical))}</span>')

        return "<br>".join(lines)


# ---------------------------------------------------------------------------
# ComparisonSource
# ---------------------------------------------------------------------------

class ComparisonSource:
    """
    Reads verse texts from the Bible Search Lite database for comparing.

    The base translation (KJV) is read once and kept in memory, because a
    compare search needs the KJV text of every verse it found.  The other
    translations are read a batch of verses at a time, as the verses are
    put on screen.  The database is only ever read, never changed.
    """

    def __init__(self, database_path, base_translation="KJV"):
        """
        Args:
            database_path (str): Path to bibles.db.
            base_translation (str): The translation everything is
                compared against.
        """
        self.database_path = database_path
        self.base_translation = base_translation
        self._base_texts = None    # (book abbrev, chapter, verse) -> text
        self._verse_ids = None     # (book abbrev, chapter, verse) -> verses.id

    def _connect(self):
        """Open the database read-only."""
        return sqlite3.connect(f"file:{self.database_path}?mode=ro", uri=True)

    def available_translations(self):
        """
        Returns:
            list: Abbreviations of every translation in the database.
        """
        conn = self._connect()
        try:
            rows = conn.execute("SELECT abbreviation FROM translations ORDER BY id").fetchall()
        finally:
            conn.close()
        return [row[0] for row in rows]

    def _load_base(self):
        """Read the whole base translation into memory (done once)."""
        if self._base_texts is not None:
            return
        self._base_texts, self._verse_ids = {}, {}
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT b.abbreviation, v.chapter, v.verse_number, v.id, vt.text
                  FROM verses v
                  JOIN books b        ON b.id = v.book_id
                  JOIN verse_texts vt ON vt.verse_id = v.id
                  JOIN translations t ON t.id = vt.translation_id
                 WHERE t.abbreviation = ?
                """, (self.base_translation,))
            for abbrev, chapter, verse, verse_id, text in rows:
                key = (abbrev, chapter, verse)
                self._base_texts[key] = text
                self._verse_ids[key] = verse_id
        finally:
            conn.close()

    def base_text(self, book_abbrev, chapter, verse):
        """
        Returns:
            str or None: The base translation's text of a verse, or None
            when the base translation does not have that verse.
        """
        self._load_base()
        return self._base_texts.get((book_abbrev, chapter, verse))

    def texts_for(self, verse_keys, translations):
        """
        Read several verses in several translations with one query.

        Args:
            verse_keys (list): (book abbrev, chapter, verse) tuples.
            translations (list): Translation abbreviations wanted, in the
                order they should be listed.

        Returns:
            dict: verse key -> {translation: text}, each inner dict in the
            order of `translations`.
        """
        self._load_base()
        id_to_key = {self._verse_ids[key]: key
                     for key in verse_keys if key in self._verse_ids}
        found = {key: {} for key in verse_keys}
        if not id_to_key or not translations:
            return found

        conn = self._connect()
        try:
            verse_ids = list(id_to_key)
            # SQLite limits how many "?" one statement may hold, so the
            # verse ids are sent in chunks.
            for i in range(0, len(verse_ids), 400):
                chunk = verse_ids[i:i + 400]
                sql = (
                    "SELECT vt.verse_id, t.abbreviation, vt.text"
                    "  FROM verse_texts vt"
                    "  JOIN translations t ON t.id = vt.translation_id"
                    f" WHERE vt.verse_id IN ({','.join('?' * len(chunk))})"
                    f"   AND t.abbreviation IN ({','.join('?' * len(translations))})")
                for verse_id, abbr, text in conn.execute(sql, chunk + list(translations)):
                    found[id_to_key[verse_id]][abbr] = text
        finally:
            conn.close()

        # Put each verse's translations into the requested order
        order = {abbr: n for n, abbr in enumerate(translations)}
        return {key: dict(sorted(texts.items(), key=lambda item: order.get(item[0], 999)))
                for key, texts in found.items()}


# ---------------------------------------------------------------------------
# Command line test
# ---------------------------------------------------------------------------

def _main(argv):
    """Print the comparison for one verse, e.g.  "Gen 1:2"."""
    import os
    if len(argv) < 2:
        print(__doc__)
        return 1
    match = re.match(r"^(\S+)\s+(\d+):(\d+)$", argv[1].strip())
    if not match:
        print('Give the verse as book abbreviation, chapter and verse: "Gen 1:2"')
        return 1
    key = (match.group(1), int(match.group(2)), int(match.group(3)))

    here = os.path.dirname(os.path.abspath(__file__))
    source = ComparisonSource(os.path.join(here, "database", "bibles.db"))
    wanted = argv[2:] or DEFAULT_COMPARE_TRANSLATIONS
    base = source.base_text(*key)
    if base is None:
        print(f"{argv[1]} was not found in the KJV.")
        return 1
    others = source.texts_for([key], wanted)[key]
    comparison = VerseComparer().compare(base, others)

    print(f"KJV  {base}\n")
    for region in comparison.regions:
        print(f"  {region.base_phrase}")
        for alt in region.alternatives:
            print(f"      -> {alt.text or '(left out)'}   [{', '.join(alt.translations)}]")
    for abbr, text in comparison.reworded:
        print(f"  {abbr} (worded differently): {text}")
    if comparison.identical:
        print(f"  Same as KJV: {', '.join(comparison.identical)}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
