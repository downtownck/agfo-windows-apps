<?php
/**
 * Plugin Name: AGFO Free AI Workers
 * Description: AGFO AI Manager üzerinden ücretsiz modellerle (FreeLLMAPI, OpenRouter) arka planda çalışan işçiler. İlk modül: İçerik uyum denetimi (BRCGS adı, danışmanlık ifadesi, bırakılan hizmetler, eski adres, BRCGS/IFS denetim döngüsü).
 * Version: 1.0.0
 * Author: AGFOCERT
 * Requires PHP: 8.0
 * Requires at least: 6.0
 * Text Domain: agfo-free-ai-workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

define( 'AGFO_FAW_VERSION', '1.0.0' );
define( 'AGFO_FAW_FILE', __FILE__ );
define( 'AGFO_FAW_DIR', plugin_dir_path( __FILE__ ) );
define( 'AGFO_FAW_URL', plugin_dir_url( __FILE__ ) );

require_once AGFO_FAW_DIR . 'includes/class-faw-settings.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-ai.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-store.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-compliance.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-scanner.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-admin.php';
require_once AGFO_FAW_DIR . 'includes/class-faw-github-updater.php';

register_activation_hook( __FILE__, [ 'AGFO_FAW_Store', 'install' ] );
register_activation_hook( __FILE__, [ 'AGFO_FAW_Scanner', 'schedule' ] );
register_deactivation_hook( __FILE__, [ 'AGFO_FAW_Scanner', 'unschedule' ] );

add_action( 'plugins_loaded', function () {
    AGFO_FAW_Store::maybe_upgrade();
    AGFO_FAW_Scanner::register_hooks();
    if ( is_admin() ) {
        AGFO_FAW_Admin::register_hooks();
    }
    AGFO_FAW_GitHub_Updater::register_hooks( AGFO_FAW_FILE );
} );
