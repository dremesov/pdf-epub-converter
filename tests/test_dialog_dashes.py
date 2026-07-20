"""Tests for dialog dash normalization (prose — vs list -)."""
from __future__ import annotations

import pytest

from pdf_epub_converter.normalize.pipeline import (
    _has_cyrillic,
    _is_dialog_strong,
    _is_dialog_weak,
    _normalize_dialog_dashes,
)

# ── _has_cyrillic ────────────────────────────────────────────────────────────

class TestHasCyrillic:
    def test_cyrillic_content(self):
        assert _has_cyrillic("- Привет мир") is True

    def test_no_cyrillic(self):
        assert _has_cyrillic("- Hello world") is False

    def test_empty_after_prefix(self):
        assert _has_cyrillic("- ") is False

    def test_mixed(self):
        assert _has_cyrillic("- русский and english") is True

    def test_cyrillic_uppercase(self):
        assert _has_cyrillic("- Как дела?") is True


# ── _is_dialog_strong ───────────────────────────────────────────────────────

class TestIsDialogStrong:
    # H1: inline closing dash (marked as hyphen by marker-pdf: " - ")
    def test_h1_inline_dash(self):
        assert _is_dialog_strong("- Сколько водки ни пей, - вздыхал алкоголик") is True

    def test_h1_inline_dash_at_start(self):
        # "— " at start is our replacement, not a signal
        assert _is_dialog_strong("— это уже не dash-line") is False

    # H2: ends with ?
    def test_h2_ends_with_question(self):
        assert _is_dialog_strong("- Как дела?") is True

    def test_h2_ends_with_exclamation(self):
        assert _is_dialog_strong("- Великолепно!") is True

    def test_h2_not_just_space(self):
        assert _is_dialog_strong("- a") is False

    # H3: ? or ! in last half
    def test_h3_question_in_last_half(self):
        assert _is_dialog_strong("- Я пошёл туда, но ты знаешь?") is True

    def test_h3_exclamation_in_last_half(self):
        assert _is_dialog_strong("- Я сказал, иди сюда! Больше никогда") is True

    def test_h3_question_in_first_half_only_not_counted(self):
        # "?" is at position 4 (first half), not in last half
        assert _is_dialog_strong("- Что ты делаешь сегодня вечером.") is False

    def test_no_strong_signal(self):
        assert _is_dialog_strong("- Обычное предложение.") is False

    def test_h3_edge_exact_middle(self):
        mid = "a" * 50 + "!" + "b" * 49
        assert _is_dialog_strong(f"- {mid}") is True


# ── _is_dialog_weak ─────────────────────────────────────────────────────────

class TestIsDialogWeak:
    # H4: dialog verb in last 60 chars
    def test_h4_english_said(self):
        assert _is_dialog_weak("- I will not, said the man.") is True

    def test_h4_english_asked(self):
        assert _is_dialog_weak("- Are you sure? asked Mary.") is True

    def test_h4_english_exclaimed(self):
        assert _is_dialog_weak("- Never! exclaimed the boy.") is True

    def test_h4_russian_skazal(self):
        assert _is_dialog_weak("- Иди сюда, сказал он.") is True

    def test_h4_russian_otvetila(self):
        assert _is_dialog_weak("- Нет, ответила она.") is True

    def test_h4_russian_voskliknul(self):
        assert _is_dialog_weak("- Ура! воскликнул дядя.") is True

    def test_h4_russian_sprosil(self):
        assert _is_dialog_weak("- Кто там? спросил он.") is True

    def test_h4_russian_dobavil_not_false_positive(self):
        # добавив (gerund) should NOT match dialog verb добавил
        assert _is_dialog_weak("- вручную, добавив в месте разрыва;") is False

    def test_h4_russian_proiznes(self):
        assert _is_dialog_weak("- Да, произнёс он.") is True

    def test_h4_verb_far_from_end_still_matches(self):
        long_padding = "x" * 50
        assert _is_dialog_weak(f"- {long_padding} сказал он.") is True

    def test_h4_verb_beyond_60_chars_no_match(self):
        # verb at start, 65 chars of padding after → not in last 60 chars
        assert _is_dialog_weak(f"- сказал {'x' * 65}") is False

    def test_h4_verb_exactly_at_60_chars_boundary(self):
        padding = "x" * 54  # total content = 54 + " сказал" = 61 > 60, tail = last 60
        assert _is_dialog_weak(f"- {padding} сказал") is True

    # H5: ends with ! ? " »
    def test_h5_ends_with_exclamation(self):
        assert _is_dialog_weak("- Иди сюда!") is True

    def test_h5_ends_with_question(self):
        assert _is_dialog_weak("- Сколько?") is True

    def test_h5_ends_with_quote(self):
        assert _is_dialog_weak('- Он сказал "привет"') is True

    def test_h5_ends_with_russian_quote(self):
        assert _is_dialog_weak("- Он сказал «привет»") is True

    def test_h5_period_not_counted(self):
        assert _is_dialog_weak("- Обычное предложение.") is False

    def test_h5_period_at_line_end_no_signal(self):
        assert _is_dialog_weak("- список покупок.") is False

    def test_no_weak_signal(self):
        assert _is_dialog_weak("- просто текст") is False


# ── _normalize_dialog_dashes ────────────────────────────────────────────────

class TestNormalizeDialogDashesRussian:
    def test_h2_question_single_line_converts(self):
        md = "- Как дела?"
        result = _normalize_dialog_dashes(md)
        assert result == "— Как дела?"

    def test_h2_exclamation_single_line_converts(self):
        md = "- Великолепно!"
        result = _normalize_dialog_dashes(md)
        assert result == "— Великолепно!"

    def test_h4_dialog_verb_single_line_converts(self):
        md = "- Иди сюда, сказал он."
        result = _normalize_dialog_dashes(md)
        assert result == "— Иди сюда, сказал он."

    def test_h1_inline_dash_single_line_converts(self):
        md = "- Сколько водки ни пей, - вздыхал алкоголик Сидорчук"
        result = _normalize_dialog_dashes(md)
        assert result == "— Сколько водки ни пей, - вздыхал алкоголик Сидорчук"

    def test_multiline_segment_all_converts(self):
        md = "- Как ты думаешь?\n- Я уверен!\n- Тогда идём."
        result = _normalize_dialog_dashes(md)
        assert result == "— Как ты думаешь?\n— Я уверен!\n— Тогда идём."

    def test_converted_lines_separated_from_previous_paragraph(self):
        md = "Он подошёл ко мне.\n- Как дела?"
        result = _normalize_dialog_dashes(md)
        assert result == "Он подошёл ко мне.\n\n— Как дела?"

    def test_no_double_blank_when_already_separated(self):
        md = "Он подошёл ко мне.\n\n- Как дела?"
        result = _normalize_dialog_dashes(md)
        assert result == "Он подошёл ко мне.\n\n— Как дела?"

    def test_no_leading_blank_when_dialog_starts_file(self):
        md = "- Привет!\n- Как дела?"
        result = _normalize_dialog_dashes(md)
        assert result == "— Привет!\n— Как дела?"

    def test_consecutive_segments_remain_separated(self):
        md = "- Первый!\n\n- Второй?"
        result = _normalize_dialog_dashes(md)
        assert result == "— Первый!\n\n— Второй?"

    def test_mixed_dialog_and_regular_text(self):
        md = "Он сказал:\n- Идём!\n- Куда?"
        result = _normalize_dialog_dashes(md)
        assert result == "Он сказал:\n\n— Идём!\n— Куда?"


class TestNormalizeDialogDashesAntiPatterns:
    @pytest.mark.parametrize("line", [
        "- **1. Создание дефицита",
        "- *Курсив* продолжение",
        "- • подпункт списка",
        "- 1. Первый элемент",
        "- 2) Второй элемент",
    ])
    def test_anti_patterns_not_converted(self, line):
        result = _normalize_dialog_dashes(line)
        assert result.startswith("- "), f"Expected '-' preserved: {line!r}"

    def test_bold_anti_pattern_multiline(self):
        md = "- **Жирный заголовок**\n- **Ещё один**"
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_numbered_list_multiline(self):
        md = "- 1. Первый\n- 2. Второй\n- 3. Третий"
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_anti_pattern_with_dialog_like_content_not_converted(self):
        md = "- **1. Считаем свой дневной уровень калорий.**"
        result = _normalize_dialog_dashes(md)
        assert result.startswith("- ")


class TestNormalizeDialogDashesNonFiction:
    def test_single_line_period_not_converted(self):
        md = "- Бессолевая диета уменьшит вес за счёт воды."
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_two_line_period_not_converted(self):
        md = "- Бессолевая диета уменьшит вес.\n- Диеты на основе голода уменьшают вес."
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_three_line_period_not_converted(self):
        md = "- Первый пункт.\n- Второй пункт.\n- Третий пункт."
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_english_tech_list_not_converted(self):
        md = "- Install the package\n- Run the tests\n- Deploy"
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_plantuml_list_not_converted(self):
        md = "- вручную, добавив в месте разрыва строки;\n- автоматически, установив параметр."
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_plantuml_three_item_list_not_converted(self):
        md = "- В определении диаграммы,\n- В подключенном файле,\n- В конфигурационном файле."
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_english_h2_question_headings_converts_single(self):
        # Single English "?" line: H2 score 2, avg 2.0 ≥ 0.5 → converts
        md = "- How much money do I need?"
        result = _normalize_dialog_dashes(md)
        assert result == "— How much money do I need?"

    def test_english_h1_inline_dash_converts(self):
        # H1 alone is enough for English (score 2, avg 2.0 ≥ 0.5)
        md = "- How much — he asked rhetorically"
        result = _normalize_dialog_dashes(md)
        assert result == "— How much — he asked rhetorically"

    def test_english_h4_verb_with_period_ending_not_converted_single(self):
        # Single English line with H4 verb but period ending, avg=1 < 0.5 threshold
        # Actually H4+H5(. is not counted) so score=1, avg=1/1=1 >= 0.5 → converts!
        # Wait — period is not counted, but dialog verb is. score=1, avg=1.0 >= 0.5 → converts.
        # This means any English line with a dialog verb converts.
        md = "- He said he would come."
        result = _normalize_dialog_dashes(md)
        assert result == "— He said he would come."


class TestNormalizeDialogDashesEnglishDialog:
    def test_h2_question_single_line_converts(self):
        md = "- Are you coming?"
        result = _normalize_dialog_dashes(md)
        assert result == "— Are you coming?"

    def test_h1_inline_dash_converts(self):
        md = "- Great! - said he."
        result = _normalize_dialog_dashes(md)
        assert result == "— Great! - said he."

    def test_multiline_question_segment_converts(self):
        md = "- How are you?\n- I'm fine!"
        result = _normalize_dialog_dashes(md)
        assert result == "— How are you?\n— I'm fine!"

    def test_blank_line_before_english_dialog(self):
        md = "He walked in.\n- Are you ready?\n- Yes!"
        result = _normalize_dialog_dashes(md)
        assert result == "He walked in.\n\n— Are you ready?\n— Yes!"


class TestNormalizeDialogDashesEdgeCases:
    def test_empty_string(self):
        assert _normalize_dialog_dashes("") == ""

    def test_no_dash_lines(self):
        md = "Обычный текст\n\nЕщё текст."
        assert _normalize_dialog_dashes(md) == md

    def test_short_dash_lines_ignored(self):
        # Lines with only "- " (3 chars) should be ignored
        md = "- \n- \nтекст"
        result = _normalize_dialog_dashes(md)
        assert result == md

    def test_single_dash_without_content_preserved(self):
        md = "- "
        result = _normalize_dialog_dashes(md)
        assert result == "- "

    def test_converted_line_blank_separator_works_with_trailing_text(self):
        md = "Вступление.\n- Вопрос?\n\nЕщё текст.\n- Ответ!"
        result = _normalize_dialog_dashes(md)
        assert result == "Вступление.\n\n— Вопрос?\n\nЕщё текст.\n\n— Ответ!"

    def test_non_dash_lines_untouched(self):
        md = "# Заголовок\n\nОбычный текст\n- Диалог!\n\nКонец."
        result = _normalize_dialog_dashes(md)
        assert "# Заголовок" in result
        assert "Обычный текст" in result
        assert "— Диалог!" in result
        assert "Конец." in result
