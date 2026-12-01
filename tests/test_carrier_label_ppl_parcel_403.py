"""Issue #403: false `ppl_parcel_missing` on the first real PPL order (#1149).

The PPL CZ 1.1.3 plugin's order → ShipmentModel conversion sets hasParcel and a
ParcelAddressModel from the shipping item meta `pplcz_parcelshop_data`, but that model never
carries the access point code (ParcelDataModelDenormalizer does not copy it). The old check
read `$model->getParcel()->getCode()` → always empty → every SMAR/SBOX order was refused.

These tests build the facts through the real molosoc_lppl_facts() from a real-shaped order
(shipping item meta exactly as on #1149, nothing injected) via a mirror of the plugin's
OrderToModel (tests/fixtures/ppl_parcel_stub_403.php).
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MU = ROOT / "site/mu-plugins"
STUB = ROOT / "tests/fixtures/ppl_parcel_stub_403.php"
FILES = [MU / f for f in (
    "molosoc-carrier-label-auto.php", "molosoc-carrier-label-delivery.php",
    "molosoc-carrier-label-dispatch.php", "molosoc-carrier-label-live.php",
    "molosoc-carrier-label-ppl.php")]
HAVE_PHP = shutil.which("php") is not None


def q(x):
    raw = json.dumps(x, ensure_ascii=False).replace("\\", "\\\\").replace("'", "\\'")
    return "json_decode('%s',true)" % raw


def php(code):
    pre = ("define('ABSPATH','/x/'); function add_action(){} require %s; " % json.dumps(str(STUB)) +
           " ".join("require %s;" % json.dumps(str(f)) for f in FILES))
    out = subprocess.run(["php", "-r", pre + code], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def parcelshop(code="KM12345678", type_="ParcelShop", country="CZ", **kw):
    """`pplcz_parcelshop_data` as the plugin's checkout stores it (pplcz_normalize of ParcelDataModel)."""
    d = {"name": "Trafika U Nádraží", "code": code, "country": country, "street": "Nádražní 1",
         "city": "Praha", "zipCode": "11000", "id": 987654, "accessPointType": type_,
         "gps": {"latitude": 50.08, "longitude": 14.43}}
    d.update(kw)
    return d


def order(method="pplcz_SMAR", meta="default", payment="cod", extra_items=()):
    item_meta = {} if meta is None else {"pplcz_parcelshop_data": parcelshop() if meta == "default" else meta}
    return [[method, item_meta]] + list(extra_items)


def run(items, payment="cod", tamper=""):
    """Facts + check through the real molosoc_lppl_facts()/molosoc_lppl_check()."""
    code = ("$o=molosoc_t403_order(%s,%s); $m=molosoc_t403_order_to_model($o); %s"
            "$f=molosoc_lppl_facts($o,$m,null); $old=$m->getParcel() ? $m->getParcel()->getCode() : null;"
            "echo json_encode([molosoc_lppl_check($f), $f, $old]);") % (q(items), json.dumps(payment), tamper)
    return php(code)


@unittest.skipUnless(HAVE_PHP, "php not installed")
class RealShapedOrder(unittest.TestCase):
    def test_order_1149_shape_passes(self):
        why, f, old = run(order())
        # Root cause: the plugin's model has the pickup point but not its code.
        self.assertIsNone(old)
        self.assertTrue(f["has_parcel"])
        self.assertEqual(f["parcel_code"], "KM12345678")
        self.assertEqual(f["parcel_meta"], {"code": "KM12345678", "type": "ParcelShop", "country": "CZ"})
        self.assertEqual(why, "")

    def test_smar_accepts_every_type_the_plugin_allows(self):
        for t in ("ParcelShop", "ParcelBox", "AlzaBox"):
            self.assertEqual(run(order(meta=parcelshop(type_=t)))[0], "", t)
            self.assertEqual(run(order(meta=parcelshop(type_=t)), payment="comgate")[0], "", t)

    def test_sbox_only_parcelbox(self):
        self.assertEqual(run(order("pplcz_SBOX", parcelshop(type_="ParcelBox")))[0], "")
        for t in ("ParcelShop", "AlzaBox", "", "Depot"):
            self.assertEqual(run(order("pplcz_SBOX", parcelshop(type_=t)))[0], "ppl_parcel_type_unexpected", t)
        self.assertEqual(run(order(meta=parcelshop(type_="Depot")))[0], "ppl_parcel_type_unexpected")

    def test_without_pickup_point_still_refuses(self):
        for method in ("pplcz_SMAR", "pplcz_SBOX"):
            self.assertEqual(run(order(method, None))[0], "ppl_parcel_missing", method)
            self.assertEqual(run(order(method, parcelshop(code="")))[0], "ppl_parcel_missing", method)
            self.assertEqual(run(order(method, parcelshop(code="  ")))[0], "ppl_parcel_missing", method)
            self.assertEqual(run(order(method, ""))[0], "ppl_parcel_missing", method)

    def test_unusable_meta_refuses(self):
        self.assertEqual(run(order(meta="garbage"))[0], "ppl_parcel_missing")
        self.assertEqual(run(order(meta=parcelshop(code=["KM1"])))[0], "ppl_parcel_missing")
        self.assertEqual(run(order(meta=parcelshop(country="SK")))[0], "ppl_parcel_mismatch")

    def test_code_sent_to_ppl_must_be_the_chosen_one(self):
        # The plugin's ParcelData row the model points to holds another code → refuse.
        tamper = "\\PPLCZ\\Data\\ParcelData::$rows[$m->getParcel()->getId()]='KM99999999';"
        self.assertEqual(run(order(), tamper=tamper)[0], "ppl_parcel_mismatch")
        # The row is gone (unknown parcel_id) → nothing would reach PPL → missing.
        tamper = "$m->getParcel()->setId(424242);"
        self.assertEqual(run(order(), tamper=tamper)[0], "ppl_parcel_missing")
        # Model without a parcel (has_parcel false) although the meta is set → missing.
        tamper = "$m->hasParcel=false;"
        self.assertEqual(run(order(), tamper=tamper)[0], "ppl_parcel_missing")

    def test_priv_unchanged(self):
        self.assertEqual(run(order("pplcz_PRIV", None))[0], "")
        self.assertEqual(run(order("pplcz_PRIV"))[0], "ppl_parcel_unexpected")

    def test_other_refusals_unchanged(self):
        self.assertEqual(run(order(extra_items=[["pplcz_PRIV", {}]]))[0], "ppl_method_ambiguous")
        self.assertEqual(run(order("pplcz_CONN"))[0], "ppl_method_unknown")
        self.assertEqual(run(order(), tamper="$m->sender=new \\PPLCZ\\Model\\Model\\AddrModel('CZ',1);")[0],
                         "ppl_sender_mismatch")
        self.assertEqual(run(order(), tamper="$m->codValue='500.00';")[0], "ppl_cod_mismatch")
        self.assertEqual(run(order(), tamper="$m->packages=[1,2];")[0], "ppl_packages_unexpected")

    def test_meta_read_from_the_ppl_item_only(self):
        # A non-PPL shipping item with the same meta key is ignored; the plugin reads the pplcz_* item.
        items = [["flat_rate", {"pplcz_parcelshop_data": parcelshop(code="KM00000001")}]] + order()
        why, f, _ = run(items)
        self.assertEqual((why, f["parcel_meta"]["code"]), ("", "KM12345678"))

    def test_fields_pure(self):
        r = php("echo json_encode([molosoc_lppl_parcel_fields(null), molosoc_lppl_parcel_fields('x'),"
                "molosoc_lppl_parcel_fields((object)['code'=>' KM1 ','accessPointType'=>'ParcelBox','country'=>'CZ'])]);")
        self.assertEqual(r, [[], [], {"code": "KM1", "type": "ParcelBox", "country": "CZ"}])


@unittest.skipUnless(HAVE_PHP, "php not installed")
class SourceContract(unittest.TestCase):
    def test_code_not_read_from_the_model(self):
        import re
        code = re.sub(r"/\*.*?\*/", "", (MU / "molosoc-carrier-label-ppl.php").read_text(encoding="utf-8"), flags=re.S)
        self.assertNotIn("->getCode()", code)
        self.assertIn("'pplcz_parcelshop_data'", code)
        self.assertIn("new \\PPLCZ\\Data\\ParcelData( $id )", code)


if __name__ == "__main__":
    unittest.main()
