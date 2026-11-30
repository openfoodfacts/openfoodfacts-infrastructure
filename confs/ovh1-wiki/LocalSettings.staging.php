<?php
# Protect against web entry
if ( !defined( 'MEDIAWIKI' ) ) {
	exit;
}

# Load environment-specific values before the shared configuration.
require_once(__DIR__ . '/LocalSettings.staging.secrets.php');

$wgServer = "https://test-wiki.openfoodfacts.org";

####################################################
# Extension: AuthProductOpener
# wfLoadExtension( 'AuthProductOpener' );
$wgAuthProductOpenerDomain = 'world.openfoodfacts.org';
#wfLoadExtension( 'mediawiki-extensions-sessionprovider-productopener-master' );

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
