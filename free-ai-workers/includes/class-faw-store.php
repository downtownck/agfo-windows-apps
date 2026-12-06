<?php
/**
 * Findings table and run log.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_Store' ) ) {
    final class AGFO_FAW_Store {
        public const DB_VERSION = '1';
        public const DB_OPTION  = 'agfo_faw_db_version';
        public const LOG_OPTION = 'agfo_faw_log';

        public const STATUSES = [
            'new'      => 'İncelenecek',
            'applied'  => 'Uygulandı',
            'approved' => 'Onaylandı',
            'rejected' => 'Reddedildi',
        ];

        public static function table(): string {
            global $wpdb;
            return $wpdb->prefix . 'agfo_faw_findings';
        }

        public static function install(): void {
            global $wpdb;
            require_once ABSPATH . 'wp-admin/includes/upgrade.php';
            $t       = self::table();
            $charset = $wpdb->get_charset_collate();
            dbDelta( "CREATE TABLE {$t} (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                hash CHAR(32) NOT NULL,
                module VARCHAR(32) NOT NULL DEFAULT 'compliance',
                site VARCHAR(190) NOT NULL DEFAULT '',
                post_id BIGINT UNSIGNED NOT NULL DEFAULT 0,
                post_type VARCHAR(20) NOT NULL DEFAULT '',
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                rule VARCHAR(32) NOT NULL DEFAULT '',
                severity VARCHAR(10) NOT NULL DEFAULT 'medium',
                sentence TEXT NOT NULL,
                fix TEXT NOT NULL,
                reason TEXT NOT NULL,
                verified TINYINT NOT NULL DEFAULT 0,
                status VARCHAR(12) NOT NULL DEFAULT 'new',
                provider VARCHAR(40) NOT NULL DEFAULT '',
                model VARCHAR(120) NOT NULL DEFAULT '',
                created DATETIME NOT NULL,
                updated DATETIME NOT NULL,
                PRIMARY KEY  (id),
                UNIQUE KEY hash (hash),
                KEY status (status),
                KEY site (site)
            ) {$charset};" );
            update_option( self::DB_OPTION, self::DB_VERSION, false );
        }

        public static function maybe_upgrade(): void {
            if ( get_option( self::DB_OPTION ) !== self::DB_VERSION ) {
                self::install();
            }
        }

        public static function hash( string $site, string $url, string $rule, string $sentence ): string {
            return md5( strtolower( $site ) . '|' . $url . '|' . $rule . '|' . preg_replace( '/\s+/u', ' ', trim( $sentence ) ) );
        }

        /** Insert a finding; an existing one (same page, rule, sentence) keeps its status. Returns true when new. */
        public static function add( array $f ): bool {
            global $wpdb;
            $hash = self::hash( (string) $f['site'], (string) $f['url'], (string) $f['rule'], (string) $f['sentence'] );
            $t    = self::table();
            $id   = $wpdb->get_var( $wpdb->prepare( "SELECT id FROM {$t} WHERE hash = %s", $hash ) ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared
            $now  = current_time( 'mysql' );
            if ( $id ) {
                $wpdb->update( $t, [ 'updated' => $now, 'title' => (string) $f['title'] ], [ 'id' => (int) $id ] );
                return false;
            }
            $wpdb->insert( $t, [
                'hash'      => $hash,
                'module'    => (string) ( $f['module'] ?? 'compliance' ),
                'site'      => (string) $f['site'],
                'post_id'   => (int) ( $f['post_id'] ?? 0 ),
                'post_type' => (string) ( $f['post_type'] ?? '' ),
                'url'       => (string) $f['url'],
                'title'     => (string) $f['title'],
                'rule'      => (string) $f['rule'],
                'severity'  => (string) ( $f['severity'] ?? 'medium' ),
                'sentence'  => (string) $f['sentence'],
                'fix'       => (string) ( $f['fix'] ?? '' ),
                'reason'    => (string) ( $f['reason'] ?? '' ),
                'verified'  => (int) ( $f['verified'] ?? 0 ),
                'status'    => 'new',
                'provider'  => (string) ( $f['provider'] ?? '' ),
                'model'     => mb_substr( (string) ( $f['model'] ?? '' ), 0, 120 ),
                'created'   => $now,
                'updated'   => $now,
            ] );
            return true;
        }

        public static function get( int $id ): ?array {
            global $wpdb;
            $t   = self::table();
            $row = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM {$t} WHERE id = %d", $id ), ARRAY_A ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared
            return is_array( $row ) ? $row : null;
        }

        public static function set_status( int $id, string $status, array $extra = [] ): void {
            global $wpdb;
            if ( ! isset( self::STATUSES[ $status ] ) ) {
                return;
            }
            $wpdb->update( self::table(), array_merge( $extra, [ 'status' => $status, 'updated' => current_time( 'mysql' ) ] ), [ 'id' => $id ] );
        }

        public static function query( array $args ): array {
            global $wpdb;
            $t      = self::table();
            $where  = [ '1=1' ];
            $params = [];
            if ( ! empty( $args['status'] ) && 'all' !== $args['status'] ) {
                $where[]  = 'status = %s';
                $params[] = (string) $args['status'];
            }
            if ( ! empty( $args['site'] ) ) {
                $where[]  = 'site = %s';
                $params[] = (string) $args['site'];
            }
            if ( ! empty( $args['rule'] ) ) {
                $where[]  = 'rule = %s';
                $params[] = (string) $args['rule'];
            }
            $limit  = max( 1, min( 200, (int) ( $args['per_page'] ?? 50 ) ) );
            $offset = max( 0, ( (int) ( $args['page'] ?? 1 ) - 1 ) * $limit );
            $sqlw   = implode( ' AND ', $where );
            $count_sql = "SELECT COUNT(*) FROM {$t} WHERE {$sqlw}";
            $rows_sql  = "SELECT * FROM {$t} WHERE {$sqlw} ORDER BY FIELD(severity,'high','medium','low'), id DESC LIMIT {$limit} OFFSET {$offset}";
            $total = (int) ( $params ? $wpdb->get_var( $wpdb->prepare( $count_sql, $params ) ) : $wpdb->get_var( $count_sql ) ); // phpcs:ignore
            $rows  = $params ? $wpdb->get_results( $wpdb->prepare( $rows_sql, $params ), ARRAY_A ) : $wpdb->get_results( $rows_sql, ARRAY_A ); // phpcs:ignore
            return [ 'total' => $total, 'rows' => is_array( $rows ) ? $rows : [] ];
        }

        public static function counts(): array {
            global $wpdb;
            $t    = self::table();
            $rows = $wpdb->get_results( "SELECT status, COUNT(*) AS n FROM {$t} GROUP BY status", ARRAY_A ); // phpcs:ignore
            $out  = array_fill_keys( array_keys( self::STATUSES ), 0 );
            foreach ( (array) $rows as $r ) {
                $out[ $r['status'] ] = (int) $r['n'];
            }
            return $out;
        }

        public static function log( string $msg ): void {
            $log   = get_option( self::LOG_OPTION, [] );
            $log   = is_array( $log ) ? $log : [];
            array_unshift( $log, '[' . current_time( 'mysql' ) . '] ' . $msg );
            update_option( self::LOG_OPTION, array_slice( $log, 0, 200 ), false );
        }
    }
}
