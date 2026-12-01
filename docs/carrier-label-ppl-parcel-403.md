# PPL automation: false `ppl_parcel_missing` (Issue #403)

The PPL path (#391/#392, on for all eligible orders since 2026-11-30) refused its first real order, #1149 (`pplcz_SMAR`, COD), with `ppl_parcel_missing`. The pickup point was on the order. Nothing was created at PPL (fail-closed worked) and one alert was sent.

## Cause (verified in PPL CZ 1.1.3 source, tag `1.1.3` of `PPL-CZ/PPL-WooCommerce`)

- `ShipmentDataDenormalizer::OrderToModel()` (L240–271) does read the pickup point for a fresh order. It reads the `pplcz_parcelshop_data` meta of the `pplcz_*` shipping item through `ParcelDataModelTrait::getOrderCartData()`. It then finds or creates a `ParcelData` row with that code, sets `setHasParcel(true)` and `setParcel(ParcelAddressModel)`.
- `ParcelDataModelDenormalizer` (`ParcelData` → `ParcelAddressModel`) copies city, name, zip, street, country, lat/lng, type and id, but **never the code**. `ParcelAddressModel::getCode()` is always `null`.
- `molosoc_lppl_facts()` read `$model->getParcel()->getCode()`, so `parcel_code` was always `''`. **Every** SMAR/SBOX order was refused, not only orders nobody had opened in wp-admin. The #391 tests injected `parcel_code` directly and never used the real model shape.
- The plugin itself sends the right code: `ShipmentData::parcel_id` = `ParcelAddressModel::getId()`, and `CPLBatchShipmentDenormalizer` (L80–84) sends `ParcelData($parcel_id)->get_code()` as `parcelShopCode`.

## Fix (`site/mu-plugins/molosoc-carrier-label-ppl.php`)

The facts now carry two independent readings of the pickup point:

- `parcel_meta`: the pickup point the customer chose. It is read from the `pplcz_parcelshop_data` meta of the first `pplcz_*` shipping item, the same item the plugin reads. It holds `code`, `accessPointType` and `country`.
- `parcel_code`: the code PPL will actually receive. It is read from the plugin's `ParcelData` row that the model points to (`getParcel()->getId()`). A row that does not exist gives `''`.

For SMAR/SBOX, `molosoc_lppl_parcel_check()` requires all of the following:

| Reason | Condition |
|---|---|
| `ppl_parcel_missing` | The model has no parcel, the meta code is empty, or no `ParcelData` code would be sent. |
| `ppl_parcel_mismatch` (new) | The code that would be sent differs from the meta code, or the pickup point country is not `CZ`. |
| `ppl_parcel_type_unexpected` (new) | `accessPointType` is not allowed for the method. SMAR allows `ParcelShop`, `ParcelBox` and `AlzaBox`. SBOX allows `ParcelBox` only. These are the plugin's `MethodSetting` defaults; the COD variants SMAD/SBOD are the same. |

All other refusals, PRIV handling, the `creating`-before-create guarantee, adoption of manual shipments, the live-test limit and the OFF switch are unchanged. The stage step still re-checks the same facts on the very model it saves.

## Tests

- `tests/test_carrier_label_ppl_parcel_403.py` (new, 11 tests). It uses a real-shaped order: the shipping item meta is exactly the #1149 shape, and nothing is injected. The order is built through a mirror of the 1.1.3 `OrderToModel()` pickup point path (`tests/fixtures/ppl_parcel_stub_403.php`), and then goes through the real `molosoc_lppl_facts()` and `molosoc_lppl_check()`. The tests cover the following:
  - the #1149 shape passes;
  - SMAR passes with every allowed type, and SBOX passes only with ParcelBox;
  - an order without the meta, or with an empty code, still refuses;
  - a `ParcelData` row with a different code, or no row, refuses;
  - PRIV is unchanged;
  - the other refusals are unchanged;
  - the code is never read from the model.

  On the old code, `test_order_1149_shape_passes` fails with `'' != 'KM12345678'`, which reproduces the bug.
- `tests/test_carrier_label_ppl_391.py`: the base facts now include `parcel_meta`. All 47 tests pass.
- `tests/test_mu_plugins_coexist_393.py` (the all-mu-plugins load test, #394): passes.

## #1149 and re-queueing a false refusal

`attention` is final. **#1149 is not retried automatically.** Žaneta handles it manually. This PR adds no re-queue code.

A false refusal can be re-queued safely **only** when it happened before the point of no return, that is:

1. the order meta `_molosoc_label_ppl_state` is empty (never `creating`/`created`/`adopted`); and
2. the order's PPL box (the plugin's `pplcz_shipment` rows for the order) shows **no** shipment, neither a draft nor a sent one.

Then, and only after this fix is deployed and with Žaneta's separate decision, delete these order metas: `_molosoc_label_delivery_state` (`attention`), `_molosoc_label_auto_alert`, `_molosoc_label_auto_done` and `_molosoc_label_auto_seen`. The next sweep (every 15 min, `processing` orders only) picks the order up as new. If either condition fails, or the label was already printed by hand, **do not re-queue**. In that case the label must stay manual, or the order would get a second shipment.

For #1149 itself, the manual label is the simpler path, as the Issue says.
