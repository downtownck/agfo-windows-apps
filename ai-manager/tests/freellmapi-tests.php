<?php
/**
 * AGFO AI Manager 17.17.0 — FreeLLMAPI provider: address normalisation + registry entry.
 * Run from the plugin root: php tests/freellmapi-tests.php
 */
if ( PHP_SAPI !== 'cli' ) { exit; }
if ( ! defined( 'ABSPATH' ) ) define( 'ABSPATH', sys_get_temp_dir() . '/' );
$GLOBALS['FL_OPT'] = [];
function get_option( $k, $d = false ) { return $GLOBALS['FL_OPT'][ $k ] ?? $d; }

// Load only the helpers and the registry from the real functions.php.
$src = file_get_contents( dirname( __DIR__ ) . '/includes/functions.php' );
preg_match( '/if \(!function_exists\(\'agfo_freellmapi_base_url\'\)\) \{.*?\n\}\n/s', $src, $a );
preg_match( '/if \(!function_exists\(\'agfo_freellmapi_normalize_url\'\)\) \{.*?\n\}\n/s', $src, $b );
preg_match( '/function agfo_api_registry\(\)[^{]*\{.*?\n\}\n/s', $src, $c );
eval( $a[0] . $b[0] . $c[0] ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

$pass = 0; $fail = 0;
function fl_ok( $c, $n ) { global $pass, $fail; if ( $c ) { $pass++; echo "PASS $n\n"; } else { $fail++; echo "FAIL $n\n"; } }

fl_ok( agfo_freellmapi_base_url() === 'http://127.0.0.1:3001/v1', 'F1 default address' );
fl_ok( agfo_freellmapi_normalize_url( 'llm.example.com:3001' ) === 'http://llm.example.com:3001/v1', 'F2 scheme and /v1 added' );
fl_ok( agfo_freellmapi_normalize_url( 'https://llm.example.com/v1/' ) === 'https://llm.example.com/v1', 'F3 trailing slash removed' );
fl_ok( agfo_freellmapi_normalize_url( 'https://llm.example.com/v1/chat/completions' ) === 'https://llm.example.com/v1', 'F4 pasted endpoint trimmed' );

$GLOBALS['FL_OPT']['agfo_freellmapi_base_url'] = 'https://llm.example.com/v1';
$r = agfo_api_registry();
fl_ok( isset( $r['freellmapi'] ) && $r['freellmapi']['type'] === 'llm', 'F5 registered as llm' );
fl_ok( $r['freellmapi']['chat_url'] === 'https://llm.example.com/v1/chat/completions', 'F6 chat url follows setting' );
fl_ok( $r['freellmapi']['url'] === 'https://llm.example.com/v1/models?available=true', 'F7 models url follows setting (available only)' );
fl_ok( $r['freellmapi']['auth'] === [ 'Authorization' => 'Bearer {key}' ], 'F8 bearer auth' );
fl_ok( ( $r['freellmapi']['default_models']['chat'] ?? '' ) === 'auto', 'F9 auto model default' );

echo "$pass pass / $fail fail\n";
exit( $fail ? 1 : 0 );
