"""Issue #406 — Christmas pages: one-tap buying (static checks; no PHP CLI here).

Clarity 7-9 Dec: 14 ad visits, nobody tapped a set, a size or "Do košíku".
Size M is pre-selected in every pair row, the hero gets "Koupit – 1 pár 209 Kč"
(a plain link to the existing server path), a scroll link and three answers,
and a bottom buy bar replaces the scroll-only pill on phones. The Black Friday
pages that render the same template stay as they were. The 390 px layout,
the click flows and the live cart (1 x M = 209 Kč, 3 x M = 607 Kč) are covered
by tests/e2e/xmas-first-screen-373.spec.mjs.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "site" / "theme"
PART = (ROOT / "template-parts" / "landing-xmas.php").read_text(encoding="utf-8")
INC = (ROOT / "inc" / "landing-xmas.php").read_text(encoding="utf-8")
JS = (ROOT / "assets" / "js" / "landing-xmas.js").read_text(encoding="utf-8")
CSS = (ROOT / "assets" / "css" / "landing-xmas.css").read_text(encoding="utf-8")
STYLE = (ROOT / "style.css").read_text(encoding="utf-8")


class Defaults(unittest.TestCase):
    def test_christmas_only_never_black_friday(self):
        self.assertIn("$lpx_onetap  = ! $lpx_bf;", PART)
        self.assertIn("<?php if ( $lpx_onetap ) : // Issue #406: one tap to the checkout", PART)
        self.assertIn("<?php if ( $lpx_onetap ) : // Issue #406: bottom buy bar", PART)

    def test_m_pre_selected_l_only_when_m_is_sold_out(self):
        self.assertIn(
            "$lpx_default = ( ! $lpx_buyable || isset( $lpx_avail['M'] ) ) ? 'M' : ( isset( $lpx_avail['L'] ) ? 'L' : '' );",
            PART,
        )
        self.assertIn("<?php echo $key === $lpx_default ? ' checked' : '';", PART)
        self.assertIn("$lpx_default, $lpx_icon ) {", PART)  # captured by the picker closure

    def test_quick_link_uses_the_existing_server_path(self):
        self.assertIn("molosoc_xmas_buy_url( array( $lpx_default ), $lpx_lang )", PART)
        self.assertIn("function molosoc_xmas_buy_url( array $sizes, $lang )", INC)
        self.assertEqual(PART.count("data-lpx-quick rel=\"nofollow\""), 1)
        self.assertEqual(PART.count("data-lpx-bar-go rel=\"nofollow\""), 1)


class Copy(unittest.TestCase):
    def test_cz_copy_is_the_brief(self):
        self.assertIn("'quick'      => 'Koupit – 1 pár',", PART)
        self.assertIn("'quick_more' => 'Vybrat 2–3 páry nebo velikost L ↓',", PART)
        self.assertIn("'Doprava od %d Kč (PPL výdejní místo / AlzaBox) · platba kartou, převodem nebo na dobírku (+%d Kč)'", PART)
        self.assertIn("'Objednejte do %s – doručíme před Vánoci'", PART)
        self.assertIn("'bar_cta'    => 'Koupit',", PART)

    def test_en_copy_has_no_cash_on_delivery(self):
        en = PART[PART.index("'en' => array("):]
        en = en[: en.index("'bundle_p'")]
        self.assertIn("'quick'      => 'Buy – 1 pair',", en)
        hero = en[en.index("'hero_facts'"): en.index("'bar_1'")]
        shown = " ".join(re.findall(r"sprintf\( '([^']*)'", hero)).lower()
        self.assertIn("pay by card or bank transfer", shown)
        self.assertNotRegex(shown, r"cash on delivery|\bcod\b|dobírk")

    def test_prices_untouched(self):
        self.assertIn("$default = array( 1 => 209 );", INC)
        self.assertIn("$default[ $slot ] = 199;", INC)
        self.assertNotRegex(re.sub(r"/\*.*?\*/|//[^\n]*", "", JS, flags=re.S), r"\b(209|199|408|607)\b")


class Script(unittest.TestCase):
    def test_untouched_rows_follow_pair_one(self):
        self.assertIn('row.setAttribute( "data-lpx-touched", "1" );', JS)
        self.assertIn("touched( group, n )", JS)

    def test_tap_on_already_checked_size_counts_as_the_visitors_pick(self):
        # Codex on 3f36c83: clicking the pre-checked M fires no "change", so the
        # touched marker is also set from "click", in both pickers at once.
        fn = JS[JS.index("function markTouched( n )"):JS.index("function sync( source )")]
        self.assertIn("groups.forEach(", fn)
        self.assertIn('row.setAttribute( "data-lpx-touched", "1" );', fn)
        click = JS[JS.index("fires no \"change\""):JS.index("// Issue #364: − / + on the counters")]
        self.assertIn('group.addEventListener( "click", function ( e ) {', click)
        self.assertIn('indexOf( "lpx-size-" ) !== 0', click)
        self.assertIn('markTouched( row.getAttribute( "data-lpx-pair" ) );', click)

    def test_bar_buys_the_picker_choice_and_hides_near_hero_and_pickers(self):
        self.assertIn("go( groups[ 0 ] );", JS)
        self.assertIn("var watched = [ hero ].concat( groups );", JS)
        self.assertIn("bar.hidden = ! show;", JS)

    def test_quick_link_double_tap_guard(self):
        block = JS[JS.index('querySelectorAll( "a[data-lpx-quick]" )'):]
        self.assertIn("busy = true;", block[:1200])

    def test_quick_link_modified_click_does_not_lock_the_page(self):
        # Codex 4853140708: Ctrl/Cmd/Shift/Alt or non-primary clicks open checkout
        # elsewhere, so they must return before the page-wide busy lock.
        block = JS[JS.index('querySelectorAll( "a[data-lpx-quick]" )'):]
        block = block[:block.index("busy = true;")]
        for key in ("e.ctrlKey", "e.metaKey", "e.shiftKey", "e.altKey", "e.button !== 0", "e.defaultPrevented", '"target"'):
            self.assertIn(key, block)
        self.assertLess(block.index("e.metaKey"), block.index("if ( busy )"))


class Styles(unittest.TestCase):
    def test_hero_button_survives_the_373_hide_rule(self):
        self.assertIn(".lpx-hero > .lpx-hero__inner > .lpx-hero__copy > .lpb-btn.lpx-quick { display: flex; }", CSS)

    def test_bar_on_phones_only_and_pill_hidden_only_on_onetap_pages(self):
        block = CSS[CSS.index(".lpx-bar { display: none; }"):]
        self.assertIn("@media (max-width: 760px)", block)
        self.assertIn("main.lpx--onetap ~ .molosoc-sticky-cta { display: none; }", block)

    def test_version_bumped(self):
        v = re.search(r"Version: (\d+)\.(\d+)\.(\d+)", STYLE)
        self.assertGreaterEqual(tuple(int(x) for x in v.groups()), (0, 2, 130))


if __name__ == "__main__":
    unittest.main()
