<?php
# Protect against web entry
if ( !defined( 'MEDIAWIKI' ) ) {
	exit;
}

# Load environment-specific values before the shared configuration.
require_once(__DIR__ . '/LocalSettings.prod.secrets.php');

$wgServer = "https://wiki.openfoodfacts.org";

# Experimental charset support for MySQL 5.0.
$wgDBmysql5 = false;

# Trust reverse proxy / load balancer headers
$wgUseCdn = true;
# this is ovh proxy
$wgCdnServersNoPurge = [
    '10.1.0.101',
];

require_once(__DIR__ . '/LocalSettings.php');

$wgPluggableAuth_Config['OpenFoodFacts Login'] = [
    'plugin' => 'OpenIDConnect',
    'data' => [
        'providerURL' => 'https://auth.openfoodfacts.org/realms/openfoodfacts',
        'clientID' => 'OFF-Wiki',
        'clientsecret' => $keycloakClientSecret,
        'redirectURI' => "$wgServer/index.php?title=Special:PluggableAuthLogin&action=openidconnect",
        'codeChallengeMethod' => 'S256',
    ]
];
