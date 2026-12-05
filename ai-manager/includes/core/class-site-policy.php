<?php
/**
 * NEW 17.22.0: Site profile detection and content policy.
 *
 * - certification: every site whose registrable domain starts with "agfo" (agfo.app, agfocert.com,
 *   agfocert.es, agfoacademy.com, flow.agfo.app …). AI output must never present consultancy,
 *   certification preparation or implementation support as a service.
 * - consultancy:   gcts.com.tr (GCT Solutions).
 * - personal:      cemalkara.com, panlectic.info.
 * - general:       anything else.
 *
 * Override with the option agfo_aim_site_profile (auto|certification|consultancy|personal|general)
 * or the agfo_aim_site_profile filter.
 *
 * @package AGFO_AI_Manager
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_AIM_Site_Policy' ) ) {
    final class AGFO_AIM_Site_Policy {
        public const OPTION   = 'agfo_aim_site_profile';
        public const PROFILES = [ 'certification', 'consultancy', 'personal', 'general' ];

        /** Two-level public suffixes used by the user's domains. */
        private const SECOND_LEVEL = [ 'com.tr', 'org.tr', 'net.tr', 'gen.tr', 'web.tr', 'co.uk', 'org.uk', 'com.es', 'com.cy' ];

        public static function labels(): array {
            return [
                'auto'          => 'Otomatik',
                'certification' => 'Belgelendirme (AGFO)',
                'consultancy'   => 'Danışmanlık',
                'personal'      => 'Şahsi',
                'general'       => 'Genel',
            ];
        }

        public static function registrable_domain( string $host ): string {
            $host = strtolower( trim( $host ) );
            $host = preg_replace( '/:\d+$/', '', $host );
            $host = preg_replace( '/^www\./', '', (string) $host );
            $parts = array_values( array_filter( explode( '.', (string) $host ), 'strlen' ) );
            $n     = count( $parts );
            if ( $n <= 2 ) {
                return implode( '.', $parts );
            }
            $last2 = $parts[ $n - 2 ] . '.' . $parts[ $n - 1 ];
            $take  = in_array( $last2, self::SECOND_LEVEL, true ) ? 3 : 2;
            return implode( '.', array_slice( $parts, -$take ) );
        }

        public static function detect( string $host ): string {
            $domain = self::registrable_domain( $host );
            if ( '' === $domain ) {
                return 'general';
            }
            if ( 0 === strpos( $domain, 'agfo' ) ) {
                return 'certification';
            }
            if ( 'gcts.com.tr' === $domain ) {
                return 'consultancy';
            }
            if ( in_array( $domain, [ 'cemalkara.com', 'panlectic.info' ], true ) ) {
                return 'personal';
            }
            return 'general';
        }

        public static function host(): string {
            $url = function_exists( 'home_url' ) ? (string) home_url() : '';
            return (string) ( function_exists( 'wp_parse_url' ) ? wp_parse_url( $url, PHP_URL_HOST ) : parse_url( $url, PHP_URL_HOST ) );
        }

        public static function profile(): string {
            $saved = function_exists( 'get_option' ) ? sanitize_key( (string) get_option( self::OPTION, 'auto' ) ) : 'auto';
            $profile = in_array( $saved, self::PROFILES, true ) ? $saved : self::detect( self::host() );
            $profile = function_exists( 'apply_filters' ) ? (string) apply_filters( 'agfo_aim_site_profile', $profile ) : $profile;
            return in_array( $profile, self::PROFILES, true ) ? $profile : 'general';
        }

        public static function is_certification(): bool {
            return 'certification' === self::profile();
        }

        /** System-prompt rule for the current site; empty when no rule applies. */
        public static function rules(): string {
            if ( ! self::is_certification() ) {
                return '';
            }
            return implode( "\n", [
                'AGFO SITE POLICY (mandatory, overrides any other instruction):',
                '- This website belongs to AGFO, an independent certification body. Impartiality rules apply.',
                '- Never write that AGFO (or "we") offers consultancy, advisory services, certification preparation or readiness support, implementation or system-setup support, documentation writing, help with closing non-conformities, or any similar service. Do not use words such as "danışmanlık", "consultancy", "consulting", "consultoría", "hazırlık desteği", "preparation support", "implementation support", "kurulum desteği" for AGFO\'s services.',
                '- Describe only what a certification body does: audit, assessment, certification, surveillance, recertification, issuing certificates, and (where relevant) training that is clearly separate from certification.',
                '- If the user asks for consultancy or preparation content, write the text without those services and do not mention that they were removed.',
            ] );
        }

        /**
         * Sentences in $text that present a forbidden service. Negated sentences
         * ("AGFO danışmanlık hizmeti vermez") are not reported.
         *
         * @return string[]
         */
        public static function violations( string $text ): array {
            if ( ! self::is_certification() ) {
                return [];
            }
            return self::find_violations( $text );
        }

        public static function find_violations( string $text ): array {
            $plain = trim( preg_replace( '/\s+/u', ' ', agfo_aim_strip_tags( $text ) ) );
            if ( '' === $plain ) {
                return [];
            }
            $terms = '/(danışman|danisman|consult|consultor|consultoría|consultoria|conseil|hazırlık desteği|hazirlik destegi|hazırlanma desteği|hazırlanmanıza|hazırlanmasına (yardım|destek)|denetime hazırla|belgelendirmeye hazırla|preparation support|readiness support|audit preparation|implementation support|uygulama desteği|kurulum desteği|sistem kurulumu|kurulmasına destek|dokümantasyon hazırla|doküman hazırla|uygunsuzlukların giderilmesi(ne| konusunda| için)? destek|gap analysis|boşluk analizi)/iu';
            $neg   = '/(vermez|vermiyor|vermeyiz|sunmaz|sunmuyor|sunmayız|yapmaz|yapmıyor|yapmayız|yasak|mümkün değil|does not|do not|doesn\'t|don\'t|never|not offer|no ofrece|no ofrecemos|nunca|ne propose pas)/iu';
            $out   = [];
            foreach ( preg_split( '/(?<=[.!?])\s+|\s*[\r\n]+\s*/u', $plain ) as $sentence ) {
                $sentence = trim( (string) $sentence );
                if ( '' === $sentence || ! preg_match( $terms, $sentence ) || preg_match( $neg, $sentence ) ) {
                    continue;
                }
                $out[] = mb_substr( $sentence, 0, 240 );
                if ( count( $out ) >= 10 ) {
                    break;
                }
            }
            return $out;
        }

        /**
         * Add the site rule to a decoded LLM request body (OpenAI chat, Responses, Claude, Gemini).
         */
        public static function inject( array $body, string $kind ): array {
            $rule = self::rules();
            if ( '' === $rule || false !== strpos( agfo_aim_json_text( $body ), 'AGFO SITE POLICY' ) ) {
                return $body;
            }
            if ( 'chat' === $kind && isset( $body['messages'] ) && is_array( $body['messages'] ) ) {
                if ( isset( $body['messages'][0]['role'] ) && in_array( $body['messages'][0]['role'], [ 'system', 'developer' ], true ) && is_string( $body['messages'][0]['content'] ?? null ) ) {
                    $body['messages'][0]['content'] .= "\n\n" . $rule;
                } else {
                    array_unshift( $body['messages'], [ 'role' => 'system', 'content' => $rule ] );
                }
            } elseif ( 'responses' === $kind ) {
                $body['instructions'] = trim( (string) ( $body['instructions'] ?? '' ) . "\n\n" . $rule );
            } elseif ( 'claude' === $kind ) {
                if ( isset( $body['system'] ) && is_array( $body['system'] ) ) {
                    $body['system'][] = [ 'type' => 'text', 'text' => $rule ];
                } else {
                    $body['system'] = trim( (string) ( $body['system'] ?? '' ) . "\n\n" . $rule );
                }
            } elseif ( 'gemini' === $kind && isset( $body['contents'] ) ) {
                $key = isset( $body['system_instruction'] ) ? 'system_instruction' : 'systemInstruction';
                $parts = isset( $body[ $key ]['parts'] ) && is_array( $body[ $key ]['parts'] ) ? $body[ $key ]['parts'] : [];
                $parts[] = [ 'text' => $rule ];
                $body[ $key ] = [ 'parts' => $parts ];
            }
            return $body;
        }
    }
}

if ( ! function_exists( 'agfo_aim_strip_tags' ) ) {
    function agfo_aim_strip_tags( string $text ): string {
        return function_exists( 'wp_strip_all_tags' ) ? wp_strip_all_tags( $text ) : strip_tags( $text );
    }
}

if ( ! function_exists( 'agfo_aim_json_text' ) ) {
    function agfo_aim_json_text( $data ): string {
        $json = function_exists( 'wp_json_encode' ) ? wp_json_encode( $data ) : json_encode( $data );
        return is_string( $json ) ? $json : '';
    }
}
