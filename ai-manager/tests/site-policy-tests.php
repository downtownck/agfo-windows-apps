<?php
/**
 * AGFO AI Manager 17.22.0 — site profile, AGFO certification policy, Fusion final answer, brief detection.
 * Run from the plugin root: php tests/site-policy-tests.php
 */
if ( PHP_SAPI !== 'cli' ) { exit; }
if ( ! defined( 'ABSPATH' ) ) define( 'ABSPATH', sys_get_temp_dir() . '/' );
$GLOBALS['SP_OPT'] = [];
$GLOBALS['SP_HOME'] = 'https://agfocert.com';
function get_option( $k, $d = false ) { return $GLOBALS['SP_OPT'][ $k ] ?? $d; }
function sanitize_key( $k ) { return preg_replace( '/[^a-z0-9_\-]/', '', strtolower( (string) $k ) ); }
function home_url() { return $GLOBALS['SP_HOME']; }
function apply_filters( $h, $v ) { return $v; }

require dirname( __DIR__ ) . '/includes/core/class-site-policy.php';

$src = file_get_contents( dirname( __DIR__ ) . '/includes/functions.php' );
preg_match( '/if \(!function_exists\(\'agfo_openrouter_fusion_final_answer\'\)\) \{.*?\n\}\n/s', $src, $m );
eval( $m[0] ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

$tsrc = file_get_contents( dirname( __DIR__ ) . '/includes/content/class-content-transformer.php' );
preg_match( '/public static function looks_like_instruction\( string \$text \): bool \{.*?\n        \}\n/s', $tsrc, $lm );
eval( 'final class SP_Brief { ' . $lm[0] . ' }' ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

$pass = 0; $fail = 0;
function sp_ok( $c, $n ) { global $pass, $fail; if ( $c ) { $pass++; echo "PASS $n\n"; } else { $fail++; echo "FAIL $n\n"; } }

$cases = [
    'agfo.app' => 'certification', 'www.agfocert.com' => 'certification', 'agfocert.es' => 'certification',
    'flow.agfo.app' => 'certification', 'agfoacademy.com' => 'certification', 'agfo.tr' => 'certification',
    'gcts.com.tr' => 'consultancy', 'www.gcts.com.tr' => 'consultancy',
    'cemalkara.com' => 'personal', 'panlectic.info' => 'personal', 'example.com' => 'general', 'notagfo.com' => 'general',
];
$okd = true;
foreach ( $cases as $host => $want ) {
    if ( AGFO_AIM_Site_Policy::detect( $host ) !== $want ) { $okd = false; echo "  $host => " . AGFO_AIM_Site_Policy::detect( $host ) . "\n"; }
}
sp_ok( $okd, 'S1 domain detection (agfo*, gcts, personal, general)' );
sp_ok( AGFO_AIM_Site_Policy::profile() === 'certification' && '' !== AGFO_AIM_Site_Policy::rules(), 'S2 agfocert.com gets the rule' );
$GLOBALS['SP_HOME'] = 'https://gcts.com.tr';
sp_ok( '' === AGFO_AIM_Site_Policy::rules() && [] === AGFO_AIM_Site_Policy::violations( 'ISO 9001 danışmanlığı veriyoruz.' ), 'S3 gcts.com.tr has no restriction' );
$GLOBALS['SP_OPT']['agfo_aim_site_profile'] = 'certification';
sp_ok( AGFO_AIM_Site_Policy::is_certification(), 'S4 manual override' );
unset( $GLOBALS['SP_OPT']['agfo_aim_site_profile'] );
$GLOBALS['SP_HOME'] = 'https://agfo.app';

$text = '<h1>ISO 41001 Danışmanlığı ve Belgelendirme</h1><p>AGFO belgelendirme denetimi yapar. Belgelendirme denetimi öncesinde hazırlık desteği sağlarız. AGFO danışmanlık hizmeti vermez. We also offer implementation support.</p>';
$v = AGFO_AIM_Site_Policy::violations( $text );
sp_ok( count( $v ) === 3, 'S5 three offending sentences found' );
sp_ok( ! in_array( 'AGFO danışmanlık hizmeti vermez.', $v, true ), 'S6 negated sentence not reported' );
sp_ok( [] === AGFO_AIM_Site_Policy::violations( '<p>AGFO, BRCGS ve IFS belgelendirme denetimleri yapar.</p>' ), 'S7 clean text passes' );

$b = AGFO_AIM_Site_Policy::inject( [ 'model' => 'x', 'messages' => [ [ 'role' => 'user', 'content' => 'hi' ] ] ], 'chat' );
sp_ok( $b['messages'][0]['role'] === 'system' && false !== strpos( $b['messages'][0]['content'], 'AGFO SITE POLICY' ), 'S8 chat: system rule added' );
$b2 = AGFO_AIM_Site_Policy::inject( $b, 'chat' );
sp_ok( $b2 === $b, 'S9 rule never added twice' );
$c = AGFO_AIM_Site_Policy::inject( [ 'model' => 'x', 'messages' => [ [ 'role' => 'system', 'content' => 'S' ], [ 'role' => 'user', 'content' => 'u' ] ] ], 'chat' );
sp_ok( count( $c['messages'] ) === 2 && 0 === strpos( $c['messages'][0]['content'], "S\n\nAGFO SITE POLICY" ), 'S10 appended to existing system message' );
$cl = AGFO_AIM_Site_Policy::inject( [ 'model' => 'c', 'system' => 'S', 'messages' => [] ], 'claude' );
$ge = AGFO_AIM_Site_Policy::inject( [ 'contents' => [] ], 'gemini' );
sp_ok( false !== strpos( $cl['system'], 'AGFO SITE POLICY' ) && false !== strpos( $ge['systemInstruction']['parts'][0]['text'], 'AGFO SITE POLICY' ), 'S11 Claude and Gemini bodies' );

$fusion = "## Panel responses\n\n### a/b\n\nAnswer A\n\n## References\n1. [x](https://x)\n\n## Analysis\n\n**Consensus**\n\n- Both agree.\n\n**Unique insights**\n\n- a/b: detail.\n\nBRCGS Food Safety Issue 9, 2022 yılında yayımlandı.\n\nİkinci paragraf.";
sp_ok( agfo_openrouter_fusion_final_answer( $fusion ) === "BRCGS Food Safety Issue 9, 2022 yılında yayımlandı.\n\nİkinci paragraf.", 'S12 Fusion final answer extracted' );
sp_ok( agfo_openrouter_fusion_final_answer( 'Plain answer.' ) === 'Plain answer.', 'S13 normal answer untouched' );
$no_answer = "## Panel responses\n\nx\n\n## Analysis\n\n**Consensus**\n\n- only bullets";
sp_ok( agfo_openrouter_fusion_final_answer( $no_answer ) === $no_answer, 'S14 no final answer -> full text kept' );

sp_ok( SP_Brief::looks_like_instruction( 'Create an AGFO services page about ISO 41001 standard' ), 'S15 English instruction' );
sp_ok( SP_Brief::looks_like_instruction( 'IFS HPC için hizmet sayfası yaz' ) && SP_Brief::looks_like_instruction( 'BRCGS hakkında kısa bir tanıtım metni hazırlar mısın?' ), 'S16 Turkish instruction' );
sp_ok( ! SP_Brief::looks_like_instruction( 'AGFO, 2016 yılından beri belgelendirme hizmeti vermektedir.' ), 'S17 normal sentence is not an instruction' );

echo "$pass pass / $fail fail\n";
exit( $fail ? 1 : 0 );
