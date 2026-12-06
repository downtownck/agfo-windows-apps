<?php
/**
 * Scan queue: pages and posts of the configured sites are read (this site directly,
 * other sites through their public REST API) and checked a few at a time.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_Scanner' ) ) {
    final class AGFO_FAW_Scanner {
        public const TICK_HOOK     = 'agfo_faw_tick';
        public const SCAN_HOOK     = 'agfo_faw_scheduled_scan';
        public const QUEUE_OPTION  = 'agfo_faw_queue';
        public const STATE_OPTION  = 'agfo_faw_state';
        public const SEEN_OPTION   = 'agfo_faw_seen';
        public const CLEAR_OPTION  = 'agfo_faw_cleared';
        public const LOCK          = 'agfo_faw_lock';

        public static function register_hooks(): void {
            add_filter( 'cron_schedules', [ __CLASS__, 'cron_schedules' ] );
            add_action( self::TICK_HOOK, [ __CLASS__, 'tick' ] );
            add_action( self::SCAN_HOOK, [ __CLASS__, 'scheduled_scan' ] );
            add_action( 'init', [ __CLASS__, 'schedule' ] );
        }

        public static function cron_schedules( array $s ): array {
            $s['agfo_faw_5min'] = [ 'interval' => 300, 'display' => 'AGFO Free AI Workers (5 dk)' ];
            return $s;
        }

        public static function schedule(): void {
            if ( ! wp_next_scheduled( self::TICK_HOOK ) ) {
                wp_schedule_event( time() + 120, 'agfo_faw_5min', self::TICK_HOOK );
            }
            if ( ! wp_next_scheduled( self::SCAN_HOOK ) ) {
                wp_schedule_event( time() + 3600, 'daily', self::SCAN_HOOK );
            }
        }

        public static function unschedule(): void {
            wp_clear_scheduled_hook( self::TICK_HOOK );
            wp_clear_scheduled_hook( self::SCAN_HOOK );
        }

        public static function scheduled_scan(): void {
            $set = AGFO_FAW_Settings::get();
            if ( empty( $set['compliance'] ) || 'off' === $set['schedule'] ) {
                return;
            }
            $state = self::state();
            $last  = (int) ( $state['started'] ?? 0 );
            $gap   = 'weekly' === $set['schedule'] ? WEEK_IN_SECONDS : DAY_IN_SECONDS;
            if ( ! self::queue() && time() - $last >= $gap - 600 ) {
                self::start( 'zamanlanmış' );
            }
        }

        public static function queue(): array {
            $q = get_option( self::QUEUE_OPTION, [] );
            return is_array( $q ) ? $q : [];
        }

        public static function state(): array {
            $s = get_option( self::STATE_OPTION, [] );
            return is_array( $s ) ? $s : [];
        }

        private static function local_host(): string {
            return strtolower( preg_replace( '/^www\./', '', (string) wp_parse_url( home_url(), PHP_URL_HOST ) ) );
        }

        public static function is_local( string $site ): bool {
            return strtolower( preg_replace( '/^www\./', '', (string) wp_parse_url( $site, PHP_URL_HOST ) ) ) === self::local_host();
        }

        /** Build the queue for all configured sites. */
        public static function start( string $by = 'el ile' ): array {
            $set   = AGFO_FAW_Settings::get();
            $queue = [];
            $errors = [];
            $limit = (int) $set['max_pages'];
            foreach ( (array) $set['sites'] as $site ) {
                if ( count( $queue ) >= $limit ) {
                    break;
                }
                $items = self::is_local( $site ) ? self::local_items( $site, $limit - count( $queue ) ) : self::remote_items( $site, $limit - count( $queue ), $errors );
                $queue = array_merge( $queue, $items );
            }
            update_option( self::QUEUE_OPTION, $queue, false );
            $state = [ 'started' => time(), 'by' => $by, 'total' => count( $queue ), 'done' => 0, 'new' => 0, 'ai' => 0, 'errors' => $errors, 'finished' => 0 ];
            update_option( self::STATE_OPTION, $state, false );
            AGFO_FAW_Store::log( 'Tarama başladı (' . $by . '): ' . count( $queue ) . ' sayfa' . ( $errors ? '; hatalar: ' . implode( ' | ', $errors ) : '' ) );
            return $state;
        }

        private static function local_items( string $site, int $limit ): array {
            $ids = get_posts( [
                'post_type'      => [ 'page', 'post' ],
                'post_status'    => 'publish',
                'posts_per_page' => max( 1, $limit ),
                'fields'         => 'ids',
                'orderby'        => 'modified',
                'order'          => 'DESC',
                'no_found_rows'  => true,
            ] );
            $out = [];
            foreach ( (array) $ids as $id ) {
                $out[] = [ 'site' => $site, 'type' => get_post_type( $id ), 'id' => (int) $id, 'url' => (string) get_permalink( $id ) ];
            }
            return $out;
        }

        private static function remote_items( string $site, int $limit, array &$errors ): array {
            $out = [];
            foreach ( [ 'pages' => 'page', 'posts' => 'post' ] as $route => $type ) {
                for ( $page = 1; $page <= 20 && count( $out ) < $limit; $page++ ) {
                    $url = $site . '/wp-json/wp/v2/' . $route . '?per_page=100&page=' . $page . '&_fields=id,link&orderby=modified&order=desc';
                    $res = wp_remote_get( $url, [ 'timeout' => 20, 'user-agent' => 'AGFO-Free-AI-Workers/' . AGFO_FAW_VERSION ] );
                    if ( is_wp_error( $res ) ) {
                        $errors[] = $site . ' ' . $route . ': ' . $res->get_error_message();
                        break;
                    }
                    $code = (int) wp_remote_retrieve_response_code( $res );
                    if ( 400 === $code && $page > 1 ) {
                        break; // past the last page
                    }
                    if ( 200 !== $code ) {
                        $errors[] = $site . ' ' . $route . ': HTTP ' . $code;
                        break;
                    }
                    $rows = json_decode( (string) wp_remote_retrieve_body( $res ), true );
                    if ( ! is_array( $rows ) || ! $rows ) {
                        break;
                    }
                    foreach ( $rows as $r ) {
                        if ( isset( $r['id'], $r['link'] ) && count( $out ) < $limit ) {
                            $out[] = [ 'site' => $site, 'type' => $type, 'id' => (int) $r['id'], 'url' => (string) $r['link'] ];
                        }
                    }
                    if ( count( $rows ) < 100 ) {
                        break;
                    }
                }
            }
            return $out;
        }

        /** Title + HTML of one queued item. */
        private static function fetch( array $item ): ?array {
            if ( self::is_local( (string) $item['site'] ) ) {
                $p = get_post( (int) $item['id'] );
                if ( ! $p || 'publish' !== $p->post_status ) {
                    return null;
                }
                return [ 'title' => get_the_title( $p ), 'html' => (string) $p->post_content, 'modified' => (string) $p->post_modified_gmt ];
            }
            $route = 'page' === $item['type'] ? 'pages' : 'posts';
            $res   = wp_remote_get( $item['site'] . '/wp-json/wp/v2/' . $route . '/' . (int) $item['id'] . '?_fields=title,content,modified_gmt', [ 'timeout' => 20, 'user-agent' => 'AGFO-Free-AI-Workers/' . AGFO_FAW_VERSION ] );
            if ( is_wp_error( $res ) || 200 !== (int) wp_remote_retrieve_response_code( $res ) ) {
                return null;
            }
            $d = json_decode( (string) wp_remote_retrieve_body( $res ), true );
            if ( ! is_array( $d ) ) {
                return null;
            }
            return [
                'title'    => html_entity_decode( wp_strip_all_tags( (string) ( $d['title']['rendered'] ?? '' ) ), ENT_QUOTES, 'UTF-8' ),
                'html'     => (string) ( $d['content']['rendered'] ?? '' ),
                'modified' => (string) ( $d['modified_gmt'] ?? '' ),
            ];
        }

        /** Process a few queued pages. Safe to call from cron and from the admin "Şimdi işle" button. */
        public static function tick(): array {
            if ( get_transient( self::LOCK ) ) {
                return self::state();
            }
            set_transient( self::LOCK, 1, 240 );
            try {
                return self::run_batch();
            } finally {
                delete_transient( self::LOCK );
            }
        }

        private static function run_batch(): array {
            $set   = AGFO_FAW_Settings::get();
            $queue = self::queue();
            $state = self::state();
            if ( ! $queue ) {
                return $state;
            }
            $pages_left = (int) $set['pages_per_run'];
            $ai_left    = (int) $set['ai_per_run'];
            $fetch_left = $pages_left * 6; // unchanged pages are cheap, but every one is still a request
            $seen       = get_option( self::SEEN_OPTION, [] );
            $seen       = is_array( $seen ) ? $seen : [];
            $cleared    = get_option( self::CLEAR_OPTION, [] );
            $cleared    = is_array( $cleared ) ? $cleared : [];
            $rules_sig  = md5( wp_json_encode( $set['rules'] ) . AGFO_FAW_VERSION );

            while ( $queue && $pages_left > 0 && $fetch_left > 0 ) {
                $item = array_shift( $queue );
                $fetch_left--;
                $doc  = self::fetch( $item );
                if ( null === $doc ) {
                    $state['done'] = (int) ( $state['done'] ?? 0 ) + 1;
                    $pages_left--;
                    continue;
                }
                $sig = md5( $doc['html'] . '|' . $doc['title'] . '|' . $rules_sig );
                if ( isset( $seen[ $item['url'] ] ) && $seen[ $item['url'] ] === $sig ) {
                    $state['done'] = (int) ( $state['done'] ?? 0 ) + 1;
                    continue; // unchanged since the last complete check: no page budget used
                }
                $cands    = AGFO_FAW_Compliance::detect( $doc['html'], $doc['title'], (string) $item['site'], (array) $set['rules'] );
                $complete = true;
                foreach ( $cands as $c ) {
                    $h = AGFO_FAW_Store::hash( (string) $item['site'], (string) $item['url'], $c['rule'], $c['sentence'] );
                    if ( isset( $cleared[ $h ] ) || self::exists( $h ) ) {
                        continue;
                    }
                    $row = [
                        'site' => (string) $item['site'], 'post_id' => (int) $item['id'], 'post_type' => (string) $item['type'],
                        'url' => (string) $item['url'], 'title' => (string) $doc['title'], 'rule' => $c['rule'],
                        'severity' => $c['severity'], 'sentence' => $c['sentence'], 'fix' => $c['fix'], 'reason' => $c['reason'],
                        'verified' => $c['needs_ai'] ? 0 : 1,
                    ];
                    if ( $c['needs_ai'] ) {
                        if ( $ai_left <= 0 ) {
                            $complete = false;
                            continue;
                        }
                        $ai_left--;
                        $state['ai'] = (int) ( $state['ai'] ?? 0 ) + 1;
                        $v = AGFO_FAW_Compliance::verify( $c, (string) $doc['title'], (string) $set['new_address'] );
                        if ( $v['ok'] && ! $v['violation'] ) {
                            $cleared[ $h ] = time();
                            continue;
                        }
                        $row['verified'] = $v['ok'] ? 1 : 0;
                        $row['fix']      = $v['ok'] ? $v['fix'] : '';
                        $row['reason']   = $v['ok'] ? $v['reason'] : 'Model doğrulayamadı: ' . $v['error'];
                        $row['provider'] = $v['provider'];
                        $row['model']    = $v['model'];
                    }
                    if ( AGFO_FAW_Store::add( $row ) ) {
                        $state['new'] = (int) ( $state['new'] ?? 0 ) + 1;
                    }
                }
                $pages_left--;
                if ( $complete ) {
                    $seen[ $item['url'] ] = $sig;
                    $state['done'] = (int) ( $state['done'] ?? 0 ) + 1;
                } else {
                    array_unshift( $queue, $item ); // AI budget used up: continue this page next time
                    break;
                }
            }

            if ( count( $cleared ) > 5000 ) {
                asort( $cleared );
                $cleared = array_slice( $cleared, -4000, null, true );
            }
            update_option( self::QUEUE_OPTION, $queue, false );
            update_option( self::SEEN_OPTION, $seen, false );
            update_option( self::CLEAR_OPTION, $cleared, false );
            if ( ! $queue && empty( $state['finished'] ) && ! empty( $state['started'] ) ) {
                $state['finished'] = time();
                AGFO_FAW_Store::log( 'Tarama bitti: ' . (int) $state['done'] . ' sayfa, ' . (int) $state['new'] . ' yeni bulgu, ' . (int) $state['ai'] . ' model çağrısı' );
            }
            update_option( self::STATE_OPTION, $state, false );
            return $state;
        }

        private static function exists( string $hash ): bool {
            global $wpdb;
            $t = AGFO_FAW_Store::table();
            return (bool) $wpdb->get_var( $wpdb->prepare( "SELECT id FROM {$t} WHERE hash = %s", $hash ) ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared
        }

        /**
         * Apply an approved fix to a page of this site (a revision is kept).
         *
         * @return true|WP_Error
         */
        public static function apply_fix( array $f, string $fix ) {
            if ( ! self::is_local( (string) $f['site'] ) ) {
                return new WP_Error( 'agfo_faw_remote', 'Bu sayfa başka sitede; düzenleyicide açıp düzeltin.' );
            }
            $post = get_post( (int) $f['post_id'] );
            if ( ! $post ) {
                return new WP_Error( 'agfo_faw_missing', 'Sayfa bulunamadı.' );
            }
            if ( ! current_user_can( 'edit_post', $post->ID ) ) {
                return new WP_Error( 'agfo_faw_cap', 'Bu sayfayı düzenleme yetkiniz yok.' );
            }
            $content  = (string) $post->post_content;
            $sentence = (string) $f['sentence'];
            $variants = array_unique( [ $sentence, esc_html( $sentence ), htmlspecialchars( $sentence, ENT_NOQUOTES, 'UTF-8' ), wptexturize( $sentence ) ] );
            foreach ( $variants as $needle ) {
                if ( '' !== $needle && 1 === substr_count( $content, $needle ) ) {
                    $new = str_replace( $needle, $fix, $content );
                    $ok  = wp_update_post( [ 'ID' => $post->ID, 'post_content' => $new ], true );
                    return is_wp_error( $ok ) ? $ok : true;
                }
            }
            return new WP_Error( 'agfo_faw_nomatch', 'Cümle içerikte birebir bulunamadı (biçimlendirme içinde olabilir); düzenleyicide açıp düzeltin.' );
        }
    }
}
