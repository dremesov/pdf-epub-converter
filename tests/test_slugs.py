"""Tests for slug generation and heading parsing."""
from pdf_epub_converter.normalize.slugs import parse_heading, slugify


class TestSlugify:
    def test_simple(self):
        assert slugify("Introduction") == "introduction"

    def test_with_spaces(self):
        assert slugify("Hello World") == "hello-world"

    def test_with_punctuation(self):
        assert slugify("Chapter 1: The Beginning!") == "chapter-1-the-beginning"

    def test_with_markdown_formatting(self):
        assert slugify("**Bold Title**") == "bold-title"
        assert slugify("*Italic Title*") == "italic-title"
        assert slugify("`Code Title`") == "code-title"

    def test_with_link(self):
        assert slugify("[Link Text](url)") == "link-text"

    def test_unicode(self):
        assert slugify("Café Résumé") == "cafe-resume"

    def test_empty(self):
        assert slugify("") == "section"

    def test_only_punctuation(self):
        assert slugify("!!!???") == "section"

    def test_multiple_hyphens(self):
        assert slugify("A  B   C") == "a-b-c"

    def test_leading_trailing_hyphens(self):
        assert slugify("-- Title --") == "title"


class TestParseHeading:
    def test_h1(self):
        assert parse_heading("# Title") == (1, "Title")

    def test_h2(self):
        assert parse_heading("## Subtitle") == (2, "Subtitle")

    def test_h6(self):
        assert parse_heading("###### Deep") == (6, "Deep")

    def test_not_heading(self):
        assert parse_heading("Regular text") is None

    def test_no_space_after_hash(self):
        # "#NoSpace" is not a valid heading in most markdown flavors
        assert parse_heading("#NoSpace") is None

    def test_with_formatting(self):
        level, title = parse_heading("## **Bold** Title")
        assert level == 2
        assert title == "**Bold** Title"
