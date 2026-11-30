<?php
/**
 * Mobile speed before the Christmas ads (Issue #397).
 *
 * Local Lighthouse 12.8.2 (mobile, simulated slow 4G) on the live pages,
 * 30 Nov 2026: CZ Christmas page 73–84 (LCP 2.5–3.0 s, TBT 480–900 ms),
 * homepage 66–81. The Christmas hero was already the LCP element (AVIF
 * <img>, preloaded, fetchpriority high, no video on the page), so the score
 * was lost to main-thread work right after load: gtag.js + the Google Ads
 * tag it pulls in (~700 ms) and Clarity (~290 ms).
 *
 *   1. Clarity: on the pages the delayed-tag gate covers (the Christmas
 *      pages, and the homepages from 2. below; never cart/checkout/thank-you),
 *      the Microsoft Clarity plugin's head snippet is replaced by the same
 *      `window.clarity` queue stub it defines plus an inert placeholder for
 *      its tag, loaded by the #301 loader on the first touch/scroll/key or
 *      4 s after `load`. The stub is what molosoc_clarity_consent_replay()
 *      (functions.php, wp_head 11) and WPConsent's click handler call, so the
 *      consent signals queue exactly as before and Clarity reads them when
 *      the tag arrives.
 *   2. The homepages (EN `/`, CZ `/cz/molosoc-home-cestina/`) join the
 *      delayed-tag gate through its own filter.
 *   3. Homepage LCP: the hero section's CSS background (hero-bg-v2) is the
 *      LCP element on phones and was only discovered after the stylesheet;
 *      it and the hero photo (the same srcset/sizes the <picture> uses —
 *      the full photo, nothing cropped or resized) are preloaded.
 *
 * Meta pixel / WPConsent gating (scripts stay text/plain until consent),
 * the inline gtag/consent code, cart/checkout, texts and prices: untouched.
 */

defined( 'ABSPATH' ) || exit;

/** 2. The homepages join the #301 delayed-tag gate (cart/checkout guards run before this filter). */
add_filter( 'molosoc_delayed_third_party_enabled', function ( $enabled ) {
	return $enabled || is_front_page();
} );

/** 1. The Clarity tag URL, exactly as the plugin builds it, or '' when no project is set. */
function molosoc_lcp397_clarity_src() {
	$id = (string) get_option( 'clarity_project_id' );
	return '' === $id ? '' : 'https://www.clarity.ms/tag/' . rawurlencode( $id ) . '?ref=wordpress';
}

/**
 * On delayed pages only: swap the plugin's wp_head snippet for ours. Runs on
 * template_redirect so the conditional tags in the gate are ready.
 */
function molosoc_lcp397_swap_clarity() {
	if ( ! function_exists( 'clarity_add_script_to_header' ) || ! function_exists( 'molosoc_delayed_third_party_enabled' )
		|| ! molosoc_delayed_third_party_enabled() || '' === molosoc_lcp397_clarity_src() ) {
		return;
	}
	$priority = has_action( 'wp_head', 'clarity_add_script_to_header' );
	if ( false === $priority ) {
		return;
	}
	remove_action( 'wp_head', 'clarity_add_script_to_header', $priority );
	add_action( 'wp_head', 'molosoc_lcp397_clarity_head', $priority );
}
add_action( 'template_redirect', 'molosoc_lcp397_swap_clarity' );

/** The stub (same shape as the plugin's), the inert placeholder and a loader copy (idempotent, see #301). */
function molosoc_lcp397_clarity_head() {
	echo '<script>window.clarity=window.clarity||function(){(window.clarity.q=window.clarity.q||[]).push(arguments);};</script>' . "\n";
	printf(
		'<script type="text/plain" id="molosoc-clarity-js" data-molosoc-delayed-src="%s"></script>' . "\n",
		esc_url( molosoc_lcp397_clarity_src() )
	);
	echo '<script id="molosoc-delayed-clarity-loader">' . molosoc_delayed_third_party_loader_js() . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput -- static JS from molosoc_delayed_third_party_loader_js().
}

/** 3. Homepage hero preloads, priority 1 so they precede the stylesheet bundle. */
function molosoc_lcp397_home_preloads() {
	if ( ! is_front_page() ) {
		return;
	}
	$img = get_stylesheet_directory_uri() . '/assets/images/';
	printf(
		'<link rel="preload" as="image" type="image/webp" fetchpriority="high" imagesrcset="%s 900w, %s 2200w" imagesizes="100vw">' . "\n",
		esc_url( $img . 'homepage-hero-preview-graded-mobile.webp' ),
		esc_url( $img . 'homepage-hero-preview-graded.webp' )
	);
	// Same URL as the .molosoc-hero--card background in homepage.css.
	echo '<link rel="preload" as="image" type="image/webp" href="' . esc_url( 'https://molosoc.com/wp-content/uploads/2026/04/hero-bg-v2-nqbEYtifYWW4XirFSK5h8z.webp' ) . '">' . "\n";
}
add_action( 'wp_head', 'molosoc_lcp397_home_preloads', 1 );
