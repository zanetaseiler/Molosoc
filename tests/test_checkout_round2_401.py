"""Issue #401: PPL picker as a labelled button, brand-ink checkout buttons,
smaller ship-to heading, Christmas deadline at the top of the checkout."""
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEANUP = os.path.join(REPO, "site/theme/inc/checkout-cleanup.php")
CSS = open(os.path.join(REPO, "site/theme/assets/css/checkout.css"), encoding="utf-8").read()

STUB = r"""<?php
define('ABSPATH', '/');
$GLOBALS['lang'] = $argv[1];
$GLOBALS['published'] = $argv[2] === '1';
$GLOBALS['today'] = $argv[3];
$GLOBALS['checkout'] = true;
$GLOBALS['hooks'] = array();
function pll_current_language() { return $GLOBALS['lang']; }
function add_filter($h, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$h][] = array($f, $p); }
function add_action($h, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$h][] = array($f, $p); }
function apply_filters($h, $v) { return $v; }
function current_time($f) { return $GLOBALS['today']; }
function is_checkout() { return $GLOBALS['checkout']; }
function home_url($p = '') { return 'https://molosoc.test' . $p; }
function esc_url($u) { return $u; }
function esc_html($s) { return htmlspecialchars($s, ENT_QUOTES); }
function wp_json_encode($v) { return json_encode($v, JSON_UNESCAPED_UNICODE); }
function molosoc_xmas_published() { return $GLOBALS['published']; }
function molosoc_xmas_facts($l) { return array('order_by' => $l === 'en' ? '18 December' : '18. prosince'); }
require %r;
ob_start(); molosoc_checkout_deadline_notice(); echo json_encode(ob_get_clean(), JSON_UNESCAPED_UNICODE), "\n";
ob_start(); molosoc_pplcz_link_label_script(); echo json_encode(ob_get_clean(), JSON_UNESCAPED_UNICODE), "\n";
echo json_encode($GLOBALS['hooks']['woocommerce_before_checkout_form']), "\n";
"""


def run(lang, published="1", today="2026-11-30"):
    out = subprocess.run(["php", "-r", "eval('?>' . file_get_contents('php://stdin'));", lang, published, today],
                         input=STUB % CLEANUP, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


@unittest.skipUnless(shutil.which("php"), "php not installed")
class Deadline401(unittest.TestCase):
    def test_cz_en_text_until_18_december(self):
        self.assertIn("Objednejte do 18. prosince, doručíme před Vánoci.", run("cz")[0])
        self.assertIn("molosoc-checkout-deadline", run("cz")[0])
        self.assertIn("Order by 18 December for delivery before Christmas.", run("en")[0])
        self.assertIn("Objednejte do 18. prosince", run("cz", today="2026-12-18")[0])

    def test_hidden_after_deadline_or_when_unpublished(self):
        self.assertEqual(run("cz", today="2026-12-19")[0], '""')
        self.assertEqual(run("en", today="2027-01-02")[0], '""')
        self.assertEqual(run("cz", published="0")[0], '""')

    def test_ppl_link_gets_accessible_name(self):
        cz, en = run("cz")[1], run("en")[1]
        self.assertIn("Vybrat výdejní místo", cz)
        self.assertIn("Choose pickup point", en)
        self.assertIn("aria-label", cz)
        self.assertIn("updated_checkout", cz)

    def test_hook(self):
        self.assertIn('"molosoc_checkout_deadline_notice",5', run("cz")[2])


class Css401(unittest.TestCase):
    def test_rules(self):
        for needle in (
            ".woocommerce-checkout #place_order",
            ".woocommerce-checkout .packeta-widget-button .button.alt",
            "var(--color-cta-bg, #0c1115)",
            'content: "Vybrat výdejní místo";',
            'content: "Choose pickup point";',
            ".woocommerce-checkout .pplcz-parcelshop-inner a.pplcz-select-parcelshop img",
            ".woocommerce-checkout h3#ship-to-different-address",
            ".woocommerce-checkout .molosoc-checkout-deadline",
        ):
            self.assertIn(needle, CSS)

    def test_no_has_selector_on_form_rows(self):
        # Issue #343: never hide/restyle via :has() on a generic wrapper.
        self.assertNotIn(":has(", CSS[CSS.index("Issue #401"):])


if __name__ == "__main__":
    unittest.main()
