<?php
/**
 * AGFO Free AI Workers — compliance detection and AI helpers.
 * Run from the plugin root: php tests/compliance-tests.php
 */
if ( PHP_SAPI !== 'cli' ) { exit; }
define( 'ABSPATH', sys_get_temp_dir() . '/' );
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function wp_strip_all_tags( $s ) { return trim( strip_tags( (string) $s ) ); }
function sanitize_text_field( $s ) { return trim( (string) $s ); }
function sanitize_textarea_field( $s ) { return trim( (string) $s ); }

require dirname( __DIR__ ) . '/includes/class-faw-ai.php';
require dirname( __DIR__ ) . '/includes/class-faw-compliance.php';

$pass = 0; $fail = 0;
function ok( $c, $n ) { global $pass, $fail; if ( $c ) { $pass++; echo "PASS $n\n"; } else { $fail++; echo "FAIL $n\n"; } }
function rules_of( array $c ) { return array_column( $c, 'rule' ); }
$all = [ 'brc' => 1, 'consult' => 1, 'dropped' => 1, 'address' => 1, 'cycle' => 1 ];

ok( AGFO_FAW_Compliance::is_agfo_site( 'https://agfocert.com' ) && AGFO_FAW_Compliance::is_agfo_site( 'https://flow.agfo.app' ), 'C1 agfo sites detected' );
ok( ! AGFO_FAW_Compliance::is_agfo_site( 'https://gcts.com.tr' ) && ! AGFO_FAW_Compliance::is_agfo_site( 'https://cemalkara.com' ), 'C2 gcts and personal sites are not AGFO' );

$s = AGFO_FAW_Compliance::sentences( '<h2>BRCGS Food</h2><p>AGFO audits sites. It issues certificates.</p><ul><li>Item one</li></ul>[haberler]' );
ok( $s === [ 'BRCGS Food', 'AGFO audits sites.', 'It issues certificates.', 'Item one' ], 'C3 sentences split by blocks and punctuation' );

$c = AGFO_FAW_Compliance::detect( '<p>AGFO BRC denetimi yapar.</p><p>Sertifikada BRC GLOBAL STANDARD FOOD SAFETY yazar.</p><p>BRCGS ve BRC Trading Ltd.</p>', 'BRCGS', 'https://agfocert.com', $all );
ok( count( $c ) === 1 && 'brc' === $c[0]['rule'] && 'AGFO BRCGS denetimi yapar.' === $c[0]['fix'] && false === $c[0]['needs_ai'], 'C4 bare BRC fixed; certificate name and BRC Trading kept' );

$c = AGFO_FAW_Compliance::detect( '<p>ISO 41001 danışmanlığı veriyoruz.</p><p>AGFO danışmanlık hizmeti vermez.</p><p>We also offer implementation support.</p>', 'X', 'https://agfo.app', $all );
ok( rules_of( $c ) === [ 'consult', 'consult' ], 'C5 consultancy offers flagged, negated sentence skipped' );
ok( [] === AGFO_FAW_Compliance::detect( '<p>ISO 9001 danışmanlığı veriyoruz.</p>', 'X', 'https://gcts.com.tr', $all ), 'C6 consultancy allowed on gcts.com.tr' );

$c = AGFO_FAW_Compliance::detect( '<p>ASC çiftlik belgelendirmesi sunuyoruz.</p><p>ASC/MSC CoC belgelendirmesi devam ediyor.</p><p>Helal belgelendirme hizmetimiz vardır.</p><p>Laboratuvar hizmetleri sunarız.</p>', 'X', 'https://agfocert.es', $all );
ok( rules_of( $c ) === [ 'dropped', 'dropped', 'dropped' ], 'C7 dropped services flagged, ASC/MSC CoC kept' );

$c = AGFO_FAW_Compliance::detect( '<p>Adres: Altayçeşme Mah., DAP Royal Center, Maltepe.</p>', 'İletişim', 'https://agfocert.com', $all );
ok( rules_of( $c ) === [ 'address' ], 'C8 old address flagged' );

$page = '<p>Certificates are issued for a defined period and are not permanent.</p><p>AGFO carries out surveillance audits to check that the organisation continues to meet the standard between certification cycles.</p><p>ISO 9001 surveillance audits are annual.</p>';
$c = AGFO_FAW_Compliance::detect( $page, 'BRCGS Agents and Brokers', 'https://agfo.app', $all );
ok( rules_of( $c ) === [ 'cycle' ], 'C9 BRCGS surveillance claim flagged, ISO sentence skipped' );
ok( [] === AGFO_FAW_Compliance::detect( '<p>Surveillance audits are carried out every year.</p>', 'ISO 9001 Certification', 'https://agfo.app', $all ), 'C10 surveillance is fine on non-BRCGS/IFS pages' );

$off = $all; $off['brc'] = 0;
ok( [] === AGFO_FAW_Compliance::detect( '<p>AGFO BRC denetimi yapar.</p>', 'X', 'https://agfocert.com', $off ), 'C11 disabled rule is skipped' );

ok( AGFO_FAW_AI::parse_json( "```json\n{\"violation\": false, \"reason\": \"x\", \"fix\": \"\"}\n```" ) === [ 'violation' => false, 'reason' => 'x', 'fix' => '' ], 'C12 JSON parsed from a fenced answer' );
ok( null === AGFO_FAW_AI::parse_json( 'no json here' ), 'C13 no JSON -> null' );
ok( AGFO_FAW_AI::strip_think( "<think>plan</think>{\"a\":1}" ) === '{"a":1}' && AGFO_FAW_AI::strip_think( "reasoning\n</think>\nAnswer" ) === 'Answer', 'C14 reasoning removed' );
ok( AGFO_FAW_AI::extract_text( [ 'choices' => [ [ 'message' => [ 'content' => 'Hi' ] ] ] ] ) === 'Hi'
    && AGFO_FAW_AI::extract_text( [ 'content' => [ [ 'type' => 'text', 'text' => 'Yo' ] ] ] ) === 'Yo'
    && AGFO_FAW_AI::extract_text( [ 'candidates' => [ [ 'content' => [ 'parts' => [ [ 'text' => 'Ge' ] ] ] ] ] ] ) === 'Ge', 'C15 OpenAI, Claude and Gemini answers read' );
ok( false !== strpos( AGFO_FAW_Compliance::rule_brief( 'address', 'Yeni Adres 1' ), 'Yeni Adres 1' ), 'C16 address rule carries the current address' );

echo "$pass pass / $fail fail\n";
exit( $fail ? 1 : 0 );
