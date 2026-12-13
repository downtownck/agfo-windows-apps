<?php
defined('ABSPATH') || exit;

final class AGFO_AIM_User_Value {
    private static $votes=[];
    private static function key($provider){
        return '_agfo_value_'.get_current_blog_id().'_'.$provider;
    }
    private static function votes($provider){
        if(isset(self::$votes[$provider])) return self::$votes[$provider];
        $key=self::key($provider);
        $ratings=[];
        foreach(get_users(['meta_key'=>$key,'fields'=>'ID','count_total'=>false]) as $uid){
            foreach((array)get_user_meta($uid,$key,true) as $id=>$value){
                if(is_int($value)&&$value>=1&&$value<=10) $ratings[$id][$uid]=$value;
            }
        }
        return self::$votes[$provider]=$ratings;
    }
    // Only change the numeric version. Preserve publisher, variant and all suffixes.
    private static function series($id){
        if(strpos($id,':')!==false || preg_match('/-[0-9]{4}-?[0-9]{2}-?[0-9]{2}$/D',$id)) return null;
        if(preg_match('~^((?:[^/]+/)?claude-[a-z]+-)([0-9]+)-([0-9]+)(-[a-z].*)?$~iD',$id,$a)) return [strtolower($a[1].'#'.($a[4]??'')),$a[2].'.'.$a[3]];
        if(!preg_match('~^((?:[^/]+/)?[a-z][a-z_-]*?)([0-9]{1,3}(?:[.][0-9]+)*)(-[a-z][a-z0-9._-]*)?$~iD',$id,$m)) return null;
        $v=$m[2];$tail=$m[3]??'';
        if(preg_match('~(?:^|/)claude-~i',$id) && preg_match('/^-([0-9]+)(.*)$/',$tail,$sub)){
            $v.='.'.$sub[1];$tail=$sub[2];
        }
        return [strtolower($m[1].'#'.$tail),$v];
    }
    private static function family($p,$id){
        $name=strtolower($id);
        if(strpos($name,'/')!==false)list($p,$name)=explode('/',$name,2);
        $p=['claude'=>'anthropic','gemini'=>'google','deepseek-ai'=>'deepseek','minimaxai'=>'minimax'][$p]??$p;
        if(preg_match('/(?:^|[-.])(live|audio|realtime|image|tts|embed|embedding|video|codex|search|preview|computer|auto|chat)(?:-|$)|:|-[0-9]{4}-[0-9]{2}-[0-9]{2}$/',$name))return null;
        if(!preg_match('/[0-9]+(?:[.][0-9]+)*/',$name,$m))return null;
        if(!preg_match('/^(gpt|claude|gemini|deepseek|minimax)(?:-|[0-9])/',$name,$line))return null;
        $version=$m[0];
        if(preg_match('/^claude-[a-z]+-([0-9]+)-([0-9]+)$/',$name,$a))$version=$a[1].'.'.$a[2];
        $tier=0;
        if(preg_match('/-(luna|mini|nano|haiku|flash|lite|small)(-|$)/',$name)) $tier=3;
        elseif(preg_match('/-(astra|pro|opus|fable|ultra|max)(-|$)/',$name)) $tier=1;
        elseif(preg_match('/-(sol|terra|sonnet|medium)(-|$)/',$name)) $tier=2;
        elseif(preg_match('/^gpt-[0-9.]+$/',$name)) $tier=1;
        elseif($name==='gpt-4o') $tier=2;
        return ['group'=>$p.'/'.$line[1].(substr($name,-11)==='-healthcare'?'/healthcare':''),'v'=>$version,'tier'=>$tier];
    }
    private static function estimate($prev,$reason){
        $v=$prev['value_rating'];
        // CHANGED 17.30.0: 10 sınırı ikinci normalizasyonda uygulanır.
        return ['score'=>round($v['score']+0.1,2),'type'=>'estimate','source'=>'Tahmin','mine'=>null,
            'detail'=>$reason.' · '.$prev['id'].' · '.number_format($v['score'],2,',','').' + 0,1. Kaynak: '.$v['source'].'.'];
    }
    /**
     * NEW 17.30.0: ikinci normalizasyon (100 m derecesi gibi iki ondalık).
     * Referans = en yeni 1. sınıf model (yayın tarihi; yoksa aynı ailede yüksek sürüm) → 10,00.
     * Diğer puanlar aynı oranla ölçeklenir. Referansı geçenler sırası korunarak 9,99–9,91 bandına alınır.
     * AGFO oyları ölçeklenmez.
     */
    private static function normalize(array &$rows,array $families){
        $ref=null;
        foreach($families as $i=>$f){
            if($f['tier']!==1||substr($f['group'],-11)==='/healthcare'||($rows[$i]['value_rating']['score']??null)===null)continue;
            if($ref===null){$ref=$i;continue;}
            $ri=$rows[$i]['released']??0;$rr=$rows[$ref]['released']??0;
            if($ri&&$rr&&$ri!=$rr){if($ri>$rr)$ref=$i;continue;}
            if($f['group']===$families[$ref]['group']&&version_compare($f['v'],$families[$ref]['v'])!==0){
                if(version_compare($f['v'],$families[$ref]['v'])>0)$ref=$i;
                continue;
            }
            if($rows[$i]['value_rating']['score']>$rows[$ref]['value_rating']['score'])$ref=$i;
        }
        $base=$ref===null?0:(float)$rows[$ref]['value_rating']['score'];
        if($base<=0){
            foreach($rows as &$row){if(($row['value_rating']['score']??null)!==null)$row['value_rating']['score']=min(10,$row['value_rating']['score']);}
            unset($row);
            return;
        }
        $k=10/$base;$refId=$rows[$ref]['id'];$band=[];
        foreach($rows as $i=>&$row){
            $v=&$row['value_rating'];
            if($v['score']===null||$v['type']==='local'){unset($v);continue;}
            $v['base_score']=$v['score'];
            $s=$v['score']*$k;
            if($i===$ref){$v['score']=10.0;$v['reference']=true;$v['detail'].=' · Referans: 10,00.';}
            elseif($s>9.9){$band[$i]=$s;}
            else{$v['score']=round($s,2);}
            if($i!==$ref)$v['detail'].=' · Ölçek: '.$refId.' = 10,00 (×'.number_format($k,3,',','').').';
            unset($v);
        }
        unset($row);
        arsort($band);$n=0;
        foreach($band as $i=>$s){
            $rows[$i]['value_rating']['score']=max(9.91,round(9.99-0.01*$n,2));
            $rows[$i]['value_rating']['detail'].=' Referansın üstünde ('.number_format($s,2,',','').'); sırası korunarak 9,9x bandında.';
            $n++;
        }
        $rows[$ref]['value_rating']['scale']=$k;
    }
    public static function annotate($provider,$rows,$ratings=null,$uid=null){
        $ratings=$ratings??self::votes($provider);
        $uid=$uid??get_current_user_id();
        $groups=$classes=$families=$price=$direct=[];
        foreach($rows as $i=>$row){
            $id=$row['id']; $votes=$ratings[$id]??[];
            $arena=AGFO_AIM_Arena_Votes::lookup($provider,$id);
            $score=null;$source='';$detail='İlk AGFO oyunu verebilirsiniz.';$type='none';
            $rankText=$arena ? $arena['label'].' · '.$arena['rank'].' / '.$arena['total'].' · '.number_format($arena['votes'],0,',','.').' oy · '.$arena['date'] : '';
            if($votes){
                $score=round(array_sum($votes)/count($votes),1);
                $source='AGFO · '.count($votes).' oy';$detail='AGFO kullanıcılarının ortalaması';$type='local';
            }elseif($arena){
                // CHANGED 17.28.2: Arena tam liste sırası önce gelir. ArtificialWatch yüzdeliği ayrı ölçek;
                // birlikte kullanılınca üst sıradaki modeller düşük puan alıyordu (örn. 35/427 → 1,5).
                $score=round(10*($arena['total']-$arena['rank'])/max(1,$arena['total']-1),2); // CHANGED 17.30.0: iki ondalık
                $source='Arena';$detail='Arena metin sıra endeksi · '.$rankText;$type='arena';
            }elseif(isset($row['arena_pct']) && is_numeric($row['arena_pct'])){
                $score=round($row['arena_pct']/10,2); // CHANGED 17.30.0: iki ondalık
                $source='Tercih';$detail='ArtificialWatch listesindeki Arena yüzdeliği ÷ 10 · '.($row['benchmark_date']??'');$type='arena';
            }
            $rows[$i]['value_rating']=['score'=>$score,'source'=>$source,'detail'=>$detail,'type'=>$type,'mine'=>$votes[$uid]??null,'arena'=>$arena,'rank_text'=>$rankText];
            if($score!==null)$direct[$i]=true;
            $pair=self::series($id);
            if($pair)$groups[$pair[0]][]=['i'=>$i,'v'=>$pair[1]];
            $f=self::family($provider,$id);
            if(!$f)continue;
            $families[$i]=$f;
            $price[$i]=(float)($row['in_price']??$row['input_price_per_1m']??0)+(float)($row['out_price']??$row['output_price_per_1m']??0);
            if($f['tier'])$classes[$f['group']][]=$i;
        }
        foreach($groups as $items){
            usort($items,static function($a,$b){return version_compare($a['v'],$b['v']);});
            foreach($items as $pos=>$item){
                $i=$item['i'];
                if(isset($direct[$i]))continue;
                for($j=$pos-1;$j>=0;$j--){
                    $k=$items[$j]['i'];
                    if(!isset($direct[$k])||version_compare($items[$j]['v'],$item['v'])>=0) continue;
                    if(!empty($rows[$i]['released'])&&!empty($rows[$k]['released'])&&$rows[$i]['released']<$rows[$k]['released'])continue;
                    $rows[$i]['value_rating']=self::estimate($rows[$k],'Önceki sürüm');
                    break;
                }
            }
        }
        foreach($families as $i=>$f){
            $tier=$f['tier']; $near=INF;$approx=false;
            $pool=$classes[$f['group']]??[];
            if(!$tier && $price[$i]>0){
                foreach($pool as $k){
                    if($price[$k]<=0||version_compare($families[$k]['v'],$f['v'])>=0)continue;
                    $gap=abs(log($price[$k]/$price[$i]));
                    if($gap<$near){$near=$gap;$tier=$families[$k]['tier'];$approx=true;}
                }
            }
            if(!$tier)continue;
            if($rows[$i]['value_rating']['score']===null){
                $best=null;
                foreach($pool as $k){
                    // CHANGED 17.28.2: aynı sürümdeki doğrudan puanlı model de kaynak olabilir (gpt-5.5-pro ← gpt-5.5).
                    if(!isset($direct[$k])||$families[$k]['tier']!==$tier||version_compare($families[$k]['v'],$f['v'])>0)continue;
                    // CHANGED 17.28.3: yayın tarihi kuralı yalnız eski sürümlere uygulanır; aynı sürüm (gpt-5.4-pro ← gpt-5.4) tarihten bağımsızdır.
                    if($families[$k]['v']!==$f['v']&&!empty($rows[$i]['released'])&&!empty($rows[$k]['released'])&&$rows[$i]['released']<$rows[$k]['released'])continue;
                    if($best===null||version_compare($families[$k]['v'],$families[$best]['v'])>0||
                        ($families[$k]['v']===$families[$best]['v'] && abs($price[$k]-$price[$i])<abs($price[$best]-$price[$i]))) $best=$k;
                }
                if($best!==null)$rows[$i]['value_rating']=self::estimate($rows[$best],$tier.'. sınıf'.($approx?' (fiyat yakınlığı)':''));
            }
            $rows[$i]['value_rating']['class']=$tier;
            $rows[$i]['value_rating']['approx']=$approx;
        }
        // NEW 17.29.0: aynı serideki yeni sürüm, önceki sürümün en az 0,2 üstündedir (en fazla 10).
        // Önceki sürümün son puanı (tabanlı hâli dahil) esas alınır. AGFO oyu olan model tabana çekilmez.
        foreach($groups as $items){
            usort($items,static function($a,$b){return version_compare($a['v'],$b['v']);});
            $prev=null;
            foreach($items as $item){
                $i=$item['i'];
                $val=&$rows[$i]['value_rating'];
                if($val['score']===null){unset($val);continue;}
                if($prev!==null && $val['type']!=='local' && version_compare($item['v'],$prev['v'])>0){
                    $min=round($prev['score']+0.2,2); // CHANGED 17.30.0: sınırsız; normalizasyon ölçekler.
                    if($val['score']<$min){
                        $fmt=static function($n){return number_format($n,2,',','');};
                        $val['detail']='Önceki sürüm tabanı · '.$rows[$prev['i']]['id'].' · '.$fmt($prev['score']).' + 0,2. Kendi puanı '.$fmt($val['score']).' ('.$val['source'].').';
                        $val['raw_score']=$val['score'];
                        $val['score']=$min;
                        $val['source']='Taban';
                        $val['floor']=true;
                    }
                }
                $prev=['i'=>$i,'v'=>$item['v'],'score'=>$val['score']];
                unset($val);
            }
        }
        self::normalize($rows,$families);
        foreach($rows as &$row){
            $val=&$row['value_rating'];
            if($val['type']==='none'){
                if(preg_match('/-healthcare$/',$row['id'])) $val['source']='Sağlık';
                elseif(preg_match('/gpt-live-/',$row['id'])) $val['source']='Ses';
                elseif(preg_match('/-\d{4}-\d{2}-\d{2}$/',$row['id'])) $val['source']='Tarihli';
                else $val['source']='Oy ver';
            }
            unset($val);
        }
        unset($row);
        return $rows;
    }
    public static function save(){
        if(!current_user_can('manage_options')) wp_send_json_error(null,403);
        check_ajax_referer('agfo_ajax_nonce','nonce');
        $provider=sanitize_key(wp_unslash($_POST['provider']??''));
        $id=sanitize_text_field(wp_unslash($_POST['model']??''));
        $v=wp_unslash($_POST['vote']??'');
        if(!is_string($v)||!preg_match('/^(?:[1-9]|10|remove)$/D',$v)||!isset(agfo_api_registry()[$provider])) wp_send_json_error(null,400);
        $models=AGFO_AIM_Ajax_Data::models_for_provider($provider);
        if(!in_array($id,array_column($models,'id'),true)) wp_send_json_error(null,400);
        $key=self::key($provider);$uid=get_current_user_id();
        $votes=get_user_meta($uid,$key,true)?:[];
        if($v==='remove') unset($votes[$id]); else $votes[$id]=(int)$v;
        update_user_meta($uid,$key,$votes);
        if(get_user_meta($uid,$key,true)!==$votes) wp_send_json_error(null,500);
        unset(self::$votes[$provider]);
        $result=[];
        foreach(self::annotate($provider,$models) as $r) $result[$r['id']]=$r['value_rating'];
        wp_send_json_success($result);
    }
}
add_action('wp_ajax_agfo_value_vote',['AGFO_AIM_User_Value','save']);
