<?php
/**
 * AGFO AI Manager 17.17.0 — FreeLLMAPI provider: address normalisation + registry entry.
 * Run from the plugin root: php tests/freellmapi-tests.php
 */
if ( PHP_SAPI !== 'cli' ) { exit; }
if ( ! defined( 'ABSPATH' ) ) define( 'ABSPATH', sys_get_temp_dir() . '/' );
$GLOBALS['FL_OPT'] = [];
function get_option( $k, $d = false ) { return $GLOBALS['FL_OPT'][ $k ] ?? $d; }
function apply_filters( $h, $v ) { return $v; }
function sanitize_text_field( $s ) { return trim( (string) $s ); }
function sanitize_key( $k ) { return preg_replace( '/[^a-z0-9_\-]/', '', strtolower( (string) $k ) ); }

// Load only the helpers and the registry from the real functions.php.
$src = file_get_contents( dirname( __DIR__ ) . '/includes/functions.php' );
preg_match( '/if \(!function_exists\(\'agfo_freellmapi_base_url\'\)\) \{.*?\n\}\n/s', $src, $a );
preg_match( '/if \(!function_exists\(\'agfo_freellmapi_normalize_url\'\)\) \{.*?\n\}\n/s', $src, $b );
preg_match( '/function agfo_api_registry\(\)[^{]*\{.*?\n\}\n/s', $src, $c );
$router = '';
foreach ( [ 'agfo_freellmapi_router_models', 'agfo_freellmapi_is_router_model', 'agfo_freellmapi_pin_router_models', 'agfo_openrouter_router_models', 'agfo_router_model_info', 'agfo_is_router_model', 'agfo_pin_router_models', 'agfo_openrouter_get_fusion_profiles', 'agfo_openrouter_parse_model_list', 'agfo_openrouter_apply_fusion_bouquet' ] as $fn ) {
    preg_match( '/if \(!function_exists\(\'' . $fn . '\'\)\) \{.*?\n\}\n/s', $src, $m );
    $router .= $m[0] ?? '';
}
eval( $a[0] . $b[0] . $c[0] . $router ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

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


// 17.20.0 — router models
fl_ok( agfo_freellmapi_is_router_model( 'auto' ) && agfo_freellmapi_is_router_model( 'AUTO:fast' ) && agfo_freellmapi_is_router_model( 'fusion' ), 'F10 router ids recognised' );
fl_ok( ! agfo_freellmapi_is_router_model( 'kilo-auto' ) && ! agfo_freellmapi_is_router_model( 'gemini-2.5-flash' ), 'F11 prefixed/normal ids are not routers' );
$pinned = agfo_freellmapi_pin_router_models( [ 'a-model', 'fusion', 'auto', 'z-model', 'auto:coding' ] );
fl_ok( array_slice( $pinned, 0, 3 ) === [ 'auto', 'auto:fast', 'auto:smart' ], 'F12 auto, auto:fast, auto:smart first' );
fl_ok( in_array( 'fusion', $pinned, true ) && in_array( 'auto:coding', $pinned, true ) && array_search( 'fusion', $pinned ) < array_search( 'a-model', $pinned ), 'F13 listed routers kept before models' );
fl_ok( count( $pinned ) === count( array_unique( $pinned ) ) && end( $pinned ) === 'z-model', 'F14 no duplicates, order kept' );

// Request guard: router never learns, specific models fall back to auto.
if ( ! function_exists( 'wp_parse_url' ) ) { function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); } }
if ( ! function_exists( 'add_action' ) ) { function add_action() {} function add_filter() {} }
if ( ! function_exists( 'update_option' ) ) { function update_option( $k, $v ) { $GLOBALS['FL_OPT'][ $k ] = $v; return true; } function delete_option( $k ) { unset( $GLOBALS['FL_OPT'][ $k ] ); } }
require_once dirname( __DIR__ ) . '/includes/core/class-request-guard.php';
$err = json_encode( [ 'error' => [ 'message' => 'The model `auto` does not exist', 'code' => 'model_not_found' ] ] );
$o = AGFO_AIM_Request_Guard::learn( 'freellmapi', 'auto', 404, $err, [ 'model' => 'auto' ] );
fl_ok( 'none' === $o['action'] && 'chat' === AGFO_AIM_Request_Guard::model_route( 'freellmapi', 'auto' ), 'F15 auto never learns a refusal' );
fl_ok( 'auto' === AGFO_AIM_Request_Guard::fallback_model( 'freellmapi', 'claude-opus-4-5' ), 'F16 specific model falls back to auto' );
fl_ok( '' === AGFO_AIM_Request_Guard::fallback_model( 'freellmapi', 'auto' ), 'F17 auto has no further fallback' );
AGFO_AIM_Request_Guard::remember_route( 'freellmapi', 'auto:smart', 'unavailable', 'x' );
fl_ok( '' === AGFO_AIM_Request_Guard::learned_route( 'freellmapi', 'auto:smart' ), 'F18 router route never stored' );


// 17.21.0 — OpenRouter routers and Fusion bouquets as models
$or = agfo_pin_router_models( 'openrouter', [ 'anthropic/claude-x', 'openrouter/bodybuilder', 'openai/gpt-y' ] );
fl_ok( $or[0] === 'openrouter/auto' && in_array( 'fusion:balanced', $or, true ) && in_array( 'fusion:critical_audit', $or, true ) && in_array( 'openrouter/free', $or, true ), 'F19 OpenRouter routers + all bouquets pinned' );
fl_ok( array_search( 'anthropic/claude-x', $or ) > array_search( 'openrouter/free', $or ) && ! agfo_is_router_model( 'openrouter', 'openrouter/bodybuilder' ), 'F20 normal models after routers; bodybuilder not a router' );
$info = agfo_router_model_info( 'openrouter', 'openrouter/free' );
fl_ok( $info && $info['free'] && ! agfo_router_model_info( 'openrouter', 'fusion:balanced' )['free'], 'F21 free flag only for openrouter/free' );
fl_ok( null === agfo_router_model_info( 'openai', 'openrouter/auto' ), 'F22 other providers untouched' );
$b = agfo_openrouter_apply_fusion_bouquet( [ 'model' => 'fusion:critical_audit', 'messages' => [ [ 'role' => 'user', 'content' => 'x' ] ], 'tools' => [ [ 'type' => 'openrouter:fusion', 'parameters' => [] ] ] ] );
fl_ok( $b['model'] === '~anthropic/claude-opus-latest' && count( $b['tools'] ) === 1 && $b['tools'][0]['parameters']['max_tool_calls'] === 10 && $b['tool_choice'] === 'required', 'F23 bouquet -> real model + forced fusion tool' );
fl_ok( count( $b['tools'][0]['parameters']['analysis_models'] ) === 4, 'F24 bouquet panel models' );
$GLOBALS['FL_OPT']['agfo_openrouter_fusion_judge_model'] = 'openai/gpt-judge';
$b = agfo_openrouter_apply_fusion_bouquet( [ 'model' => 'fusion:nope', 'messages' => [] ] );
fl_ok( $b['model'] === 'openai/gpt-judge' && $b['tools'][0]['parameters']['model'] === 'openai/gpt-judge' && $b['tools'][0]['parameters']['max_tool_calls'] === 8, 'F25 judge model used; unknown profile -> balanced' );
$plain = [ 'model' => 'openai/gpt-y', 'messages' => [] ];
fl_ok( agfo_openrouter_apply_fusion_bouquet( $plain ) === $plain, 'F26 normal model untouched' );

echo "$pass pass / $fail fail\n";
exit( $fail ? 1 : 0 );
