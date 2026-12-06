<?php
/**
 * Settings for AGFO Free AI Workers.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_Settings' ) ) {
    final class AGFO_FAW_Settings {
        public const OPTION = 'agfo_faw_settings';

        /** Default model chain: the two free routers. Other AI Manager models can be chosen in Settings. */
        public const DEFAULT_SLOTS = [
            [ 'provider' => 'freellmapi', 'model' => 'auto' ],
            [ 'provider' => 'openrouter', 'model' => 'openrouter/free' ],
            [ 'provider' => '', 'model' => '' ],
        ];

        public const RULES = [
            'brc'     => 'BRCGS adı',
            'consult' => 'Danışmanlık / hazırlık ifadesi',
            'dropped' => 'Bırakılan hizmet',
            'address' => 'Eski adres',
            'cycle'   => 'BRCGS/IFS denetim döngüsü',
        ];

        public const NEW_ADDRESS = 'Bağlarbaşı Mah. Sakarya Sok. 31/1 No:1, Maltepe, İstanbul';

        public static function default_sites(): array {
            $home = untrailingslashit( (string) home_url() );
            $host = strtolower( (string) wp_parse_url( $home, PHP_URL_HOST ) );
            if ( in_array( $host, [ 'agfo.app', 'www.agfo.app' ], true ) ) {
                return [ 'https://agfo.app', 'https://agfocert.com', 'https://agfocert.es', 'https://agfoacademy.com' ];
            }
            return [ $home ];
        }

        public static function defaults(): array {
            return [
                'slots'         => self::DEFAULT_SLOTS,
                'sites'         => self::default_sites(),
                'compliance'    => 1,
                'rules'         => array_fill_keys( array_keys( self::RULES ), 1 ),
                'pages_per_run' => 5,
                'ai_per_run'    => 6,
                'max_pages'     => 300,
                'schedule'      => 'daily',
                'new_address'   => self::NEW_ADDRESS,
            ];
        }

        public static function get(): array {
            $saved = get_option( self::OPTION, [] );
            $saved = is_array( $saved ) ? $saved : [];
            $all   = array_merge( self::defaults(), $saved );
            $all['rules'] = array_merge( self::defaults()['rules'], is_array( $all['rules'] ) ? $all['rules'] : [] );
            $slots = is_array( $all['slots'] ) ? array_values( $all['slots'] ) : self::DEFAULT_SLOTS;
            $all['slots'] = array_slice( array_pad( $slots, 3, [ 'provider' => '', 'model' => '' ] ), 0, 3 );
            return $all;
        }

        public static function save( array $in ): void {
            $cur  = self::get();
            $out  = $cur;
            $slots = [];
            for ( $i = 0; $i < 3; $i++ ) {
                $slots[] = [
                    'provider' => sanitize_key( (string) ( $in['slots'][ $i ]['provider'] ?? '' ) ),
                    'model'    => sanitize_text_field( trim( (string) ( $in['slots'][ $i ]['model'] ?? '' ) ) ),
                ];
            }
            $out['slots'] = $slots;

            $sites = [];
            foreach ( preg_split( '/[\r\n,]+/', (string) ( $in['sites'] ?? '' ) ) as $line ) {
                $url = esc_url_raw( trim( (string) $line ) );
                if ( '' !== $url && preg_match( '#^https?://#i', $url ) ) {
                    $sites[] = untrailingslashit( $url );
                }
            }
            $out['sites'] = array_values( array_unique( $sites ) ) ?: self::default_sites();

            $out['compliance'] = empty( $in['compliance'] ) ? 0 : 1;
            foreach ( array_keys( self::RULES ) as $rule ) {
                $out['rules'][ $rule ] = empty( $in['rules'][ $rule ] ) ? 0 : 1;
            }
            $out['pages_per_run'] = max( 1, min( 30, (int) ( $in['pages_per_run'] ?? $cur['pages_per_run'] ) ) );
            $out['ai_per_run']    = max( 0, min( 40, (int) ( $in['ai_per_run'] ?? $cur['ai_per_run'] ) ) );
            $out['max_pages']     = max( 10, min( 2000, (int) ( $in['max_pages'] ?? $cur['max_pages'] ) ) );
            $schedule             = sanitize_key( (string) ( $in['schedule'] ?? 'daily' ) );
            $out['schedule']      = in_array( $schedule, [ 'off', 'daily', 'weekly' ], true ) ? $schedule : 'daily';
            $addr                 = sanitize_text_field( (string) ( $in['new_address'] ?? '' ) );
            $out['new_address']   = '' !== $addr ? $addr : self::NEW_ADDRESS;

            update_option( self::OPTION, $out, false );
        }
    }
}
