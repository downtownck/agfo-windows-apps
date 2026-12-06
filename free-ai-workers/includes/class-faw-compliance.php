<?php
/**
 * Module 1 — content compliance for AGFO sites.
 *
 * Simple patterns find candidate sentences; the free model only judges the borderline ones
 * (consultancy wording, dropped services, address, BRCGS/IFS audit cycle) and proposes a fix.
 * "BRC" → "BRCGS" needs no model.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_Compliance' ) ) {
    final class AGFO_FAW_Compliance {

        private const CONSULT_TERMS = '/(danışman|danisman|consult|consultor|consultoría|consultoria|conseil|hazırlık desteği|hazirlik destegi|hazırlanma desteği|hazırlanmanıza|hazırlanmasına (yardım|destek)|denetime hazırla|belgelendirmeye hazırla|preparation support|readiness support|audit preparation|prepare for (the |your )?audit|implementation support|uygulama desteği|kurulum desteği|sistem kurulumu|kurulmasına destek|dokümantasyon hazırla|doküman hazırla|uygunsuzlukların giderilmesi(ne| konusunda| için)? destek|gap analysis|boşluk analizi)/iu';
        private const NEGATION      = '/(vermez|vermiyor|vermeyiz|sunmaz|sunmuyor|sunmayız|yapmaz|yapmıyor|yapmayız|yasak|mümkün değil|does not|do not|doesn\'t|don\'t|never|not offer|no ofrece|no ofrecemos|nunca|ne propose pas)/iu';
        private const DROPPED       = '/(\bASC\b[^.]{0,25}(farm|çiftlik|aquaculture|yetiştiricilik|feed|yem\b)|(farm|çiftlik|aquaculture|feed|yem)\b[^.]{0,25}\bASC\b|\b(helal|halal)\b[^.]{0,40}(belgelendirme|sertifika|certification|certificate|certificación|certificado)|(belgelendirme|certification|sertifika|certificación)[^.]{0,40}\b(helal|halal)\b|\b(laboratuvar|laboratory|laboratorio)\s+(hizmet|service|servicio|analiz|analysis|testing service))/iu';
        private const OLD_ADDRESS   = '/(Altayçeşme|Altaycesme|DAP\s+Royal)/iu';
        private const CYCLE         = '/(surveillance\s+(audit|visit|assessment)|gözetim\s+denetim|ara\s+denetim|auditor[ií]a\s+de\s+(seguimiento|vigilancia)|audit\s+de\s+surveillance)/iu';

        public static function is_agfo_site( string $site ): bool {
            $host = strtolower( (string) wp_parse_url( $site, PHP_URL_HOST ) );
            if ( class_exists( 'AGFO_AIM_Site_Policy' ) ) {
                return 'certification' === AGFO_AIM_Site_Policy::detect( $host );
            }
            $host  = preg_replace( '/^www\./', '', $host );
            $parts = explode( '.', (string) $host );
            $n     = count( $parts );
            $dom   = $n > 2 ? implode( '.', array_slice( $parts, in_array( $parts[ $n - 2 ] . '.' . $parts[ $n - 1 ], [ 'com.tr', 'org.tr', 'net.tr' ], true ) ? -3 : -2 ) ) : (string) $host;
            return 0 === strpos( $dom, 'agfo' );
        }

        /** Plain-text sentences of an HTML body. */
        public static function sentences( string $html ): array {
            $html = preg_replace( '#<(script|style|noscript)\b[^>]*>.*?</\1>#is', ' ', $html );
            $html = preg_replace( '#</?(p|div|li|h[1-6]|tr|td|th|br|section|article|blockquote|figcaption|dt|dd)\b[^>]*>#i', "\n", (string) $html );
            $text = html_entity_decode( wp_strip_all_tags( (string) $html ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
            $text = preg_replace( '/\[[a-z_\-]+[^\]]*\]/i', ' ', $text ); // shortcodes
            $out  = [];
            foreach ( preg_split( '/\n+/u', (string) $text ) as $block ) {
                $block = trim( preg_replace( '/[ \t\x{00A0}]+/u', ' ', $block ) );
                if ( '' === $block ) {
                    continue;
                }
                foreach ( preg_split( '/(?<=[.!?])\s+(?=[\p{Lu}0-9"“(])/u', $block ) as $s ) {
                    $s = trim( (string) $s );
                    if ( mb_strlen( $s ) >= 3 ) {
                        $out[] = mb_substr( $s, 0, 600 );
                    }
                }
            }
            return $out;
        }

        /**
         * Candidate findings for one page.
         *
         * @return array<int,array{rule:string,severity:string,sentence:string,fix:string,reason:string,needs_ai:bool}>
         */
        public static function detect( string $html, string $title, string $site, array $rules ): array {
            $agfo  = self::is_agfo_site( $site );
            $page_bi = (bool) preg_match( '/\b(BRCGS|IFS)\b/u', $title . ' ' . wp_strip_all_tags( $html ) );
            $found = [];
            $seen  = [];
            foreach ( self::sentences( $html ) as $s ) {
                $add = function ( string $rule, string $sev, string $fix, string $reason, bool $ai ) use ( &$found, &$seen, $s ) {
                    $k = $rule . '|' . $s;
                    if ( isset( $seen[ $k ] ) ) {
                        return;
                    }
                    $seen[ $k ] = true;
                    $found[] = [ 'rule' => $rule, 'severity' => $sev, 'sentence' => $s, 'fix' => $fix, 'reason' => $reason, 'needs_ai' => $ai ];
                };

                if ( ! empty( $rules['brc'] ) && $agfo && preg_match( '/\bBRC\b(?!\s+GLOBAL\s+STANDARD)(?!\s+Trading)/u', $s ) ) {
                    $fix = (string) preg_replace( '/\bBRC\b(?!\s+GLOBAL\s+STANDARD)(?!\s+Trading)/u', 'BRCGS', $s );
                    $add( 'brc', 'high', $fix, '"BRC" yerine "BRCGS" yazılmalı.', false );
                }
                if ( ! empty( $rules['consult'] ) && $agfo && preg_match( self::CONSULT_TERMS, $s ) && ! preg_match( self::NEGATION, $s ) ) {
                    $add( 'consult', 'high', '', '', true );
                }
                if ( ! empty( $rules['dropped'] ) && $agfo && preg_match( self::DROPPED, $s ) && ! preg_match( '/\b(CoC|chain of custody|zincir)/iu', $s ) ) {
                    $add( 'dropped', 'medium', '', '', true );
                }
                if ( ! empty( $rules['address'] ) && preg_match( self::OLD_ADDRESS, $s ) ) {
                    $add( 'address', 'medium', '', '', true );
                }
                if ( ! empty( $rules['cycle'] ) && $page_bi && preg_match( self::CYCLE, $s )
                    && ( preg_match( '/\b(BRCGS|IFS)\b/u', $s . ' ' . $title ) ) && ! preg_match( '/\b(ISO|FSSC|GLOBALG\.A\.P|MSC)\b/u', $s ) ) {
                    $add( 'cycle', 'medium', '', '', true );
                }
            }
            return $found;
        }

        public static function rule_brief( string $rule, string $new_address ): string {
            switch ( $rule ) {
                case 'consult':
                    return 'AGFO is an independent certification body. A violation is a sentence that presents AGFO (or "we") as offering consultancy, advisory work, certification preparation or readiness support, implementation or system-setup support, documentation writing, gap analysis or help with closing non-conformities. A sentence about third-party consultants, a general explanation of the standard, or a statement that AGFO does NOT offer these is not a violation. Fix: the same sentence without the forbidden offer; return "" if nothing remains.';
                case 'dropped':
                    return 'AGFO no longer offers ASC farm or ASC feed certification, Halal certification or laboratory services. ASC/MSC Chain of Custody (CoC) certification continues and is NOT a violation. A violation is a sentence that presents AGFO as offering a dropped service. Describing a requirement of a standard (e.g. laboratory testing required by BRCGS) is not a violation. Fix: the same sentence without the dropped service; return "" if nothing remains.';
                case 'address':
                    return 'The sentence contains AGFO\'s old Istanbul address (Altayçeşme / DAP Royal Center). AGFO\'s current Istanbul office is: ' . $new_address . '. It is a violation whenever the old address is given as AGFO\'s address. Fix: the same sentence with the current address; keep phone numbers and everything else.';
                case 'cycle':
                    return 'BRCGS and IFS certification have no surveillance audits between certifications: the audit is repeated on the certification cycle (annually for most grades) and each audit renews the certificate (unannounced audit options exist). ISO-style "surveillance audits" are wrong for BRCGS and IFS. A violation is a sentence that says BRCGS or IFS certification includes surveillance audits. Fix: the corrected sentence.';
            }
            return '';
        }

        /**
         * Ask the model whether a candidate is a real violation.
         *
         * @return array{ok:bool,violation:bool,reason:string,fix:string,provider:string,model:string,error:string}
         */
        public static function verify( array $cand, string $title, string $new_address ): array {
            $system = "You check website text for AGFO, a certification body, against one rule. Answer with JSON only: {\"violation\": true|false, \"reason\": \"one short sentence in Turkish\", \"fix\": \"corrected sentence in the SAME language as the input sentence\"}. Keep names, standard names (always \"BRCGS\", never \"BRC\"), numbers and the rest of the sentence unchanged. No other text.";
            $user   = "RULE:\n" . self::rule_brief( (string) $cand['rule'], $new_address ) . "\n\nPAGE TITLE: " . $title . "\n\nSENTENCE:\n" . $cand['sentence'];
            $res    = AGFO_FAW_AI::chat( $system, $user, [ 'max_tokens' => 500, 'temperature' => 0.1 ] );
            $out    = [ 'ok' => false, 'violation' => true, 'reason' => '', 'fix' => '', 'provider' => (string) $res['provider'], 'model' => (string) $res['model'], 'error' => (string) $res['error'] ];
            if ( ! $res['ok'] ) {
                return $out;
            }
            $json = AGFO_FAW_AI::parse_json( (string) $res['text'] );
            if ( ! is_array( $json ) || ! array_key_exists( 'violation', $json ) ) {
                $out['error'] = 'Model JSON döndürmedi';
                return $out;
            }
            $v = $json['violation'];
            $out['ok']        = true;
            $out['violation'] = ( true === $v || 'true' === $v || 1 === $v || '1' === $v );
            $out['reason']    = sanitize_text_field( (string) ( $json['reason'] ?? '' ) );
            $out['fix']       = sanitize_textarea_field( (string) ( $json['fix'] ?? '' ) );
            return $out;
        }
    }
}
