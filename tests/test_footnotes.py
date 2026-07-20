"""Tests for footnote conversion."""
from pdf_epub_converter.normalize.footnotes import (
    convert_footnotes,
    render_footnote_definitions,
)


class TestConvertFootnotes:
    def test_sup_tag_replaced(self):
        md = "Some text<sup>1</sup> more text."
        result, footnotes = convert_footnotes(md)
        assert "[^1]" in result
        assert "<sup>1</sup>" not in result

    def test_unicode_superscript(self):
        md = "Some text¹ more text²"
        result, footnotes = convert_footnotes(md)
        assert "[^1]" in result
        assert "[^2]" in result
        assert "¹" not in result

    def test_footnote_definition_collected(self):
        md = """Some text<sup>1</sup> here.

<sup>1</sup> This is the footnote text."""
        result, footnotes = convert_footnotes(md)
        assert "1" in footnotes
        assert footnotes["1"] == "This is the footnote text."
        assert "<sup>1</sup> This is the footnote text." not in result

    def test_multiple_footnotes(self):
        md = """Text<sup>1</sup> and<sup>2</sup> more.

<sup>1</sup> First footnote.
<sup>2</sup> Second footnote."""
        result, footnotes = convert_footnotes(md)
        assert len(footnotes) == 2
        assert footnotes["1"] == "First footnote."
        assert footnotes["2"] == "Second footnote."

    def test_no_footnotes(self):
        md = "Just regular text with no footnotes."
        result, footnotes = convert_footnotes(md)
        assert footnotes == {}
        assert result == md

    def test_referenced_but_undefined(self):
        md = "Text<sup>5</sup> here."
        result, footnotes = convert_footnotes(md)
        assert "5" in footnotes
        assert "not found" in footnotes["5"].lower()


class TestRenderFootnoteDefinitions:
    def test_empty(self):
        assert render_footnote_definitions({}) == ""

    def test_single(self):
        footnotes = {"1": "This is a note."}
        result = render_footnote_definitions(footnotes)
        assert "[^1]: This is a note." in result

    def test_multiple_sorted(self):
        footnotes = {"3": "Third", "1": "First", "2": "Second"}
        result = render_footnote_definitions(footnotes)
        lines = [l for l in result.split("\n") if l.startswith("[^")]
        assert lines[0].startswith("[^1]")
        assert lines[1].startswith("[^2]")
        assert lines[2].startswith("[^3]")
