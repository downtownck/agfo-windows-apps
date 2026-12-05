<?php
/**
 * AGFO AI Manager 17.23.0 — reasoning leaks and short topic briefs.
 * Run from the plugin root: php tests/reasoning-tests.php
 */
if ( PHP_SAPI !== 'cli' ) { exit; }
if ( ! defined( 'ABSPATH' ) ) define( 'ABSPATH', sys_get_temp_dir() . '/' );

$src = file_get_contents( dirname( __DIR__ ) . '/includes/content/class-content-transformer.php' );
$fns = '';
foreach ( [ 'strip_reasoning', 'looks_like_reasoning', 'looks_like_topic', 'looks_like_instruction' ] as $fn ) {
    preg_match( '/        (?:private|public) static function ' . $fn . '\(.*?\n        \}\n/s', $src, $m );
    $fns .= str_replace( 'private static', 'public static', $m[0] );
}
eval( 'final class RT_T { ' . $fns . ' }' ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

$gsrc = file_get_contents( dirname( __DIR__ ) . '/includes/core/class-request-guard.php' );
preg_match( '/        public static function strip_think_text\(.*?\n        \}\n/s', $gsrc, $g );
eval( 'final class RT_G { ' . $g[0] . ' }' ); // phpcs:ignore Squiz.PHP.Eval.Discouraged

$pass = 0; $fail = 0;
function rt_ok( $c, $n ) { global $pass, $fail; if ( $c ) { $pass++; echo "PASS $n\n"; } else { $fail++; echo "FAIL $n\n"; } }

rt_ok( RT_T::strip_reasoning( "<think>plan</think>\n<h2>Title</h2>" ) === '<h2>Title</h2>', 'R1 tagged think block removed' );
rt_ok( RT_T::strip_reasoning( "We need to edit the text...\n</think>\n<p>Final</p>" ) === '<p>Final</p>', 'R2 lone </think> keeps only the answer' );
rt_ok( RT_T::strip_reasoning( '<|channel|>analysis<|message|>thinking<|end|><|start|>assistant<|channel|>final<|message|><p>Answer</p><|return|>' ) === '<p>Answer</p>', 'R3 gpt-oss final channel' );
rt_ok( RT_T::strip_reasoning( '<think>never closed' ) === '', 'R4 unfinished think -> empty' );
rt_ok( RT_G::strip_think_text( "reasoning\n</think>\n\nAnswer." ) === 'Answer.', 'R5 guard strips lone </think>' );
rt_ok( RT_G::strip_think_text( 'Plain answer.' ) === 'Plain answer.', 'R6 guard leaves normal text' );

rt_ok( RT_T::looks_like_reasoning( "We need to edit the content according to the task. The user gave a source snippet" ), 'R7 "We need to" is reasoning' );
rt_ok( RT_T::looks_like_reasoning( "Here's a thinking process:\n\n1. Analyze User Input" ), 'R8 "Here\'s a thinking process"' );
rt_ok( RT_T::looks_like_reasoning( 'The user wants a page about BRCGS.' ), 'R9 "The user wants"' );
rt_ok( ! RT_T::looks_like_reasoning( '<h1>BRCGS Agents and Brokers</h1><p>We need to…</p>' ), 'R10 HTML answer is not reasoning' );
rt_ok( ! RT_T::looks_like_reasoning( 'BRCGS Agents and Brokers certification helps traders show control of their suppliers.' ), 'R11 normal prose is not reasoning' );

rt_ok( RT_T::looks_like_topic( 'BRCGS Agents and Brokers Certification Service', 6 ), 'R12 bare title is a topic' );
rt_ok( RT_T::looks_like_topic( '<h2>IFS HPC belgelendirmesi</h2>', 3 ), 'R13 single heading is a topic' );
rt_ok( ! RT_T::looks_like_topic( 'AGFO 2016 yılından beri belgelendirme yapar.', 6 ), 'R14 a sentence is not a topic' );
rt_ok( ! RT_T::looks_like_topic( '<p>Kısa bir.</p><p>İki paragraf</p>', 4 ), 'R15 two blocks are not a topic' );
rt_ok( ! RT_T::looks_like_topic( str_repeat( 'kelime ', 13 ), 13 ) && ! RT_T::looks_like_topic( 'Merhaba', 1 ), 'R16 more than 12 or fewer than 3 words is not a topic' );

echo "$pass pass / $fail fail\n";
exit( $fail ? 1 : 0 );
