<?php
defined('ABSPATH') || exit;
final class AGFO_AIM_Arena_Votes {
    private static $cache;
    const URL='https://datasets-server.huggingface.co/filter?dataset=lmarena-ai%2Fleaderboard-dataset&config=text_style_control&split=latest&where=%22category%22%3D%27overall%27&length=100&offset=';
    public static function data(){
        if(self::$cache===null){
            $data=get_option('agfo_arena_text_v1',[]);
            if(empty($data['rows'])){
                $file=__DIR__.'/../data/arena-text.json';
                $data=is_readable($file)?json_decode((string)file_get_contents($file),true):[];
            }
            self::$cache=is_array($data)?$data:[];
        }
        return self::$cache;
    }
    public static function parse($list){
        $date='';$rows=[];$unique=[];$count=count($list);
        foreach($list as $r){
            if(($r['category']??'')!=='overall'||empty($r['model_name'])||empty($r['leaderboard_publish_date'])) return [];
            $date=$date?:$r['leaderboard_publish_date'];
            if($date!==$r['leaderboard_publish_date'] || !preg_match('/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/D',$date))return [];
            $org=strtolower($r['organization']??'');
            $label=$r['model_name'];
            $rank=(int)($r['rank']??0); $num=(int)($r['vote_count']??0);
            if(!$org||$rank<1||$rank>$count||$num<1)continue;
            $base=strtolower(trim(preg_replace('/\s*\((?:max|high|xhigh|medium|low|[0-9]{4}-?[0-9]{2}-?[0-9]{2})(?:, [^)]*)?\)$/i','',$label)));
            $base=preg_replace('/\s+/','-',$base);
            $name=$org.'/'.$base;
            $entry=['rank'=>$rank,'votes'=>$num,'label'=>$label,'date'=>$date,'total'=>$count];
            $exact=strtolower($label)===$base || strtolower(str_replace(' ','-',$label))===$base;
            if(!isset($rows[$name]) || $exact || (!$rows[$name]['exact']&&$rows[$name]['votes']<$num)) $rows[$name]=$entry+['exact'=>$exact];
            if(preg_match('/\(([0-9]{4}-[0-9]{2}-[0-9]{2})\)$/',$label,$m)) $rows[$name.'-'.$m[1]]=$entry;
            $unique[$base]=isset($unique[$base]) && $unique[$base]!==$name?'':$name;
        }
        return ['date'=>$date,'rows'=>$rows,'unique'=>$unique,'total'=>$count,'attribution'=>'Arena / lmarena-ai/leaderboard-dataset · text_style_control overall · https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset · CC BY 4.0 · normalized names, ratings omitted, selected variants'];
    }
    public static function sync(){
        $old=self::data();
        $failed=empty($old['date'])?'Arena verisi alınamadı.':'Arena · son kayıt '.$old['date'].' korundu';
        try{
            $list=[];$total=0;
            for($i=0;$i===0||$i<$total;$i+=100){
                $res=wp_safe_remote_get(self::URL.$i,['timeout'=>9,'redirection'=>0,'limit_response_size'=>800000]);
                if(is_wp_error($res)||wp_remote_retrieve_response_code($res)!=200)return $failed;
                $d=json_decode(wp_remote_retrieve_body($res),true);
                if(empty($d['rows'])||!empty($d['partial']))return $failed;
                $total=$total?:(int)($d['num_rows_total']??0);
                if($total<2||$total>2000||$total!=(int)$d['num_rows_total'])return $failed;
                if(!$i && ($d['rows'][0]['row']['leaderboard_publish_date']??'')===$old['date'] && $total===$old['total']) return 'Arena · '.$total.' kayıt · '.$old['date'];
                foreach($d['rows'] as $item){$r=$item['row'];$list[$r['organization'].'/'.$r['model_name']]=$r;}
            }
            if(count($list)!==$total)return $failed;
            $new=self::parse($list);
            if(empty($new['rows'])||$new['date']<$old['date']||count($new['rows'])<count($old['rows'])/2)return $failed;
            if(!update_option('agfo_arena_text_v1',$new,false)&&get_option('agfo_arena_text_v1')!=$new)return $failed;
            self::$cache=$new;
            return 'Arena · '.$total.' kayıt · '.$new['date'];
        }catch(Throwable $e){return $failed;}
    }
    public static function lookup($p,$id){
        $d=self::data();$id=strtolower(preg_replace('~^models/~','',$id));
        if(strpos($id,':')!==false)return null;
        if(in_array($p,['openrouter','nvidia','groq','llama_together','deepinfra','freellmapi','together'],true)){
            if(strpos($id,'/')===false) return $d['rows'][$d['unique'][$id]??'']??null;
            list($p,$id)=explode('/',$id,2);
        }
        $org=['claude'=>'anthropic','gemini'=>'google','qwen'=>'alibaba','deepseek-ai'=>'deepseek','minimaxai'=>'minimax','meta-llama'=>'meta','x-ai'=>'xai','moonshotai'=>'moonshot','mistralai'=>'mistral'][$p]??$p;
        if($org==='anthropic')$id=preg_replace('/^(claude-[a-z]+-[0-9]+)-([0-9]+)$/D','$1.$2',$id);
        return $d['rows'][$org.'/'.$id]??null;
    }
}
