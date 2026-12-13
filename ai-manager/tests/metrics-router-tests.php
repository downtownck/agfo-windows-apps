<?php
if(PHP_SAPI!=='cli'||defined('ABSPATH')) exit;
define('ABSPATH',__DIR__);
define('AGFO_AIM_VERSION','test');
require dirname(__DIR__).'/includes/live-metrics.php';
function check_router($ok){if(!$ok) throw new RuntimeException('test failed');}
function get_option($k,$default=false){return $GLOBALS['options'][$k]??$default;}
function update_option($k,$v,$autoload){$GLOBALS['options'][$k]=$v;return true;}
function agfo_get_api_key($p){check_router($p==='openrouter');return 'fixture';}
function get_transient($k){return false;}
function set_transient(...$a){}
function delete_transient(...$a){}
function is_wp_error($v){return false;}
function wp_remote_retrieve_body($r){return json_encode($r);}
function wp_remote_retrieve_response_code($r){return $r?200:401;}
function wp_safe_remote_get($url,$opts){
    if($url==='https://openrouter.ai/api/v1/benchmarks?source=artificial-analysis&task_type=intelligence'){
        check_router($opts['headers']['Authorization']==='Bearer fixture' && $opts['redirection']===0);
        if(!empty($GLOBALS['fail'])) return [];
        $data=[];
        foreach(['openai/gpt-6.3-astra-20261211'=>70,'openai/gpt-6.3-astra'=>70,'openai/gpt-oss-20b'=>50,'anthropic/claude-opus-5.5'=>50,'minimax/minimax-m3'=>20] as $id=>$v){
            $data[]=['model_permaslug'=>$id,'source'=>'artificial-analysis','intelligence_index'=>$v];
        }
        return ['data'=>$data];
    }
    check_router(!isset($opts['headers']['Authorization']));
    return $url==='https://openrouter.ai/api/v1/models'?['data'=>[['id'=>'openai/gpt-6.3-astra','canonical_slug'=>'openai/gpt-6.3-astra-20261211']]]:[];
}
$c='AGFO_AIM_Metrics';
$c::refresh();
check_router($c::feed('router')['count']===4);
foreach(['openai'=>'gpt-6.3-astra','openrouter'=>'openai/gpt-6.3-astra','groq'=>'openai/gpt-oss-20b','deepinfra'=>'MiniMaxAI/MiniMax-M3','llama_together'=>'MiniMaxAI/MiniMax-M3','claude'=>'claude-opus-5-5','nvidia'=>'openai/gpt-oss-20b','freellmapi'=>'gpt-oss-20b','minimax'=>'MiniMax-M3'] as $p=>$id) check_router(isset($c::result($p,$id)['aa']['raw']));
check_router($c::result('groq','openai/gpt-oss-20b')['aa']['score']===50.0);
check_router($c::result('openai','gpt-6.3-astra-healthcare')===null);
check_router($c::result('deepseek','gpt-6.3-astra')===null);
check_router($c::result('openrouter','openrouter/auto')===null);
$GLOBALS['fail']=true;
check_router(strpos($c::refresh(),'401')!==false && $c::feed('router')['count']===4);
check_router(strpos(json_encode($GLOBALS['options']),'fixture')===false);
echo "PASS router\n";
