"""Issue #397: mobile speed before the Christmas ads. Static checks (no PHP
runtime here): Clarity is delayed only where the #301 gate applies, keeps the
queue stub the consent replay needs, homepages join the gate through its
filter, homepage hero preloads match the template, and the shared loader
never injects twice. A node run checks the loader's behaviour."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "site/theme"
INC = (ROOT / "inc/mobile-lcp-397.php").read_text(encoding="utf-8")
DELAY = (ROOT / "inc/delayed-third-party.php").read_text(encoding="utf-8")
FUNCTIONS = (ROOT / "functions.php").read_text(encoding="utf-8")
FRONT = (ROOT / "front-page.php").read_text(encoding="utf-8")
HOME_CSS = (ROOT / "assets/css/homepage.css").read_text(encoding="utf-8")


def block(src, start, end="\n}"):
    i = src.index(start)
    return src[i: src.index(end, i)]


def loader_js():
    fn = block(DELAY, "function molosoc_delayed_third_party_loader_js()")
    return "".join(re.findall(r"'((?:[^'\\]|\\.)*)'", fn)).replace("\\'", "'")


class Wiring(unittest.TestCase):
    def test_required_once_after_the_delayed_tag_file(self):
        self.assertEqual(FUNCTIONS.count("require_once get_stylesheet_directory() . '/inc/mobile-lcp-397.php';"), 1)
        self.assertLess(FUNCTIONS.index("/inc/delayed-third-party.php';"), FUNCTIONS.index("/inc/mobile-lcp-397.php';"))

    def test_homepages_join_the_gate_via_its_filter_only(self):
        self.assertIn("add_filter( 'molosoc_delayed_third_party_enabled', function ( $enabled ) {\n\treturn $enabled || is_front_page();", INC)
        # cart/checkout/thank-you guards in the gate run before the filter is applied
        gate = block(DELAY, "function molosoc_delayed_third_party_enabled()")
        self.assertLess(gate.index("is_checkout()"), gate.index("apply_filters( 'molosoc_delayed_third_party_enabled'"))


class Clarity(unittest.TestCase):
    def test_swap_only_on_gated_pages_and_at_the_plugins_priority(self):
        fn = block(INC, "function molosoc_lcp397_swap_clarity()")
        self.assertIn("! molosoc_delayed_third_party_enabled()", fn)
        self.assertIn("function_exists( 'clarity_add_script_to_header' )", fn)
        self.assertIn("$priority = has_action( 'wp_head', 'clarity_add_script_to_header' );", fn)
        self.assertIn("remove_action( 'wp_head', 'clarity_add_script_to_header', $priority );", fn)
        self.assertIn("add_action( 'wp_head', 'molosoc_lcp397_clarity_head', $priority );", fn)
        self.assertIn("add_action( 'template_redirect', 'molosoc_lcp397_swap_clarity' );", INC)

    def test_stub_placeholder_and_same_tag_url(self):
        head = block(INC, "function molosoc_lcp397_clarity_head()")
        self.assertIn("window.clarity=window.clarity||function(){(window.clarity.q=window.clarity.q||[]).push(arguments);};", head)
        self.assertIn('type="text/plain" id="molosoc-clarity-js" data-molosoc-delayed-src="%s"', head)
        self.assertIn("molosoc_delayed_third_party_loader_js()", head)
        src = block(INC, "function molosoc_lcp397_clarity_src()")
        self.assertIn("get_option( 'clarity_project_id' )", src)
        self.assertIn("'https://www.clarity.ms/tag/' . rawurlencode( $id ) . '?ref=wordpress'", src)

    def test_consent_replay_still_uses_the_stub(self):
        self.assertIn("add_action( 'wp_head', 'molosoc_clarity_consent_replay', 11 );", FUNCTIONS)
        self.assertIn("w.clarity('consentv2', {", FUNCTIONS)

    def test_meta_pixel_and_consent_untouched(self):
        code = re.sub(r"/\*.*?\*/", "", INC, flags=re.S).lower()
        for word in ("facebook", "fbq", "wpconsent", "text/plain\" data-wpconsent", "gtag(", "datalayer"):
            self.assertNotIn(word, code, word)


class HomePreloads(unittest.TestCase):
    def test_hero_photo_preload_matches_the_picture_source(self):
        fn = block(INC, "function molosoc_lcp397_home_preloads()")
        self.assertIn("if ( ! is_front_page() ) {", fn)
        self.assertIn('imagesrcset="%s 900w, %s 2200w" imagesizes="100vw"', fn)
        self.assertIn("homepage-hero-preview-graded-mobile.webp' ); ?> 900w", FRONT)
        self.assertIn("homepage-hero-preview-graded.webp' ); ?> 2200w", FRONT)
        self.assertIn('sizes="100vw"', FRONT)
        self.assertIn("add_action( 'wp_head', 'molosoc_lcp397_home_preloads', 1 );", INC)

    def test_background_preload_is_the_css_url(self):
        url = "https://molosoc.com/wp-content/uploads/2026/04/hero-bg-v2-nqbEYtifYWW4XirFSK5h8z.webp"
        self.assertIn(url, INC)
        self.assertIn(f'url("{url}")', HOME_CSS)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class LoaderBehaviour(unittest.TestCase):
    def test_two_copies_inject_each_placeholder_once_after_load_plus_4s(self):
        js = loader_js()
        harness = r"""
const vm=require('vm');let appended=[];let timers=[];const listeners={};
function el(src){const a={};return {getAttribute:k=>k==='data-molosoc-delayed-src'?src:a[k],setAttribute:(k,v)=>{a[k]=v},_a:a};}
const ph=[el('https://a/clarity'),el('https://b/gtag')];
const document={readyState:'complete',head:{appendChild:s=>appended.push(s.src)},createElement:()=>({}),
 querySelectorAll:q=>ph.filter(p=>!(q.includes(':not([data-molosoc-injected])')&&p._a['data-molosoc-injected']))};
const window={addEventListener:(n,f)=>{(listeners[n]=listeners[n]||[]).push(f)},removeEventListener:()=>{},
 setTimeout:(f,ms)=>timers.push([f,ms])};
const ctx={document,window};vm.createContext(ctx);
vm.runInContext(process.argv[1],ctx);vm.runInContext(process.argv[1],ctx);
if(appended.length!==0)throw new Error('injected before the timer');
if(timers.length!==2||timers.some(t=>t[1]!==4000))throw new Error('timers '+JSON.stringify(timers.map(t=>t[1])));
timers.forEach(t=>t[0]());
console.log(JSON.stringify(appended));
"""
        out = subprocess.run(["node", "-e", harness, js], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), '["https://a/clarity","https://b/gtag"]')


if __name__ == "__main__":
    unittest.main()
