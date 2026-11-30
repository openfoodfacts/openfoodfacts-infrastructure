<?php
# Protect against web entry
if ( !defined( 'MEDIAWIKI' ) ) {
	exit;
}

$wgServer = "https://test-wiki.openfoodfacts.org";

require_once(__DIR__ . '/LocalSettings.php');

$wgPluggableAuth_Config['OpenFoodFacts Login'] = [
    'plugin' => 'OpenIDConnect',
    'data' => [
        'providerURL' => 'https://auth.openfoodfacts.net/realms/openfoodfacts',
        'clientID' => 'OFF-Wiki',
        'clientsecret' => $keycloakClientSecret,
        'redirectURI' => "$wgServer/index.php?title=Special:PluggableAuthLogin&action=openidconnect",
        'codeChallengeMethod' => 'S256', // Enable PKCE
    ]
];
