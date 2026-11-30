"""Issue #399: terms line above the place-order button, one CZ name for the
COD surcharge, and landing copy that states shipping 79-109 Kč + COD 29 Kč."""
import os
import shutil
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEANUP = os.path.join(REPO, "site/theme/inc/checkout-cleanup.php")
XMAS = open(os.path.join(REPO, "site/theme/template-parts/landing-xmas.php"), encoding="utf-8").read()
BF = open(os.path.join(REPO, "site/theme/inc/landing-bf.php"), encoding="utf-8").read()
CSS = open(os.path.join(REPO, "site/theme/assets/css/checkout.css"), encoding="utf-8").read()

STUB = r"""<?php
define('ABSPATH', '/');
$GLOBALS['lang'] = $argv[1];
$GLOBALS['hooks'] = array();
function pll_current_language() { return $GLOBALS['lang']; }
function add_filter($h, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$h][] = array($f, $p); }
function add_action($h, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$h][] = array($f, $p); }
function home_url($p = '') { return 'https://molosoc.test' . $p; }
function esc_url($u) { return $u; }
function esc_html($s) { return htmlspecialchars($s, ENT_QUOTES); }
require %r;
class Cart { public $f; function __construct($f) { $this->f = $f; } function get_fees() { return $this->f; } }
$fees = array((object) array('name' => 'Přirážka za dobírku', 'amount' => 29), (object) array('name' => 'Příplatek za dobírku', 'amount' => 29), (object) array('name' => 'Jiný poplatek', 'amount' => 5));
molosoc_cz_cod_fee_rename(new Cart($fees));
echo json_encode(array_map(function ($f) { return $f->name; }, $fees), JSON_UNESCAPED_UNICODE), "\n";
ob_start(); molosoc_checkout_terms_notice(); echo ob_get_clean(), "\n";
echo json_encode($GLOBALS['hooks']['woocommerce_review_order_before_submit']), "\n";
echo json_encode($GLOBALS['hooks']['woocommerce_cart_calculate_fees']), "\n";
"""


def run(lang):
    out = subprocess.run(["php", "-r", "eval('?>' . file_get_contents('php://stdin'));", lang],
                         input=STUB % CLEANUP, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


@unittest.skipUnless(shutil.which("php"), "php not installed")
class Checkout399(unittest.TestCase):
    def test_cz_cod_fee_has_one_name_amount_untouched(self):
        names, *_ = run("cz")
        self.assertEqual(names, '["Příplatek za dobírku","Příplatek za dobírku","Jiný poplatek"]')

    def test_en_fee_names_left_to_woocommerce_lang(self):
        names, *_ = run("en")
        self.assertEqual(names, '["Přirážka za dobírku","Příplatek za dobírku","Jiný poplatek"]')

    def test_terms_line_links_terms_and_privacy_cz_en(self):
        cz = run("cz")[1]
        self.assertIn("Odesláním objednávky souhlasíte s", cz)
        self.assertIn('href="https://molosoc.test/obchodni-podminky/"', cz)
        self.assertIn('href="https://molosoc.test/zasady-ochrany-osobnich-udaju/"', cz)
        en = run("en")[1]
        self.assertIn("By placing your order you agree to our", en)
        self.assertIn('href="https://molosoc.test/terms-of-services/"', en)
        self.assertIn('href="https://molosoc.test/privacy-policies/"', en)
        for html in (cz, en):
            self.assertNotIn("<input", html)  # information only: no new checkbox

    def test_hooks(self):
        self.assertIn("molosoc_checkout_terms_notice", run("cz")[2])
        self.assertIn('["molosoc_cz_cod_fee_rename",%d]' % (2**63 - 1), run("cz")[3])


class Landing399(unittest.TestCase):
    def test_landings_state_shipping_range_and_cod_fee(self):
        for src, f in ((XMAS, "$lpx_fcz"), (BF, "$f")):
            self.assertIn("'Doprava %%d–%%d Kč · dobírka +%%d Kč', %s['ship_from'], %s['ship_to'], %s['cod_fee']" % (f, f, f), src)
            self.assertIn("dobírka stojí %d Kč navíc", src)
            self.assertIn("molosoc_cod_cz_text() . sprintf( ' Příplatek %%d Kč.', %s['cod_fee'] )" % f, src)
            self.assertNotIn("můžete platit i dobírkou", src)

    def test_css_rule(self):
        self.assertIn(".woocommerce-checkout .molosoc-checkout-terms", CSS)


if __name__ == "__main__":
    unittest.main()
