<?php
/**
 * Plugin Name:       WebSuite für WordPress
 * Description:       Verbindet diese Seite mit der WebSuite: Status, Fassungen und Updates für das Modul „Webseiten“; UTM-Parameter an eingebettete Formulare für die Kampagnen.
 * Version:           0.2.2
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Author:            WebSuite
 * License:           AGPL-3.0-or-later
 * Text Domain:       websuite
 *
 * Zwei Teile, je einzeln einschaltbar unter Einstellungen → WebSuite:
 *
 * - **Prüfen** (`GET /wp-json/websuite/v1/ping`, ohne Anmeldung): Fassung des Plugins, ob eine
 *   Anmeldung ankam und ob Anwendungspasswörter gehen - nur Ja und Nein, damit die WebSuite
 *   sagen kann, woran es liegt, wenn `/status` niemanden angemeldet sieht.
 * - **Status** (`GET /wp-json/websuite/v1/status`): WordPress- und PHP-Fassung, offene Updates
 *   von Kern, Plugins und Themes, Website-Zustand. Nur für Administratoren, angemeldet mit
 *   einem Anwendungspasswort (Benutzer → Profil → Anwendungspasswörter).
 * - **Kampagnen**: UTM-Parameter und Klick-Kennungen (gclid, fbclid, li_fat_id) aus der Adresse
 *   merken und an eingebettete OpnForm-Formulare hängen - so kommt die Kampagne mit dem Lead an.
 *   Dazu eine Besucher-Kennung (`besucher`), die auch an Umami geht (`umami.identify`).
 */

if (!defined('ABSPATH')) {
    exit;
}

define('WEBSUITE_VERSION', '0.2.2');

/** Die Teile und ihre Vorgabe: Status an, Kampagnen aus. */
function websuite_options(): array
{
    $stored = get_option('websuite_options', array());
    return wp_parse_args(is_array($stored) ? $stored : array(), array('status' => true, 'campaigns' => false));
}

// --- Anmeldung -------------------------------------------------------------

/**
 * Manche Server - Apache mit PHP-FPM, oft hinter einem weiteren Proxy - reichen die Kopfzeile
 * `Authorization` nicht an PHP weiter; dann sieht WordPress das Anwendungspasswort nie und
 * antwortet, als wäre niemand angemeldet. Die WebSuite schickt es darum auch als
 * `X-WebSuite-Authorization`, die kommt durch. Hier wird sie nur dorthin gelegt, wo WordPress
 * nachsieht - geprüft wird das Anwendungspasswort wie immer von WordPress selbst.
 */
/** Was ankam, bevor hier etwas umgelegt wurde - für `/ping`. */
$GLOBALS['websuite_received'] = array(
    'authorization' => !empty($_SERVER['HTTP_AUTHORIZATION']) || !empty($_SERVER['REDIRECT_HTTP_AUTHORIZATION']) || !empty($_SERVER['PHP_AUTH_USER']),
    'websuite' => !empty($_SERVER['HTTP_X_WEBSUITE_AUTHORIZATION']),
);

function websuite_auth_fallback(): void
{
    if (!empty($_SERVER['PHP_AUTH_USER']) || !empty($_SERVER['HTTP_AUTHORIZATION']) || !empty($_SERVER['REDIRECT_HTTP_AUTHORIZATION'])) {
        return;
    }
    $header = isset($_SERVER['HTTP_X_WEBSUITE_AUTHORIZATION']) ? (string) $_SERVER['HTTP_X_WEBSUITE_AUTHORIZATION'] : '';
    if (stripos($header, 'Basic ') !== 0) {
        return;
    }
    $decoded = base64_decode(substr($header, 6), true);
    if ($decoded === false || strpos($decoded, ':') === false) {
        return;
    }
    list($user, $password) = explode(':', $decoded, 2);
    $_SERVER['PHP_AUTH_USER'] = $user;
    $_SERVER['PHP_AUTH_PW'] = $password;
}

websuite_auth_fallback();

// --- Status ---------------------------------------------------------------

add_action('rest_api_init', function () {
    if (!websuite_options()['status']) {
        return;
    }
    register_rest_route('websuite/v1', '/ping', array(
        'methods' => 'GET',
        'callback' => 'websuite_ping',
        'permission_callback' => '__return_true',
    ));
    register_rest_route('websuite/v1', '/status', array(
        'methods' => 'GET',
        'callback' => 'websuite_status',
        'permission_callback' => function () {
            return current_user_can('update_core') || current_user_can('manage_options');
        },
    ));
});

function websuite_ping(): array
{
    return array(
        'plugin_version' => WEBSUITE_VERSION,
        'received' => $GLOBALS['websuite_received'],
        'app_passwords' => array(
            'available' => function_exists('wp_is_application_passwords_available') && wp_is_application_passwords_available(),
            'in_use' => class_exists('WP_Application_Passwords') && WP_Application_Passwords::is_in_use(),
        ),
    );
}

function websuite_status(): array
{
    require_once ABSPATH . 'wp-admin/includes/update.php';
    require_once ABSPATH . 'wp-admin/includes/plugin.php';
    require_once ABSPATH . 'wp-admin/includes/theme.php';

    // Frisch nachsehen - WordPress tut es selbst nur alle zwölf Stunden und hält sich an
    // seine eigenen Fristen, wenn es eben erst gefragt hat.
    wp_version_check();
    wp_update_plugins();
    wp_update_themes();

    $core = array();
    foreach ((array) get_core_updates(array('dismissed' => false)) as $update) {
        if (isset($update->response) && $update->response === 'upgrade') {
            $core[] = array('name' => 'WordPress', 'version' => get_bloginfo('version'), 'new_version' => $update->current);
        }
    }

    $plugins = array();
    foreach ((array) get_plugin_updates() as $plugin) {
        $plugins[] = array(
            'name' => $plugin->Name,
            'version' => $plugin->Version,
            'new_version' => isset($plugin->update->new_version) ? $plugin->update->new_version : '',
        );
    }

    $themes = array();
    foreach ((array) get_theme_updates() as $theme) {
        $themes[] = array(
            'name' => $theme->get('Name'),
            'version' => $theme->get('Version'),
            'new_version' => isset($theme->update['new_version']) ? $theme->update['new_version'] : '',
        );
    }

    // Was „Werkzeuge → Website-Zustand“ zuletzt ermittelt hat - leer, wenn ihn nie jemand geöffnet hat.
    $health = json_decode((string) get_transient('health-check-site-status-result'), true);

    return array(
        'plugin_version' => WEBSUITE_VERSION,
        'wp_version' => get_bloginfo('version'),
        'php_version' => PHP_VERSION,
        'updates' => array('core' => $core, 'plugins' => $plugins, 'themes' => $themes),
        'health' => is_array($health) ? $health : new stdClass(),
    );
}

// --- Kampagnen --------------------------------------------------------------

add_action('wp_enqueue_scripts', function () {
    if (!websuite_options()['campaigns']) {
        return;
    }
    wp_enqueue_script('websuite-campaigns', plugins_url('assets/campaigns.js', __FILE__), array(), WEBSUITE_VERSION, true);
});

// --- Einstellungen → WebSuite ---------------------------------------------

add_action('admin_init', function () {
    register_setting('websuite', 'websuite_options', array(
        'type' => 'array',
        'sanitize_callback' => function ($value) {
            return array('status' => !empty($value['status']), 'campaigns' => !empty($value['campaigns']));
        },
    ));
});

add_action('admin_menu', function () {
    add_options_page('WebSuite', 'WebSuite', 'manage_options', 'websuite', 'websuite_settings_page');
});

function websuite_settings_page(): void
{
    $options = websuite_options();
    ?>
    <div class="wrap">
        <h1>WebSuite</h1>
        <form method="post" action="options.php">
            <?php settings_fields('websuite'); ?>
            <table class="form-table" role="presentation">
                <tr>
                    <th scope="row">Status</th>
                    <td>
                        <label>
                            <input type="checkbox" name="websuite_options[status]" value="1" <?php checked($options['status']); ?>>
                            Fassungen und Updates an die WebSuite melden
                        </label>
                        <p class="description">
                            In der WebSuite unter Einstellungen → Verbindungen eine Verbindung „WordPress“ mit
                            Adresse, Benutzer und Anwendungspasswort eines Administrators anlegen.
                        </p>
                    </td>
                </tr>
                <tr>
                    <th scope="row">Kampagnen</th>
                    <td>
                        <label>
                            <input type="checkbox" name="websuite_options[campaigns]" value="1" <?php checked($options['campaigns']); ?>>
                            UTM-Parameter und Besucher-Kennung an eingebettete Formulare (OpnForm) weitergeben
                        </label>
                        <p class="description">
                            Merkt sich die Werte im Browser des Besuchers. Erst einschalten, wenn das
                            Cookie-Banner dafür eine Zustimmung einholt.
                        </p>
                    </td>
                </tr>
            </table>
            <?php submit_button(); ?>
        </form>
    </div>
    <?php
}
