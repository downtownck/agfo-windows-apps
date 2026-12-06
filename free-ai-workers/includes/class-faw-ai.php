<?php
/**
 * AI calls through AGFO AI Manager. The model chain is tried in order (default:
 * FreeLLMAPI auto → OpenRouter openrouter/free); the next slot is used when a slot
 * has no key or its call fails.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_AI' ) ) {
    final class AGFO_FAW_AI {

        public static function manager_ready(): bool {
            return function_exists( 'agfo_api_registry' ) && function_exists( 'agfo_api_post' ) && function_exists( 'agfo_get_api_key' );
        }

        /**
         * Chat providers of AI Manager that have a key.
         *
         * @return array<string,string> code => label
         */
        public static function providers(): array {
            if ( ! self::manager_ready() ) {
                return [];
            }
            $out = [];
            foreach ( (array) agfo_api_registry() as $code => $info ) {
                if ( ( $info['type'] ?? '' ) !== 'llm' || empty( $info['chat_url'] ) ) {
                    continue;
                }
                $caps = (array) ( $info['capabilities'] ?? [ 'chat' ] );
                if ( ! in_array( 'chat', $caps, true ) ) {
                    continue;
                }
                $key = agfo_get_api_key( (string) $code );
                if ( empty( $key ) ) {
                    continue;
                }
                $out[ (string) $code ] = (string) ( $info['label'] ?? $code );
            }
            return $out;
        }

        /** Models AI Manager has stored for a provider (for the Settings datalist). */
        public static function models( string $provider ): array {
            $list = get_option( 'agfo_models_' . sanitize_key( $provider ), [] );
            $ids  = [];
            foreach ( (array) $list as $m ) {
                $id = is_array( $m ) ? (string) ( $m['id'] ?? '' ) : (string) $m;
                if ( '' !== $id ) {
                    $ids[] = $id;
                }
            }
            return array_slice( array_values( array_unique( $ids ) ), 0, 400 );
        }

        /**
         * Run one chat request along the model chain.
         *
         * @return array{ok:bool,text:string,provider:string,model:string,error:string,tried:array}
         */
        public static function chat( string $system, string $user, array $opts = [] ): array {
            $result = [ 'ok' => false, 'text' => '', 'provider' => '', 'model' => '', 'error' => '', 'tried' => [] ];
            if ( ! self::manager_ready() ) {
                $result['error'] = 'AGFO AI Manager etkin değil.';
                return $result;
            }
            $registry = (array) agfo_api_registry();
            $slots    = AGFO_FAW_Settings::get()['slots'];
            foreach ( $slots as $slot ) {
                $code  = sanitize_key( (string) ( $slot['provider'] ?? '' ) );
                $model = trim( (string) ( $slot['model'] ?? '' ) );
                if ( '' === $code || ! isset( $registry[ $code ] ) ) {
                    continue;
                }
                $info = $registry[ $code ];
                if ( '' === $model ) {
                    $model = (string) ( $info['default_models']['chat'] ?? '' );
                }
                $key = agfo_get_api_key( $code );
                if ( empty( $key ) || '' === $model || empty( $info['chat_url'] ) ) {
                    $result['tried'][] = $code . ': anahtar/model yok';
                    continue;
                }
                $one = self::call_one( $code, (array) $info, (string) $key, $model, $system, $user, $opts );
                $result['tried'][] = $code . '/' . $model . ': ' . ( $one['ok'] ? 'ok' : $one['error'] );
                if ( $one['ok'] ) {
                    return array_merge( $result, $one, [ 'tried' => $result['tried'] ] );
                }
                $result['error'] = $one['error'];
            }
            if ( '' === $result['error'] ) {
                $result['error'] = 'Kullanılabilir model yok (Ayarlar › Modeller).';
            }
            return $result;
        }

        private static function call_one( string $code, array $info, string $key, string $model, string $system, string $user, array $opts ): array {
            $max  = max( 64, (int) ( $opts['max_tokens'] ?? 700 ) );
            $temp = (float) ( $opts['temperature'] ?? 0.2 );
            $url  = (string) $info['chat_url'];
            $headers = [ 'Content-Type' => 'application/json' ];
            foreach ( (array) ( $info['auth'] ?? [] ) as $hk => $hv ) {
                $headers[ $hk ] = str_replace( '{key}', $key, (string) $hv );
            }

            if ( 'claude' === $code ) {
                $body = [ 'model' => $model, 'system' => $system, 'max_tokens' => $max, 'temperature' => $temp,
                    'messages' => [ [ 'role' => 'user', 'content' => $user ] ] ];
            } elseif ( 'gemini' === $code ) {
                $url  = str_replace( [ '{model}', '{key}' ], [ rawurlencode( $model ), rawurlencode( $key ) ], $url );
                $body = [ 'systemInstruction' => [ 'parts' => [ [ 'text' => $system ] ] ],
                    'contents' => [ [ 'role' => 'user', 'parts' => [ [ 'text' => $user ] ] ] ],
                    'generationConfig' => [ 'temperature' => $temp, 'maxOutputTokens' => $max ] ];
            } else {
                $body = [ 'model' => $model, 'temperature' => $temp,
                    'messages' => [ [ 'role' => 'system', 'content' => $system ], [ 'role' => 'user', 'content' => $user ] ] ];
                $tokens_key = ( function_exists( 'agfo_uses_max_completion_tokens' ) && 'openai' === $code && agfo_uses_max_completion_tokens( $model ) ) ? 'max_completion_tokens' : 'max_tokens';
                $body[ $tokens_key ] = $max;
            }

            $res = agfo_api_post( $url, $headers, $body, [
                'provider_code' => $code,
                'model'         => $model,
                'timeout'       => (int) ( $opts['timeout'] ?? 90 ),
            ] );
            if ( ! empty( $res['error'] ) ) {
                return [ 'ok' => false, 'error' => (string) $res['error'] ];
            }
            $http = (int) ( $res['http_code'] ?? 0 );
            $dec  = json_decode( (string) ( $res['body'] ?? '' ), true );
            if ( $http < 200 || $http >= 300 || ! is_array( $dec ) ) {
                $msg = is_array( $dec ) ? (string) ( $dec['error']['message'] ?? $dec['error'] ?? '' ) : '';
                return [ 'ok' => false, 'error' => 'HTTP ' . $http . ( '' !== $msg ? ': ' . mb_substr( is_string( $msg ) ? $msg : wp_json_encode( $msg ), 0, 160 ) : '' ) ];
            }
            $text = self::extract_text( $dec );
            if ( '' === trim( $text ) ) {
                return [ 'ok' => false, 'error' => 'Boş yanıt' ];
            }
            return [ 'ok' => true, 'text' => $text, 'provider' => $code, 'model' => (string) ( $dec['model'] ?? $model ), 'error' => '' ];
        }

        public static function extract_text( array $dec ): string {
            $c = $dec['choices'][0]['message']['content'] ?? null;
            if ( is_string( $c ) ) {
                return self::strip_think( $c );
            }
            if ( is_array( $c ) ) {
                return self::strip_think( implode( '', array_map( fn( $p ) => is_array( $p ) ? (string) ( $p['text'] ?? '' ) : (string) $p, $c ) ) );
            }
            if ( isset( $dec['content'] ) && is_array( $dec['content'] ) ) {
                $t = '';
                foreach ( $dec['content'] as $part ) {
                    if ( is_array( $part ) && 'text' === ( $part['type'] ?? '' ) ) {
                        $t .= (string) ( $part['text'] ?? '' );
                    }
                }
                return self::strip_think( $t );
            }
            $t = '';
            foreach ( (array) ( $dec['candidates'][0]['content']['parts'] ?? [] ) as $part ) {
                $t .= (string) ( $part['text'] ?? '' );
            }
            return self::strip_think( $t );
        }

        public static function strip_think( string $text ): string {
            $text  = (string) preg_replace( '#<(think|thinking)\b[^>]*>.*?</\1>#is', '', $text );
            $close = strripos( $text, '</think>' );
            if ( false !== $close ) {
                $text = substr( $text, $close + 8 );
            }
            return trim( $text );
        }

        /** First JSON object in a model answer (code fences and prose around it are ignored). */
        public static function parse_json( string $text ): ?array {
            $text = preg_replace( '/^```(?:json)?\s*|\s*```$/m', '', trim( $text ) );
            $start = strpos( (string) $text, '{' );
            $end   = strrpos( (string) $text, '}' );
            if ( false === $start || false === $end || $end <= $start ) {
                return null;
            }
            $json = json_decode( substr( (string) $text, $start, $end - $start + 1 ), true );
            return is_array( $json ) ? $json : null;
        }
    }
}
