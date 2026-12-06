<?php
/**
 * Admin screens: review list, scan, settings, log.
 *
 * @package AGFO_Free_AI_Workers
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! class_exists( 'AGFO_FAW_Admin' ) ) {
    final class AGFO_FAW_Admin {
        public const SLUG = 'agfo-free-ai-workers';
        public const CAP  = 'manage_options';

        public static function register_hooks(): void {
            add_action( 'admin_menu', [ __CLASS__, 'menu' ] );
            add_action( 'admin_enqueue_scripts', [ __CLASS__, 'assets' ] );
            add_action( 'admin_post_agfo_faw_finding', [ __CLASS__, 'handle_finding' ] );
            add_action( 'admin_post_agfo_faw_scan', [ __CLASS__, 'handle_scan' ] );
            add_action( 'admin_post_agfo_faw_settings', [ __CLASS__, 'handle_settings' ] );
            add_action( 'wp_ajax_agfo_faw_tick', [ __CLASS__, 'ajax_tick' ] );
            add_action( 'wp_ajax_agfo_faw_test', [ __CLASS__, 'ajax_test' ] );
        }

        public static function menu(): void {
            $counts = AGFO_FAW_Store::counts();
            $badge  = $counts['new'] > 0 ? ' <span class="awaiting-mod">' . (int) $counts['new'] . '</span>' : '';
            add_menu_page( 'Free AI Workers', 'Free AI Workers' . $badge, self::CAP, self::SLUG, [ __CLASS__, 'render' ], 'dashicons-shield-alt', 81 );
        }

        public static function assets( string $hook ): void {
            if ( false === strpos( $hook, self::SLUG ) ) {
                return;
            }
            wp_enqueue_style( 'agfo-faw-admin', AGFO_FAW_URL . 'assets/admin.css', [], AGFO_FAW_VERSION );
            wp_enqueue_script( 'agfo-faw-admin', AGFO_FAW_URL . 'assets/admin.js', [], AGFO_FAW_VERSION, true );
            wp_localize_script( 'agfo-faw-admin', 'agfoFaw', [
                'ajax'  => admin_url( 'admin-ajax.php' ),
                'nonce' => wp_create_nonce( 'agfo_faw_ajax' ),
            ] );
        }

        private static function url( array $args = [] ): string {
            return add_query_arg( array_merge( [ 'page' => self::SLUG ], $args ), admin_url( 'admin.php' ) );
        }

        private static function host( string $site ): string {
            return (string) preg_replace( '/^www\./', '', (string) wp_parse_url( $site, PHP_URL_HOST ) );
        }

        private static function edit_link( array $f ): string {
            if ( AGFO_FAW_Scanner::is_local( (string) $f['site'] ) ) {
                return (string) get_edit_post_link( (int) $f['post_id'], 'raw' );
            }
            return rtrim( (string) $f['site'], '/' ) . '/wp-admin/post.php?post=' . (int) $f['post_id'] . '&action=edit';
        }

        public static function render(): void {
            if ( ! current_user_can( self::CAP ) ) {
                wp_die( 'Yetki yok.' );
            }
            $tab  = sanitize_key( (string) ( $_GET['tab'] ?? 'review' ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
            $tabs = [ 'review' => 'İncele', 'scan' => 'Tara', 'settings' => 'Ayarlar', 'log' => 'Kayıt' ];
            echo '<div class="wrap agfo-faw"><h1>Free AI Workers</h1>';
            if ( ! AGFO_FAW_AI::manager_ready() ) {
                echo '<div class="notice notice-error"><p>AGFO AI Manager etkin değil.</p></div>';
            }
            if ( ! empty( $_GET['msg'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended
                $msg  = sanitize_text_field( wp_unslash( $_GET['msg'] ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
                $type = ! empty( $_GET['err'] ) ? 'error' : 'success'; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
                echo '<div class="notice notice-' . esc_attr( $type ) . ' is-dismissible"><p>' . esc_html( $msg ) . '</p></div>';
            }
            echo '<nav class="nav-tab-wrapper">';
            foreach ( $tabs as $k => $label ) {
                echo '<a class="nav-tab' . ( $k === $tab ? ' nav-tab-active' : '' ) . '" href="' . esc_url( self::url( [ 'tab' => $k ] ) ) . '">' . esc_html( $label ) . '</a>';
            }
            echo '</nav>';
            switch ( $tab ) {
                case 'scan':
                    self::render_scan();
                    break;
                case 'settings':
                    self::render_settings();
                    break;
                case 'log':
                    self::render_log();
                    break;
                default:
                    self::render_review();
            }
            echo '</div>';
        }

        private static function render_review(): void {
            // phpcs:disable WordPress.Security.NonceVerification.Recommended
            $status = sanitize_key( (string) ( $_GET['status'] ?? 'new' ) );
            $site   = esc_url_raw( (string) ( $_GET['site'] ?? '' ) );
            $rule   = sanitize_key( (string) ( $_GET['rule'] ?? '' ) );
            $paged  = max( 1, (int) ( $_GET['paged'] ?? 1 ) );
            // phpcs:enable
            $res    = AGFO_FAW_Store::query( [ 'status' => $status, 'site' => $site, 'rule' => $rule, 'page' => $paged, 'per_page' => 50 ] );
            $counts = AGFO_FAW_Store::counts();
            $set    = AGFO_FAW_Settings::get();

            echo '<form method="get" class="agfo-faw-filters"><input type="hidden" name="page" value="' . esc_attr( self::SLUG ) . '">';
            echo '<select name="status"><option value="all">Tümü</option>';
            foreach ( AGFO_FAW_Store::STATUSES as $k => $label ) {
                echo '<option value="' . esc_attr( $k ) . '"' . selected( $status, $k, false ) . '>' . esc_html( $label . ' (' . (int) $counts[ $k ] . ')' ) . '</option>';
            }
            echo '</select><select name="site"><option value="">Tüm siteler</option>';
            foreach ( (array) $set['sites'] as $s ) {
                echo '<option value="' . esc_attr( $s ) . '"' . selected( $site, $s, false ) . '>' . esc_html( self::host( $s ) ) . '</option>';
            }
            echo '</select><select name="rule"><option value="">Tüm kurallar</option>';
            foreach ( AGFO_FAW_Settings::RULES as $k => $label ) {
                echo '<option value="' . esc_attr( $k ) . '"' . selected( $rule, $k, false ) . '>' . esc_html( $label ) . '</option>';
            }
            echo '</select> <button class="button">Filtrele</button></form>';

            if ( ! $res['rows'] ) {
                echo '<p class="agfo-faw-empty">Bulgu yok.</p>';
                return;
            }
            echo '<table class="widefat striped agfo-faw-table"><thead><tr><th>Kural</th><th>Sayfa</th><th>Cümle</th><th>Öneri</th><th>İşlem</th></tr></thead><tbody>';
            foreach ( $res['rows'] as $f ) {
                $local = AGFO_FAW_Scanner::is_local( (string) $f['site'] );
                echo '<tr class="sev-' . esc_attr( $f['severity'] ) . '">';
                echo '<td><span class="agfo-faw-rule rule-' . esc_attr( $f['rule'] ) . '">' . esc_html( AGFO_FAW_Settings::RULES[ $f['rule'] ] ?? $f['rule'] ) . '</span>';
                echo '<div class="agfo-faw-meta">' . ( (int) $f['verified'] ? '✓ ' . esc_html( $f['model'] ?: 'kural' ) : '? doğrulanmadı' ) . '</div></td>';
                echo '<td><a href="' . esc_url( $f['url'] ) . '" target="_blank" rel="noopener">' . esc_html( $f['title'] ?: '(başlıksız)' ) . '</a><div class="agfo-faw-meta">' . esc_html( self::host( (string) $f['site'] ) ) . '</div></td>';
                echo '<td class="agfo-faw-sentence">' . esc_html( $f['sentence'] ) . ( '' !== $f['reason'] ? '<div class="agfo-faw-meta">' . esc_html( $f['reason'] ) . '</div>' : '' ) . '</td>';
                echo '<td><form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" id="faw-f-' . (int) $f['id'] . '">';
                wp_nonce_field( 'agfo_faw_finding_' . (int) $f['id'] );
                echo '<input type="hidden" name="action" value="agfo_faw_finding"><input type="hidden" name="id" value="' . (int) $f['id'] . '">';
                echo '<textarea name="fix" rows="3">' . esc_textarea( $f['fix'] ) . '</textarea></form></td>';
                echo '<td class="agfo-faw-actions">';
                if ( 'new' === $f['status'] ) {
                    if ( $local ) {
                        echo '<button class="button button-primary" form="faw-f-' . (int) $f['id'] . '" name="op" value="apply">Uygula</button>';
                    }
                    echo '<button class="button" form="faw-f-' . (int) $f['id'] . '" name="op" value="approve">' . ( $local ? 'Elle düzelttim' : 'Onayla' ) . '</button>';
                    echo '<button class="button" form="faw-f-' . (int) $f['id'] . '" name="op" value="reject">Reddet</button>';
                } else {
                    echo '<span class="agfo-faw-status">' . esc_html( AGFO_FAW_Store::STATUSES[ $f['status'] ] ?? $f['status'] ) . '</span>';
                    echo '<button class="button-link" form="faw-f-' . (int) $f['id'] . '" name="op" value="reopen">Geri al</button>';
                }
                echo '<a class="button-link" href="' . esc_url( self::edit_link( $f ) ) . '" target="_blank" rel="noopener">Düzenleyici</a>';
                echo '</td></tr>';
            }
            echo '</tbody></table>';
            $pages = (int) ceil( $res['total'] / 50 );
            if ( $pages > 1 ) {
                echo '<p class="agfo-faw-pages">';
                for ( $i = 1; $i <= $pages; $i++ ) {
                    echo $i === $paged ? '<strong>' . (int) $i . '</strong> ' : '<a href="' . esc_url( self::url( [ 'status' => $status, 'site' => $site, 'rule' => $rule, 'paged' => $i ] ) ) . '">' . (int) $i . '</a> ';
                }
                echo '</p>';
            }
        }

        private static function render_scan(): void {
            $st    = AGFO_FAW_Scanner::state();
            $left  = count( AGFO_FAW_Scanner::queue() );
            $total = (int) ( $st['total'] ?? 0 );
            $next  = wp_next_scheduled( AGFO_FAW_Scanner::SCAN_HOOK );
            echo '<div class="agfo-faw-card"><table class="form-table agfo-faw-state" id="agfo-faw-state">';
            echo '<tr><th>Son başlangıç</th><td>' . ( ! empty( $st['started'] ) ? esc_html( wp_date( 'Y-m-d H:i', (int) $st['started'] ) . ' (' . ( $st['by'] ?? '' ) . ')' ) : '—' ) . '</td></tr>';
            echo '<tr><th>Sayfa</th><td><span data-k="done">' . (int) ( $st['done'] ?? 0 ) . '</span> / <span data-k="total">' . $total . '</span> · kuyrukta <span data-k="left">' . (int) $left . '</span></td></tr>';
            echo '<tr><th>Yeni bulgu</th><td data-k="new">' . (int) ( $st['new'] ?? 0 ) . '</td></tr>';
            echo '<tr><th>Model çağrısı</th><td data-k="ai">' . (int) ( $st['ai'] ?? 0 ) . '</td></tr>';
            echo '<tr><th>Sonraki otomatik tarama</th><td>' . ( $next ? esc_html( wp_date( 'Y-m-d H:i', $next ) ) : '—' ) . '</td></tr>';
            if ( ! empty( $st['errors'] ) ) {
                echo '<tr><th>Hata</th><td>' . esc_html( implode( ' | ', (array) $st['errors'] ) ) . '</td></tr>';
            }
            echo '</table>';
            echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" class="agfo-faw-buttons">';
            wp_nonce_field( 'agfo_faw_scan' );
            echo '<input type="hidden" name="action" value="agfo_faw_scan">';
            echo '<button class="button button-primary" name="op" value="start">Taramayı başlat</button> ';
            echo '<button class="button" type="button" id="agfo-faw-run"' . ( $left ? '' : ' disabled' ) . '>Şimdi işle</button> ';
            echo '<button class="button" name="op" value="clear">Kuyruğu temizle</button> ';
            echo '<button class="button" name="op" value="rescan">Tümünü yeniden kontrol et</button>';
            echo '</form><p id="agfo-faw-progress" class="agfo-faw-meta"></p></div>';
        }

        private static function render_settings(): void {
            $set       = AGFO_FAW_Settings::get();
            $providers = AGFO_FAW_AI::providers();
            echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" class="agfo-faw-card">';
            wp_nonce_field( 'agfo_faw_settings' );
            echo '<input type="hidden" name="action" value="agfo_faw_settings">';
            echo '<h2>Modeller</h2><table class="form-table">';
            foreach ( $set['slots'] as $i => $slot ) {
                $p = (string) $slot['provider'];
                echo '<tr><th>' . esc_html( ( 0 === $i ? '1. model' : ( $i + 1 ) . '. model (yedek)' ) ) . '</th><td>';
                echo '<select name="slots[' . (int) $i . '][provider]" class="agfo-faw-provider" data-i="' . (int) $i . '"><option value="">—</option>';
                $opts = $providers;
                if ( '' !== $p && ! isset( $opts[ $p ] ) ) {
                    $opts[ $p ] = $p . ' (anahtar yok)';
                }
                foreach ( $opts as $code => $label ) {
                    echo '<option value="' . esc_attr( $code ) . '"' . selected( $p, $code, false ) . '>' . esc_html( $label ) . '</option>';
                }
                echo '</select> <input type="text" name="slots[' . (int) $i . '][model]" value="' . esc_attr( $slot['model'] ) . '" list="agfo-faw-models-' . esc_attr( $p ) . '" class="regular-text agfo-faw-model" placeholder="model">';
                echo '</td></tr>';
            }
            echo '<tr><th></th><td><button type="button" class="button" id="agfo-faw-test">Modeli dene</button> <span id="agfo-faw-test-out" class="agfo-faw-meta"></span></td></tr>';
            echo '</table>';
            foreach ( array_keys( $providers ) as $code ) {
                echo '<datalist id="agfo-faw-models-' . esc_attr( $code ) . '">';
                foreach ( AGFO_FAW_AI::models( $code ) as $m ) {
                    echo '<option value="' . esc_attr( $m ) . '">';
                }
                echo '</datalist>';
            }

            echo '<h2>Uyum denetimi</h2><table class="form-table">';
            echo '<tr><th>Modül</th><td><label><input type="checkbox" name="compliance" value="1"' . checked( ! empty( $set['compliance'] ), true, false ) . '> Açık</label></td></tr>';
            echo '<tr><th>Kurallar</th><td>';
            foreach ( AGFO_FAW_Settings::RULES as $k => $label ) {
                echo '<label class="agfo-faw-check"><input type="checkbox" name="rules[' . esc_attr( $k ) . ']" value="1"' . checked( ! empty( $set['rules'][ $k ] ), true, false ) . '> ' . esc_html( $label ) . '</label>';
            }
            echo '</td></tr>';
            echo '<tr><th>Siteler</th><td><textarea name="sites" rows="5" class="large-text code">' . esc_textarea( implode( "\n", (array) $set['sites'] ) ) . '</textarea></td></tr>';
            echo '<tr><th>Güncel adres</th><td><input type="text" name="new_address" value="' . esc_attr( $set['new_address'] ) . '" class="large-text"></td></tr>';
            echo '</table>';

            echo '<h2>Tarama</h2><table class="form-table">';
            echo '<tr><th>Otomatik tarama</th><td><select name="schedule">';
            foreach ( [ 'off' => 'Kapalı', 'daily' => 'Günlük', 'weekly' => 'Haftalık' ] as $k => $label ) {
                echo '<option value="' . esc_attr( $k ) . '"' . selected( $set['schedule'], $k, false ) . '>' . esc_html( $label ) . '</option>';
            }
            echo '</select></td></tr>';
            echo '<tr><th>Sayfa / 5 dk</th><td><input type="number" min="1" max="30" name="pages_per_run" value="' . (int) $set['pages_per_run'] . '" class="small-text"></td></tr>';
            echo '<tr><th>Model çağrısı / 5 dk</th><td><input type="number" min="0" max="40" name="ai_per_run" value="' . (int) $set['ai_per_run'] . '" class="small-text"></td></tr>';
            echo '<tr><th>En fazla sayfa</th><td><input type="number" min="10" max="2000" name="max_pages" value="' . (int) $set['max_pages'] . '" class="small-text"></td></tr>';
            echo '</table>';
            submit_button( 'Kaydet' );
            echo '</form>';
        }

        private static function render_log(): void {
            $log = get_option( AGFO_FAW_Store::LOG_OPTION, [] );
            echo '<div class="agfo-faw-card"><pre class="agfo-faw-log">' . esc_html( implode( "\n", is_array( $log ) ? $log : [] ) ?: '—' ) . '</pre></div>';
        }

        private static function back( string $msg, bool $err = false, array $args = [] ): void {
            $ref  = wp_get_referer();
            $base = $ref ? remove_query_arg( [ 'msg', 'err' ], $ref ) : self::url( $args );
            wp_safe_redirect( add_query_arg( array_filter( [ 'msg' => rawurlencode( $msg ), 'err' => $err ? 1 : null ] ), $base ) );
            exit;
        }

        public static function handle_finding(): void {
            $id = (int) ( $_POST['id'] ?? 0 );
            if ( ! current_user_can( self::CAP ) ) {
                wp_die( 'Yetki yok.' );
            }
            check_admin_referer( 'agfo_faw_finding_' . $id );
            $f  = AGFO_FAW_Store::get( $id );
            $op = sanitize_key( (string) ( $_POST['op'] ?? '' ) );
            if ( ! $f ) {
                self::back( 'Bulgu bulunamadı.', true );
            }
            $fix = sanitize_textarea_field( wp_unslash( (string) ( $_POST['fix'] ?? '' ) ) );
            switch ( $op ) {
                case 'apply':
                    $r = AGFO_FAW_Scanner::apply_fix( $f, $fix );
                    if ( is_wp_error( $r ) ) {
                        AGFO_FAW_Store::log( 'Uygulanamadı #' . $id . ': ' . $r->get_error_message() );
                        self::back( $r->get_error_message(), true );
                    }
                    AGFO_FAW_Store::set_status( $id, 'applied', [ 'fix' => $fix ] );
                    AGFO_FAW_Store::log( 'Uygulandı #' . $id . ' — ' . $f['title'] );
                    self::back( 'Düzeltme sayfaya uygulandı (önceki hâli revizyonda).' );
                    break;
                case 'approve':
                    AGFO_FAW_Store::set_status( $id, 'approved', [ 'fix' => $fix ] );
                    self::back( 'Onaylandı.' );
                    break;
                case 'reject':
                    AGFO_FAW_Store::set_status( $id, 'rejected' );
                    self::back( 'Reddedildi; bu cümle tekrar listelenmez.' );
                    break;
                case 'reopen':
                    AGFO_FAW_Store::set_status( $id, 'new' );
                    self::back( 'İncelenecekler listesine alındı.' );
                    break;
            }
            self::back( 'Geçersiz işlem.', true );
        }

        public static function handle_scan(): void {
            if ( ! current_user_can( self::CAP ) ) {
                wp_die( 'Yetki yok.' );
            }
            check_admin_referer( 'agfo_faw_scan' );
            $op = sanitize_key( (string) ( $_POST['op'] ?? '' ) );
            if ( 'clear' === $op ) {
                update_option( AGFO_FAW_Scanner::QUEUE_OPTION, [], false );
                self::back( 'Kuyruk temizlendi.' );
            }
            if ( 'rescan' === $op ) {
                delete_option( AGFO_FAW_Scanner::SEEN_OPTION );
                delete_option( AGFO_FAW_Scanner::CLEAR_OPTION );
            }
            $st = AGFO_FAW_Scanner::start();
            self::back( 'Tarama kuyruğu: ' . (int) $st['total'] . ' sayfa.', ! empty( $st['errors'] ) && 0 === (int) $st['total'] );
        }

        public static function handle_settings(): void {
            if ( ! current_user_can( self::CAP ) ) {
                wp_die( 'Yetki yok.' );
            }
            check_admin_referer( 'agfo_faw_settings' );
            AGFO_FAW_Settings::save( wp_unslash( $_POST ) ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- sanitized in save()
            self::back( 'Kaydedildi.' );
        }

        public static function ajax_tick(): void {
            check_ajax_referer( 'agfo_faw_ajax', 'nonce' );
            if ( ! current_user_can( self::CAP ) ) {
                wp_send_json_error( 'Yetki yok.', 403 );
            }
            $st         = AGFO_FAW_Scanner::tick();
            $st['left'] = count( AGFO_FAW_Scanner::queue() );
            wp_send_json_success( $st );
        }

        public static function ajax_test(): void {
            check_ajax_referer( 'agfo_faw_ajax', 'nonce' );
            if ( ! current_user_can( self::CAP ) ) {
                wp_send_json_error( 'Yetki yok.', 403 );
            }
            $r = AGFO_FAW_AI::chat( 'Answer with one word.', 'Reply with: OK', [ 'max_tokens' => 20 ] );
            if ( $r['ok'] ) {
                wp_send_json_success( $r['provider'] . ' / ' . $r['model'] . ' → ' . mb_substr( $r['text'], 0, 40 ) );
            }
            wp_send_json_error( $r['error'] . ' (' . implode( '; ', $r['tried'] ) . ')' );
        }
    }
}
