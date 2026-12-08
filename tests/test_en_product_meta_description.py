"""EN product 364 prints the approved English meta description, never on the CZ URL."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "site/theme/inc/woocommerce-lang.php").read_text(encoding="utf-8")

EN_DESCRIPTION = (
    "Real before/after results, not filters. The reusable foot cover that locks in "
    "your favorite cream, cuts the mess, and makes your routine actually stick."
)


def body_of(fn):
    body = SRC[SRC.index("function %s(" % fn):]
    return body[: body.index("\n}\n")]


class EnProductMetaDescription(unittest.TestCase):
    def test_description_is_approved_copy(self):
        self.assertIn(EN_DESCRIPTION, body_of("molosoc_en_product_meta_description"))

    def test_gated_to_product_364_and_skips_czech(self):
        body = body_of("molosoc_en_product_meta_description")
        self.assertIn("MOLOSOC_PRODUCT_ID !== (int) get_queried_object_id()", body)
        self.assertIn("'cz' === pll_current_language()", body)
        self.assertIn("add_action( 'wp_head', 'molosoc_en_product_meta_description' )", SRC)

    def test_czech_description_still_present(self):
        self.assertIn("molosoc_cz_product_meta_description", SRC)


if __name__ == "__main__":
    unittest.main()
