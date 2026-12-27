"""A real deadline on file never switches the urgency check off: day-tied words fail, other dates fail, past deadlines fail."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_brief as V  # noqa: E402
from test_brief import ADS, CLIENT, PICKED_MD, check, make_brief  # noqa: E402

TODAY = date(2026, 12, 19)


def client(deadline):
    c = copy.deepcopy(CLIENT)
    c["offer"]["deadline"] = deadline
    return c


def run_with(text, deadline, today=TODAY):
    b = make_brief()
    b["ideas"][0]["copy"]["primary_texts"][0] = text
    return check(b, client=client(deadline), today=today)


class TestDeadlineDate(unittest.TestCase):
    def test_ends_tomorrow_with_a_january_15_deadline_fails(self):
        errs = run_with("Our new patient price ends tomorrow", "2027-01-15")[0]
        self.assertTrue(any("'tomorrow'" in e and "Name the date instead" in e for e in errs), errs)

    def test_naming_the_deadline_passes(self):
        self.assertEqual(run_with("Doors close January 15", "2027-01-15")[0], [])
        self.assertEqual(run_with("Doors close January 15", "January 15, 2027")[0], [])

    def test_general_words_pass_with_a_date_deadline(self):
        self.assertEqual(run_with("The new patient price ends soon, before it closes", "2027-01-15")[0], [])

    def test_another_date_fails(self):
        errs = run_with("Doors close January 20", "2027-01-15")[0]
        self.assertTrue(any("'January 20'" in e and "not the deadline on file" in e for e in errs), errs)

    def test_past_deadline_fails(self):
        errs = run_with("Doors close January 15", "2026-01-15")[0]
        self.assertTrue(any("already past" in e for e in errs), errs)

    def test_other_day_tied_words_fail(self):
        for t in ("Book today", "Only 3 days left", "Last day for this price", "Ends Friday", "Book tonight"):
            errs = run_with(t, "2027-01-15")[0]
            self.assertTrue(any("only true on the day the ad is seen" in e for e in errs), t)

    def test_no_deadline_unchanged(self):
        for t in ("Hurry, this offer ends Friday", "Limited time only", "Doors close soon"):
            errs = run_with(t, None)[0]
            self.assertTrue(any("No fake deadline" in e for e in errs), t)

    def test_a_fraction_is_not_a_date(self):
        self.assertEqual(run_with("3/4 of new patients book a second visit", "2027-01-15")[0], [])


class TestDeadlineWords(unittest.TestCase):
    SEATS = "when the 20 seats are gone"

    def test_general_words_pass_with_a_note(self):
        errs, warns = run_with("Book before it closes", self.SEATS)
        self.assertEqual(errs, [])
        self.assertTrue(any(w.startswith(V.NOTE) and "not a date" in w for w in warns))

    def test_day_tied_words_still_fail(self):
        errs = run_with("Last chance today", self.SEATS)[0]
        self.assertTrue(any("only true on the day the ad is seen" in e for e in errs), errs)


def run_rta(text, reason_to_act, deadline=None, pool_extra=None):
    c = client(deadline)
    c["offer"]["reason_to_act"] = reason_to_act
    if pool_extra:
        c["offer"]["proof"] = list(c["offer"]["proof"]) + [pool_extra]
    b = make_brief()
    b["ideas"][0]["copy"]["primary_texts"][0] = text
    return check(b, client=c, today=TODAY)[0]


class TestEveryUrgencyMatch(unittest.TestCase):
    """R2-F10: every match is checked, and only offer.reason_to_act can allow one when there is no deadline."""

    def test_hurry_in_a_fact_does_not_let_hurry_through(self):
        errs = run_rta("Hurry, offer ends today", "", pool_extra="Families in a hurry love our early hours")
        self.assertTrue(any("'Hurry'" in e for e in errs), errs)
        self.assertTrue(any("'today'" in e for e in errs), errs)

    def test_a_true_limit_in_reason_to_act_passes(self):
        self.assertEqual(run_rta("Only 20 seats in each class", "Only 20 seats"), [])

    def test_one_allowed_and_one_not_allowed_fails(self):
        errs = run_rta("Only 20 seats in each class. Act now", "Only 20 seats")
        self.assertTrue(any("'Act now'" in e for e in errs), errs)
        self.assertFalse(any("Only 20 seats" in e for e in errs), errs)

    def test_day_tied_fails_even_when_reason_to_act_says_it(self):
        errs = run_rta("Last day to join", "Last day to join is the 1st")
        self.assertTrue(any("only true on the day the ad is seen" in e for e in errs), errs)

    def test_reason_to_act_none_and_calm_copy_passes(self):
        self.assertEqual(run_rta("Bake along with the club each week", "none"), [])


class TestMoreForms(unittest.TestCase):
    """R2-F11: more day-tied forms, more date forms, and the same-sentence date rule."""

    def test_ends_in_2_days_fails(self):
        for t in ("Ends in 2 days", "Doors close in 3 hours", "Only 2 days to go"):
            errs = run_with(t, "2027-01-15")[0]
            self.assertTrue(any("only true on the day the ad is seen" in e for e in errs), t)

    def test_a_result_in_n_days_is_not_urgency(self):
        self.assertEqual(run_with("Most members bake a good loaf in 14 days", "2027-01-15")[0], [])

    def test_slash_date_next_to_a_deadline_word_is_read(self):
        errs = run_with("Ends 12/31", "2027-01-15")[0]
        self.assertTrue(any("'12/31'" in e and "not the deadline on file" in e for e in errs), errs)
        self.assertEqual(run_with("Ends 1/15", "2027-01-15")[0], [])

    def test_day_month_year_date_is_read(self):
        self.assertEqual(run_with("Ends 31 December 2027", "2027-12-31")[0], [])
        errs = run_with("Ends 30 Dec", "2027-12-31")[0]
        self.assertTrue(any("'30 Dec'" in e for e in errs), errs)
        self.assertEqual(V.deadline_date("31 December 2027", TODAY), date(2027, 12, 31))

    def test_a_pool_date_used_as_the_deadline_fails(self):
        errs = run_rta("Doors close January 20", "", deadline="2027-01-15", pool_extra="Open house on January 20")
        self.assertTrue(any("'January 20'" in e for e in errs), errs)

    def test_proof_line_date_with_no_deadline_word_passes(self):
        self.assertEqual(run_rta("212 members, counted 2026-01-05", "", deadline="2027-01-15",
                                 pool_extra="212 members, counted 2026-01-05"), [])

    def test_fraction_is_still_not_a_date(self):
        self.assertEqual(V.dates_in("3/4 of patients book again"), [])
        self.assertEqual(run_with("3/4 of patients book again", "2027-01-15")[0], [])

    def test_month_words_inside_other_words_are_not_dates(self):
        self.assertEqual(V.dates_in("3 marketing tips, decide 4 things"), [])

    def test_deadline_date_with_no_deadline_on_file_fails(self):
        errs = run_rta("Ends 12/31", "")
        self.assertTrue(any("'12/31'" in e and "offer.deadline is empty" in e for e in errs), errs)


class TestCliToday(unittest.TestCase):
    def test_today_flag_sets_the_past_check(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "client.json").write_text(json.dumps(client("2027-01-15")))
            (d / "research").mkdir()
            (d / "research" / "picked.md").write_text(PICKED_MD)
            (d / "research" / "ads-raw.json").write_text(json.dumps({"ads": ADS}))
            (d / "brief.json").write_text(json.dumps(make_brief()))
            for today, want in (("2026-12-19", 0), ("2027-02-01", 1)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = V.main([str(d / "brief.json"), "--client", str(d / "client.json"), "--today", today])
                self.assertEqual(code, want, out.getvalue())


if __name__ == "__main__":
    unittest.main()
