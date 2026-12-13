<?php
if(PHP_SAPI!=='cli'||defined('ABSPATH'))exit;
define('ABSPATH',__DIR__);
function add_action(...$args){}
// CHANGED 17.28.2: Arena fixture; tests no longer depend on data/arena-text.json.
function get_option($key,$default){
    if($key!=='agfo_arena_text_v1') return $default;
    $e=static function($label,$rank){return ['rank'=>$rank,'votes'=>1000,'label'=>$label,'date'=>'2026-11-22','total'=>427,'exact'=>true];};
    return ['date'=>'2026-11-22','total'=>427,'unique'=>[],'rows'=>[
        'openai/gpt-6.2-astra'=>$e('GPT-6.2 Astra (Max)',57),
        'openai/gpt-5.5'=>$e('GPT-5.5',35),
        'openai/gpt-5.4'=>$e('GPT-5.4',62),
    ]];
}
require dirname(__DIR__).'/includes/arena-votes.php';
require dirname(__DIR__).'/includes/user-value.php';
function verify_value($v,$name){if(!$v) throw new RuntimeException('rating test failed: '.$name);}
function scores($rows,$rates){return array_column(AGFO_AIM_User_Value::annotate('openai',$rows,$rates,1),'value_rating');}
function base($v){return $v['base_score']??$v['score'];}

// Arena rank (57/427 → 8,69) wins over the ArtificialWatch percentile (94.5).
$ids=['gpt-6.2-astra','gpt-6.3-astra','gpt-6.3-astra-healthcare','gpt-6.3-astra-2026-12-11','gpt-6.2-sol','gpt-6.3-sol','gpt-6.4-sol','claude-opus-4-9','claude-opus-4-10','gpt-6.3-astra-pro'];
$rows=array_map(static function($id){return ['id'=>$id,'is_new'=>true];},$ids);
$rows[0]['arena_pct']=94.5;
$rates=[$ids[4]=>[3=>10],$ids[7]=>[1=>7,2=>9]];
$r=scores($rows,$rates);
verify_value(base($r[0])==8.69 && $r[0]['source']==='Arena','arena first');
verify_value(base($r[1])==8.89 && $r[1]['type']==='estimate' && $r[1]['source']==='Taban','series estimate floored');
verify_value($r[2]['score']===null && $r[3]['score']===null && $r[9]['type']==='estimate' && $r[9]['class']===1,'class estimate');
verify_value($r[4]['score']==10 && $r[4]['type']==='local','votes not scaled');
verify_value(base($r[8])==8.2,'claude series');
$rows[1]['arena_pct']=88;
$p=scores($rows,$rates)[1];
verify_value(base($p)==8.89 && $p['raw_score']==8.8,'percentile fallback floored');
$rates[$ids[1]]=[1=>7,2=>8];
$r=scores($rows,$rates);
verify_value($r[1]['score']==7.5 && $r[1]['type']==='local' && $r[1]['mine']===7,'local votes');

$models=[['id'=>'gpt-6.2-sol','arena_pct'=>87.3,'in_price'=>2,'out_price'=>10],['id'=>'gpt-6.3-sol'],['id'=>'gpt-6.3-nova','in_price'=>2,'out_price'=>10],['id'=>'gpt-6.3-nova-healthcare','in_price'=>2,'out_price'=>10]];
$t=scores($models,[]);
verify_value($t[0]['source']==='Tercih' && base($t[1])==8.93 && base($t[2])==8.83 && $t[2]['class']===2 && $t[3]['score']===null,'no arena record');
verify_value(scores($models,['gpt-6.3-sol'=>[1=>6]])[1]['score']==6,'vote on estimate');

// pro inherits from the same version; 17.28.3 release order ignored for the same version.
$g=scores([['id'=>'gpt-5.5','arena_pct'=>15,'in_price'=>5,'out_price'=>30],['id'=>'gpt-5.5-pro','in_price'=>30,'out_price'=>180],['id'=>'gpt-5.4','in_price'=>2.5,'out_price'=>15],['id'=>'gpt-5.4-pro','in_price'=>30,'out_price'=>180]],[]);
verify_value(base($g[0])==9.2 && $g[0]['source']==='Arena','gpt-5.5 arena');
verify_value(base($g[1])==9.3 && strpos($g[1]['detail'],'gpt-5.5 ')!==false,'pro same version');
verify_value(base($g[3])==8.67 && strpos($g[3]['detail'],'gpt-5.4 ')!==false,'older pro');
$h=scores([['id'=>'gpt-5.4','released'=>1772700000,'in_price'=>2.5,'out_price'=>15],['id'=>'gpt-5.4-pro','released'=>1772690000,'in_price'=>30,'out_price'=>180],['id'=>'gpt-5.2','released'=>1772800000,'arena_pct'=>74],['id'=>'gpt-5.3-pro','released'=>1772600000]],[]);
verify_value(base($h[1])==8.67 && strpos($h[1]['detail'],'gpt-5.4 ')!==false,'same version release order');
verify_value($h[3]['score']===null,'older version released later');

// 17.29.0: newer version is at least previous + 0,2; chained; AGFO votes are never floored.
$f=scores([['id'=>'gpt-5.4-sol','arena_pct'=>85],['id'=>'gpt-5.5-sol','arena_pct'=>70],['id'=>'gpt-5.6-sol','arena_pct'=>86],['id'=>'gpt-5.7-sol'],['id'=>'gpt-5.8-sol'],['id'=>'gpt-5.9-sol','arena_pct'=>99]],['gpt-5.8-sol'=>[1=>5]]);
verify_value(base($f[0])==8.5 && empty($f[0]['floor']),'base untouched');
verify_value(base($f[1])==8.7 && $f[1]['raw_score']==7.0 && $f[1]['source']==='Taban','floor 8.7');
verify_value(base($f[2])==8.9 && $f[2]['raw_score']==8.6,'chained floor');
verify_value(base($f[3])==9.1,'estimate floored');
verify_value($f[4]['score']==5 && $f[4]['type']==='local','vote not floored');
verify_value(base($f[5])==9.9 && empty($f[5]['floor']),'higher kept');

// 17.30.0: newest 1st-class model = 10,00; others scaled; above-reference models in the 9,9x band, order kept.
$n=scores([
    ['id'=>'gpt-6.2-astra','arena_pct'=>87,'released'=>1793404800],
    ['id'=>'gpt-6.3-astra','released'=>1796601600],
    ['id'=>'gpt-6-sol','arena_pct'=>96],
    ['id'=>'gpt-6.1-sol','arena_pct'=>93],
    ['id'=>'gpt-6.2-sol','arena_pct'=>85],
    ['id'=>'gpt-5.1','arena_pct'=>60],
    ['id'=>'gpt-4o','arena_pct'=>45],
],[]);
verify_value($n[1]['score']==10.0 && !empty($n[1]['reference']),'reference 10');
verify_value($n[0]['score']==9.78,'scaled 8,7 / 8,9');
verify_value($n[4]['score']==9.99 && $n[3]['score']==9.98 && $n[2]['score']==9.97,'band keeps order');
verify_value($n[5]['score']==6.75 && $n[6]['score']==5.06,'plain scaling');
verify_value(strpos($n[5]['detail'],'gpt-6.3-astra = 10,00')!==false,'scale note');
// Without a 1st-class model nothing is scaled, scores stay capped at 10.
$q=scores([['id'=>'gpt-5.4-mini','arena_pct'=>78],['id'=>'gpt-5.5-mini']],[]);
verify_value($q[0]['score']==7.8 && empty($q[0]['base_score']) && $q[1]['score']==8.0,'no reference');
echo "PASS user value\n";
