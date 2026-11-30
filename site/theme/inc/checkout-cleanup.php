<?php
/**
 * Checkout cleanup (GitHub Issue #267) — CZ payment-method labels, Czech
 * text for the CusRev review-invitation checkbox, smaller Comgate logo.
 * Kept in its own file so inc/woocommerce-lang.php stays untouched.
 *
 * Display only: no gateway is disabled or reordered, no fee/price/option is
 * changed, no plugin file is edited, and CusRev consent/reminders are not
 * touched. Relies on Polylang's pll_current_language() ('cz'|'en').
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/**
 * CZ display titles for the three checkout payment methods, so each reads
 * as its own distinct option. Display text only: no gateway is enabled,
 * disabled or reordered, and no fee, price or stored setting is touched
 * or written. COD ("Dobírka") already reads correctly and is left as is.
 *
 * Gate: explicit 'cz' only, same as every CZ hook above — a falsy or
 * unresolved language (wp-admin, REST, cron) and 'en' return the title
 * untouched, so molosoc_en_gateway_title() keeps sole ownership of 'en'.
 * JUDGMENT CALL: the live Comgate gateway ID is not verifiable from this
 * repo, so it is matched on the substring 'comgate' (the plugin is
 * `wf-woo-comgate`); an unmatched gateway keeps the title it was built with.
 *
 * Issue #346: the Comgate title names what the shopper can actually pay
 * with (card, Apple Pay, Google Pay — all enabled in the gateway) and that
 * it carries no surcharge, unlike Dobírka. The stored gateway title stays
 * "Comgate" on purpose: molosoc_en_gateway_title() maps that to English.
 * This long label is checkout display only — the order record gets a short
 * name from molosoc_order_short_payment_title() (Issue #348).
 */
function molosoc_cz_gateway_title( $title, $gateway_id = '' ) {
	if ( ! function_exists( 'pll_current_language' ) || 'cz' !== pll_current_language() ) {
		return $title;
	}
	$id = strtolower( (string) $gateway_id );
	if ( false !== strpos( $id, 'comgate' ) ) {
		return 'Kartou, Apple Pay nebo Google Pay (bez příplatku)';
	}
	if ( 'bacs' === $id ) {
		return 'Bankovní převod (platba předem)';
	}
	return $title;
}
add_filter( 'woocommerce_gateway_title', 'molosoc_cz_gateway_title', 10, 2 );

/**
 * Czech text for the "Customer Reviews for WooCommerce" (CusRev) checkout
 * opt-in checkbox. The plugin's own English source string is matched on its
 * first sentence through the core `gettext` filter, in ANY text domain (the
 * live domain could not be verified from this repo), and ONLY on the Czech
 * checkout. The English checkout keeps the plugin's English text untouched.
 *
 * This changes wording only. Whether the box is checked, whether it is
 * shown, and whether CusRev sends invitations are plugin behaviour and are
 * deliberately not touched: consent still depends on the shopper ticking it
 * (it renders unchecked), and review reminders stay on.
 *
 * Limitation: if the text was customised in the plugin's own settings
 * (stored option, not a translatable string) this filter cannot see it.
 */
function molosoc_cz_cusrev_checkbox_text( $translation, $text, $domain = '' ) {
	if ( 0 !== strpos( (string) $text, 'Would you like to be invited to review your order' ) ) {
		return $translation;
	}
	if ( ! function_exists( 'is_checkout' ) || ! is_checkout() ) {
		return $translation;
	}
	if ( ! function_exists( 'pll_current_language' ) || 'cz' !== pll_current_language() ) {
		return $translation;
	}
	return 'Chcete být pozváni k hodnocení objednávky? Zaškrtnutím obdržíte zprávu od CusRev (nezávislé služby recenzí) s formulářem hodnocení.';
}
add_filter( 'gettext', 'molosoc_cz_cusrev_checkbox_text', 10, 3 );

/**
 * Issue #335: hide the CusRev checkout opt-in row ONLY when the owner sets
 * option `molosoc_hide_cusrev_checkbox` to '1'. Default is OFF (box shown).
 * Set it only after CusRev invitation sending is disabled and MOLOSOC-hosted
 * reviews are verified (docs/review-rollout-335.md). Hiding is display-only:
 * the input stays unchecked, so no CusRev consent is ever recorded.
 *
 * Issue #343 (URGENT): the selectors target ONLY the consent element itself.
 * On the live checkout CusRev renders `p.cr-customer-consent` INSIDE
 * `#payment .form-row.place-order` (within the terms-and-conditions wrapper),
 * so the previous `.form-row:has(input[name="cr_customer_consent"])` matched
 * the whole place-order row and hid the Place order button (#place_order).
 * Never use `:has()` on a generic wrapper such as `.form-row` here.
 */
function molosoc_hide_cusrev_checkbox_css() {
	if ( '1' !== (string) get_option( 'molosoc_hide_cusrev_checkbox', '0' ) ) {
		return;
	}
	if ( ! function_exists( 'is_checkout' ) || ! is_checkout() ) {
		return;
	}
	echo '<style id="molosoc-hide-cusrev">.woocommerce-checkout .cr-customer-consent-checkout,.woocommerce-checkout #cr_customer_consent_checkout_wrap,.woocommerce-checkout p.cr-customer-consent{display:none!important}</style>' . "\n";
}
add_action( 'wp_head', 'molosoc_hide_cusrev_checkbox_css', 99 );

/**
 * Checkout-only stylesheet: shrinks the Comgate logo (the plugin ships a
 * very large PNG) to ~112px, responsive. Enqueued from here, and only on
 * is_checkout(), so no other page loads it; plugin files are not edited.
 */
function molosoc_enqueue_checkout_css() {
	if ( ! function_exists( 'is_checkout' ) || ! is_checkout() ) {
		return;
	}
	wp_enqueue_style(
		'molosoc-checkout',
		get_stylesheet_directory_uri() . '/assets/css/checkout.css',
		array( 'molosoc-components' ),
		wp_get_theme()->get( 'Version' )
	);
}
add_action( 'wp_enqueue_scripts', 'molosoc_enqueue_checkout_css', 20 );

/**
 * Issue #399: one name for the cash-on-delivery surcharge on the Czech
 * checkout. PPL's COD fee is called "Příplatek za dobírku", Packeta
 * (Zásilkovna) adds its own as "Přirážka za dobírku"; the shopper should see
 * one line name whichever carrier is picked. Display name only — amount, tax
 * and fee ID are untouched, no fee is added or removed. Runs last on the fee
 * hook (like molosoc_en_cod_fee_rename(), which owns 'en'); explicit 'cz' only.
 */
function molosoc_cz_cod_fee_rename( $cart = null ) {
	if ( ! function_exists( 'pll_current_language' ) || 'cz' !== pll_current_language() ) {
		return;
	}
	if ( ! is_object( $cart ) || ! method_exists( $cart, 'get_fees' ) ) {
		return;
	}
	$fees = $cart->get_fees();
	if ( ! is_array( $fees ) ) {
		return;
	}
	foreach ( $fees as $fee ) {
		if ( is_object( $fee ) && isset( $fee->name ) && 'Přirážka za dobírku' === trim( (string) $fee->name ) ) {
			$fee->name = 'Příplatek za dobírku';
		}
	}
}
add_action( 'woocommerce_cart_calculate_fees', 'molosoc_cz_cod_fee_rename', PHP_INT_MAX, 1 );

/**
 * Issue #399: right above the place-order button, tell the shopper that
 * ordering accepts the Terms and link them (plus the privacy notice). The
 * terms wrapper was empty, so the Terms were only reachable from the footer.
 * Information line only: no checkbox is added, nothing becomes required and
 * no option is read or written. Renders inside the AJAX-refreshed payment
 * fragment, so it survives update_order_review.
 */
function molosoc_checkout_terms_text( $cz ) {
	if ( $cz ) {
		return array( 'Odesláním objednávky souhlasíte s %1$s a berete na vědomí %2$s.', 'obchodními podmínkami', 'zásady ochrany osobních údajů', '/obchodni-podminky/', '/zasady-ochrany-osobnich-udaju/' );
	}
	return array( 'By placing your order you agree to our %1$s and acknowledge our %2$s.', 'Terms of service', 'Privacy policy', '/terms-of-services/', '/privacy-policies/' );
}

function molosoc_checkout_terms_notice() {
	$cz = function_exists( 'pll_current_language' ) && 'cz' === pll_current_language();
	list( $sentence, $terms, $privacy, $terms_path, $privacy_path ) = molosoc_checkout_terms_text( $cz );
	$link = static function ( $path, $text ) {
		return '<a href="' . esc_url( home_url( $path ) ) . '" target="_blank" rel="noopener">' . esc_html( $text ) . '</a>';
	};
	echo '<p class="molosoc-checkout-terms">' . sprintf( esc_html( $sentence ), $link( $terms_path, $terms ), $link( $privacy_path, $privacy ) ) . '</p>';
}
add_action( 'woocommerce_review_order_before_submit', 'molosoc_checkout_terms_notice' );

/**
 * Issue #401: Christmas order deadline at the top of the checkout, in the
 * checkout's language. Shown only while the Christmas release flag is on and
 * until the end of 18 December (site time zone); the date text comes from
 * molosoc_xmas_facts(). Information only — nothing is read from or written to
 * the cart or the order. The checkout is never page-cached, so the cut-off is
 * evaluated per request.
 */
function molosoc_checkout_deadline_last_day() {
	return (string) apply_filters( 'molosoc_checkout_deadline_last_day', '2026-12-18' );
}

function molosoc_checkout_deadline_text( $lang, $today = null ) {
	if ( ! function_exists( 'molosoc_xmas_facts' ) || ! function_exists( 'molosoc_xmas_published' ) || ! molosoc_xmas_published() ) {
		return '';
	}
	if ( null === $today ) {
		$today = function_exists( 'current_time' ) ? current_time( 'Y-m-d' ) : gmdate( 'Y-m-d' );
	}
	if ( $today > molosoc_checkout_deadline_last_day() ) {
		return '';
	}
	$en    = 'en' === $lang;
	$facts = molosoc_xmas_facts( $en ? 'en' : 'cz' );
	return $en
		? sprintf( 'Order by %s for delivery before Christmas.', $facts['order_by'] )
		: sprintf( 'Objednejte do %s, doručíme před Vánoci.', $facts['order_by'] );
}

function molosoc_checkout_deadline_notice() {
	$lang = ( function_exists( 'pll_current_language' ) && 'en' === pll_current_language() ) ? 'en' : 'cz';
	$text = molosoc_checkout_deadline_text( $lang );
	if ( '' === $text ) {
		return;
	}
	echo '<p class="molosoc-checkout-deadline">' . esc_html( $text ) . '</p>';
}
add_action( 'woocommerce_before_checkout_form', 'molosoc_checkout_deadline_notice', 5 );

/**
 * Issue #401: the PPL pickup-point link holds only an icon (hidden by
 * checkout.css, which shows the label through ::after), so give it an
 * accessible name. Re-applied after every order-review refresh, which
 * re-renders the shipping rows. Checkout only; no click handler is touched.
 */
function molosoc_pplcz_link_label_script() {
	if ( ! function_exists( 'is_checkout' ) || ! is_checkout() ) {
		return;
	}
	$cz    = function_exists( 'pll_current_language' ) && 'cz' === pll_current_language();
	$label = $cz ? 'Vybrat výdejní místo' : 'Choose pickup point';
	echo '<script id="molosoc-pplcz-label">(function(){var l=' . wp_json_encode( $label ) . ';function s(){var a=document.querySelectorAll("a.pplcz-select-parcelshop");for(var i=0;i<a.length;i++){a[i].setAttribute("aria-label",l);}}s();if(window.jQuery){window.jQuery(document.body).on("updated_checkout",s);}})();</script>' . "\n";
}
add_action( 'wp_footer', 'molosoc_pplcz_link_label_script', 30 );
