<?php
if (!defined('ABSPATH')) exit;

/** Only exact identifiers or normalized full product names. No version inheritance. */
final class AGFO_AIM_Metrics {
    const FEEDS = [
        'bench'=>'https://artificialwatch.com/data/bench-index.json',
        'prices'=>'https://models.dev/api.json',
    ];
    private static $cache = [];

    public static function setup(){
        if(!wp_next_scheduled('agfo_aim_refresh_metrics'))
            wp_schedule_event(time()+120,'daily','agfo_aim_refresh_metrics');
    }

    public static function feed($type){
        if(!isset(self::$cache[$type])){
            $r=get_option('agfo_aim_metrics_'.$type,[]);
            if(empty($r['rows']) && $type==='bench'){
                $r=json_decode((string)file_get_contents(__DIR__.'/../data/bench-index.json'),true);
            }
            self::$cache[$type]=is_array($r)?$r:[];
        }
        return self::$cache[$type];
    }

    private static function normalized($name){
        return trim(preg_replace('/[^a-z0-9.]+/','-',strtolower($name)),'-');
    }
    private static function valid($n){
        return is_numeric($n) && is_finite((float)$n) && $n>=0;
    }

    public static function parse($type,$json){
        $out=[];
        $date=time();
        if($type==='bench'){
            $date=strtotime($json['generatedAt']??'');
            if(!$date || $date>time()+86400 || empty($json['models'])) return [];
            foreach($json['models'] as $r){
                if(empty($r['vendor'])||empty($r['name'])||!self::valid($r['index']??null)||$r['index']>100) continue;
                $sources=[];
                foreach(($r['scores']??[]) as $name=>$v){
                    if(self::valid($v['percentile']??null)&&$v['percentile']<=100)
                        $sources[preg_replace('/[^a-z0-9_-]/i','',$name)]=(float)$v['percentile'];
                }
                if(!$sources) continue;
                $key=self::normalized($r['vendor']).'/'.self::normalized($r['name']);
                $out[$key]=['score'=>(float)$r['index'],'sources'=>$sources];
            }
        }else{
            foreach(['openai','anthropic','google','openrouter','groq','deepseek','deepinfra','togetherai','nvidia','minimax'] as $vendor){
                foreach(($json[$vendor]['models']??[]) as $id=>$r){
                    $p=$r['cost']??[];
                    if(!self::valid($p['input']??null)||!self::valid($p['output']??null)) continue;
                    $out[$vendor.'/'.$id]=['in'=>(float)$p['input'],'out'=>(float)$p['output'],'source'=>'models.dev',
                        'context'=>(int)($r['limit']['context']??0),'reasoning'=>$r['reasoning']??null];
                }
            }
            if(empty($json['openai']['models'])) return [];
        }
        return $out ? ['rows'=>$out,'date'=>$date,'checked'=>time()] : [];
    }

    public static function router_data($json,$catalog){
        $map=$scores=$rows=$unique=$groups=[];
        foreach(($catalog['data']??[]) as $r){
            $id=strtolower($r['id']??'');
            $slug=strtolower($r['canonical_slug']??'');
            if($id && $slug && strpos($id,':')===false) $map[$id]=$slug;
        }
        if(!$map) return [];
        foreach(($json['data']??[]) as $r){
            if(($r['source']??'')!=='artificial-analysis'||!self::valid($r['intelligence_index']??null)) continue;
            $id=strtolower($r['model_permaslug']??'');
            if(!preg_match('~^[a-z0-9._-]+/[a-z0-9._-]+$~D',$id)) continue;
            $slug=$map[$id]??$id;
            $scores[$slug]=max($scores[$slug]??0,(float)$r['intelligence_index']);
        }
        $n=count($scores);
        if($n<2 || max($scores)==min($scores)) return [];
        asort($scores,SORT_NUMERIC);
        foreach($scores as $id=>$score) $groups[(string)$score][]=$id;
        $below=0;
        foreach($groups as $ids){
            $pct=round(100*($below+(count($ids)-1)/2)/($n-1),1);
            foreach($ids as $id) $rows[$id]=['raw'=>$scores[$id],'score'=>$pct,'id'=>$id];
            $below+=count($ids);
        }
        foreach($map as $id=>$slug) if(isset($rows[$slug])) $rows[$id]=$rows[$slug];
        foreach($rows as $id=>$r){
            $name=explode('/',$id,2)[1];
            $unique[$name]=isset($unique[$name]) && $unique[$name]!==$r['id'] ? '' : $r['id'];
        }
        return ['date'=>time(),'rows'=>$rows,'unique'=>$unique,'count'=>$n];
    }

    private static function pull_router(){
        $key=trim((string)agfo_get_api_key('openrouter'));
        if(!$key) return 'OpenRouter anahtarı bulunamadı.';
        $url='https://openrouter.ai/api/v1/';
        $opts=['timeout'=>15,'redirection'=>0,'limit_response_size'=>12000000,'headers'=>['Accept'=>'application/json']];
        $auth=$opts;
        $auth['headers']['Authorization']='Bearer '.$key;
        $response=wp_safe_remote_get($url.'benchmarks?source=artificial-analysis&task_type=intelligence',$auth);
        unset($key,$auth);
        $code=(int)wp_remote_retrieve_response_code($response);
        if($code!==200) return 'OpenRouter HTTP '.$code.' · Önceki veri korundu.';
        $aa=json_decode(wp_remote_retrieve_body($response),true);
        unset($response);
        $catalog=wp_safe_remote_get($url.'models',$opts);
        if(wp_remote_retrieve_response_code($catalog)!=200) return 'OpenRouter model listesi alınamadı.';
        $data=self::router_data($aa,json_decode(wp_remote_retrieve_body($catalog),true));
        if(!$data || $data['count']<(self::feed('router')['count']??0)/2) return 'OpenRouter ölçümleri eksik. Son geçerli veri korundu.';
        if(!update_option('agfo_aim_metrics_router',$data,false)&&get_option('agfo_aim_metrics_router')!=$data) return 'OpenRouter kaydı başarısız.';
        self::$cache['router']=$data;
        return 'OpenRouter · '.$data['count'].' model';
    }

    public static function refresh(){
        if(get_transient('agfo_aim_metrics_busy')) return 'Güncelleme sürüyor.';
        set_transient('agfo_aim_metrics_busy',1,120);
        $msg=[];
        if(class_exists('AGFO_AIM_Arena_Votes')) $msg[]=AGFO_AIM_Arena_Votes::sync();
        try{
            try{ $msg[]=self::pull_router(); }catch(Throwable $e){ $msg[]='OpenRouter güncellenemedi. Son geçerli veri korundu.'; }
            foreach(self::FEEDS as $type=>$url){
                $label=$type==='bench'?'ArtificialWatch':'models.dev';
                try{
                    $res=wp_safe_remote_get($url,['timeout'=>18,'redirection'=>2,'limit_response_size'=>15000000,
                        'headers'=>['Accept'=>'application/json'],'user-agent'=>'AGFO AI Manager/'.AGFO_AIM_VERSION]);
                    if(is_wp_error($res)||wp_remote_retrieve_response_code($res)!==200) throw new RuntimeException();
                    $body=wp_remote_retrieve_body($res);
                    unset($res);
                    $json=json_decode($body,true);
                    unset($body);
                    if(!is_array($json)) throw new RuntimeException();
                    $data=self::parse($type,$json);
                    unset($json);
                    $old=self::feed($type);
                    if(!$data || $data['date']<($old['date']??0) || count($data['rows'])<count($old['rows']??[])/2) throw new RuntimeException();
                    if(!update_option('agfo_aim_metrics_'.$type,$data,false)&&get_option('agfo_aim_metrics_'.$type)!=$data) throw new RuntimeException();
                    self::$cache[$type]=$data;
                    $msg[]=$label.' · '.count($data['rows']).' kayıt';
                }catch(Throwable $e){
                    $msg[]=$label.' güncellenemedi. Son geçerli veri korundu.';
                }
            }
            update_option('agfo_aim_metrics_status',gmdate('Y-m-d H:i').' UTC · '.implode(' / ',$msg),false);
            return implode(' / ',$msg);
        }finally{delete_transient('agfo_aim_metrics_busy');}
    }

    private static function vendor($provider){
        return ['claude'=>'anthropic','gemini'=>'google','together'=>'togetherai','llama_together'=>'togetherai'][$provider]??$provider;
    }

    public static function meta($provider,$model){
        $key=self::vendor($provider).'/'.preg_replace('~^models/~','',$model);
        return self::feed('prices')['rows'][$key]??[];
    }

    public static function result($provider,$model){
        $vendor=self::vendor($provider);
        $name=strtolower(preg_replace('~^models/~','',$model));
        $hosted=in_array($provider,['openrouter','nvidia','groq','deepinfra','llama_together','together','freellmapi'],true);
        if(strpos($name,':')!==false) return null;
        $or=self::feed('router');
        if(strpos($name,'/')!==false){
            if(!$hosted || substr_count($name,'/')!==1) return null;
            list($vendor,$name)=explode('/',$name,2);
            $vendor=['deepseek-ai'=>'deepseek','minimaxai'=>'minimax'][$vendor]??$vendor;
        }elseif($hosted){
            $unique=$or['unique'][$name]??'';
            if(!$unique) return null;
            $vendor=explode('/',$unique,2)[0];
        }
        if($vendor==='anthropic') $name=preg_replace('~^(claude-[a-z]+-[0-9]+)-([0-9]+)(-[0-9]{8})?$~','$1.$2$3',$name);
        $aa=$or['rows'][$vendor.'/'.$name]??null;
        $feed=self::feed('bench');
        $row=$feed['rows'][self::normalized($vendor).'/'.self::normalized($name)]??null;
        if(!$row && !$aa) return null;
        $label=$row?'ArtificialWatch':'OpenRouter · Artificial Analysis';
        $date=gmdate('Y-m-d',$row?$feed['date']:$or['date']);
        $note=$label.' · '.$date;
        if($aa) $note.=' · AA '.$aa['raw'].' · '.$or['count'].' model'.($row?' · '.gmdate('Y-m-d',$or['date']):'');
        return ['final_score'=>$row['score']??$aa['score'],'sources'=>$row['sources']??['aa'=>$aa['score']],
            'tier'=>'','source'=>$label,'date'=>$date,'note'=>$note,'aa'=>$aa,'comparison_count'=>$aa?$or['count']:null];
    }

    public static function details($provider,$model){
        $r=self::result($provider,$model);
        $p=AGFO_AIM_Model_Catalog::token_price($provider,$model);
        $score=$r['final_score']??null;
        $price=$p['in']===null || $p['out']===null ? null : $p['in']+$p['out'];
        $test=get_option('agfo_aim_checks_v1',[])[$provider][$model]??null;
        return ['arena_pct'=>$r['sources']['arena']??null,'benchmark_score'=>$score,'rank_score'=>$score,'final_agfo_score'=>$score,'tier'=>$r['tier']??'',
            'benchmark_source'=>$r['source']??'','benchmark_date'=>$r['date']??'',
            'recommendation_label'=>$r['note']??'Ölçüm yok',
            'price_label'=>$price===null?'':('$'.$p['in'].' / $'.$p['out']),
            'input_price_per_1m'=>$p['in'],'output_price_per_1m'=>$p['out'],'price_source'=>$p['source'],
            'price_updated_at'=>$p['source']==='models.dev'?gmdate('Y-m-d',self::feed('prices')['date']):null,
            'speed_score'=>null,'cost_score'=>null,'fp_score'=>$price>0&&$score!==null?round($score/$price,3):null,
            'local_check'=>$test];
    }
}
