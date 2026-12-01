<?php
// Issue #403: a real-shaped PPL CZ 1.1.3 order → ShipmentModel path, without WordPress or the plugin.
//
// molosoc_t403_order_to_model() mirrors ShipmentDataDenormalizer::OrderToModel() of PPL CZ 1.1.3
// for the pickup point (ppl-cz/src/ModelNormalizer/ShipmentDataDenormalizer.php L240-271):
//   - the parcel comes ONLY from the `pplcz_parcelshop_data` meta of the first `pplcz_*` shipping
//     item (ParcelDataModelTrait::getOrderCartData / getOrderItemShippingCartDataModel);
//   - ParcelData::getAccessPointByCode(code, country) or a new ParcelData row with that code;
//   - ParcelDataModelDenormalizer turns the row into a ParcelAddressModel WITHOUT the code
//     (it sets city/name/zip/street/country/lat/lng/type/id only);
//   - setHasParcel(true).
// Nothing in a test injects has_parcel or parcel_code: they come out of this path.

namespace PPLCZ\Data {
	class ParcelData {
		public static $rows = array(); // id => code (the plugin's {prefix}pplcz_parcel table).
		private $id = 0;
		private $code = null;
		public function __construct( $id = 0 ) {
			if ( isset( self::$rows[ (int) $id ] ) ) { // Unknown id: the plugin's read() throws → id 0.
				$this->id   = (int) $id;
				$this->code = self::$rows[ (int) $id ];
			}
		}
		public function get_id() { return $this->id; }
		public function get_code() { return $this->code; }
		public static function find_or_create( $code ) {
			$id = array_search( $code, self::$rows, true );
			if ( false === $id ) {
				$id               = 500 + count( self::$rows );
				self::$rows[ $id ] = $code;
			}
			return (int) $id;
		}
	}
}

namespace PPLCZ\Model\Model {
	class ParcelAddressModel {
		private $id;
		private $code; // Never set by the 1.1.3 ParcelData → ParcelAddressModel denormalizer.
		private $type;
		public function setId( $v ) { $this->id = $v; return $this; }
		public function getId() { return $this->id; }
		public function getCode() { return $this->code; }
		public function setType( $v ) { $this->type = $v; return $this; }
		public function getType() { return $this->type; }
	}
	class AddrModel {
		private $country;
		private $id;
		public function __construct( $country, $id ) { $this->country = $country; $this->id = $id; }
		public function getCountry() { return $this->country; }
		public function getId() { return $this->id; }
	}
	class ShipmentModel {
		public $hasParcel = null;
		public $parcel = null;
		public $serviceCode = '';
		public $recipient = null;
		public $sender = null;
		public $codValue = null;
		public $codValueCurrency = null;
		public $codVariableNumber = null;
		public $packages = array( 1 );
		public function getHasParcel() { return $this->hasParcel; }
		public function getParcel() { return $this->parcel; }
		public function getServiceCode() { return $this->serviceCode; }
		public function getRecipient() { return $this->recipient; }
		public function getSender() { return $this->sender; }
		public function getCodValue() { return $this->codValue; }
		public function getCodValueCurrency() { return $this->codValueCurrency; }
		public function getCodVariableNumber() { return $this->codVariableNumber; }
		public function getPackages() { return $this->packages; }
	}
}

namespace {
	class Molosoc_T403_Item {
		private $method;
		private $meta;
		public function __construct( $method, $meta ) { $this->method = $method; $this->meta = $meta; }
		public function get_method_id() { return $this->method; }
		public function get_meta( $key ) { return is_array( $this->meta ) && array_key_exists( $key, $this->meta ) ? $this->meta[ $key ] : ''; }
	}
	class Molosoc_T403_Order {
		public $items;
		public $payment;
		public function __construct( $items, $payment ) { $this->items = $items; $this->payment = $payment; }
		public function get_shipping_methods() { return $this->items; }
		public function get_payment_method() { return $this->payment; }
		public function get_total( $ctx = 'view' ) { return '516.00'; }
		public function get_currency() { return 'CZK'; }
		public function get_id() { return 1149; }
	}

	/** `$items`: list of [method_id, item meta array]. Shape of #1149: SMAR + COD + pplcz_parcelshop_data. */
	function molosoc_t403_order( array $items, $payment = 'cod' ) {
		return new Molosoc_T403_Order(
			array_map(
				static function ( $i ) {
					return new Molosoc_T403_Item( $i[0], $i[1] );
				},
				$items
			),
			$payment
		);
	}

	/** Mirror of the 1.1.3 OrderToModel() (see the header) for the fields molosoc_lppl_facts() reads. */
	function molosoc_t403_order_to_model( $order ) {
		$m = new \PPLCZ\Model\Model\ShipmentModel();
		$is_cod = 'cod' === $order->get_payment_method();
		$ppl = null;
		foreach ( $order->get_shipping_methods() as $item ) {
			if ( false !== strpos( $item->get_method_id(), 'pplcz_' ) ) {
				$ppl = $item;
				break;
			}
		}
		$code = $ppl ? substr( $ppl->get_method_id(), 6 ) : '';
		$m->serviceCode = $is_cod ? array( 'SMAR' => 'SMAD', 'SBOX' => 'SBOD', 'PRIV' => 'PRID' )[ $code ] ?? '' : $code;
		if ( $is_cod ) {
			$m->codValue          = $order->get_total( '' );
			$m->codValueCurrency  = $order->get_currency();
			$m->codVariableNumber = str_pad( (string) $order->get_id(), 10, '0', STR_PAD_LEFT );
		}
		$m->sender    = new \PPLCZ\Model\Model\AddrModel( 'CZ', 3 );
		$m->recipient = new \PPLCZ\Model\Model\AddrModel( 'CZ', 0 );
		$meta = $ppl ? $ppl->get_meta( 'pplcz_parcelshop_data' ) : '';
		if ( $meta ) { // getOrderItemShippingCartDataModel(): `if ($meta)`.
			$meta = (array) $meta;
			$row  = \PPLCZ\Data\ParcelData::find_or_create( $meta['code'] ?? null );
			$addr = ( new \PPLCZ\Model\Model\ParcelAddressModel() )->setId( $row )->setType( $meta['accessPointType'] ?? null );
			$m->parcel    = $addr;
			$m->hasParcel = true;
		}
		return $m;
	}
}
