<?php
# Protect against web entry
if ( !defined( 'MEDIAWIKI' ) ) {
	exit;
}

require_once(__DIR__ . '/LocalSettings.php');
require_once(__DIR__ . '/LocalSettings.prod.secrets.php');

if ( !defined( 'MEDIAWIKI' ) ) {
	exit;
}

## Uncomment this to disable output compression
# $wgDisableOutputCompression = true;

$wgSitename = "Open Food Facts wiki";
$wgMetaNamespace = "Open_Food_Facts_EN";

## The URL base path to the directory containing the wiki;
## defaults for all runtime URL paths are based off of this.
## For more information on customizing the URLs
## (like /w/index.php/Page_title to /wiki/Page_title) please see:
## http://www.mediawiki.org/wiki/Manual:Short_URL
$wgScriptPath = "";
$wgScriptExtension = ".php";
$wgArticlePath = "/$1";

## The protocol and server name to use in fully-qualified URLs
$wgServer = "https://wiki.openfoodfacts.org";

## The relative URL path to the skins directory
$wgStylePath = "$wgScriptPath/skins";


## The relative URL path to the logo.  Make sure you change this from the default,
## or else you'll overwrite your logo when you upgrade!
#$wgLogo             = "$wgScriptPath/images/openfoodfacts-logo-en.png";
#$wgLogo             = "$wgScriptPath/images/f/ff/Logo-135x135b.png";

## Set the site logo(s) using the modern $wgLogos array
$wgLogos = [
    // 1. The 'icon' key is REQUIRED for the Vector-2022 skin (upper-left, 50x50px)
    //'icon' => "$wgScriptPath/images/f/ff/Logo-135x135b.png",
    'icon' => "$wgScriptPath/images/6/65/CMJN_HORIZONTAL_WHITE_BG_OFF.svg",

    // 2. '1x' and '2x' keys are for backwards compatibility with older skins (e.g., 135x135px)
    '1x' => "$wgScriptPath/images/f/ff/Logo-135x135b.png",
    //'2x' => "$wgScriptPath/images/openfoodfacts-logo-270x270.png",
    
    // Optional: Include a wordmark if you want text next to the icon in the header (Vector-2022)
    //'wordmark' => [ 
        //'src' => "$wgScriptPath/images/openfoodfacts-wordmark.svg", 
        // Define max width/height for the wordmark if necessary
        // 'width' => 124, 
        // 'height' => 32 
    //],
];

## UPO means: this is also a user preference option

$wgEnableEmail = true;
$wgEnableUserEmail = true; # UPO

$wgEmergencyContact = "contact@openfoodfacts.org";
$wgPasswordSender = "contact@openfoodfacts.org";


$wgEnotifUserTalk = true; # UPO
$wgEnotifWatchlist = true; # UPO
$wgEmailAuthentication = true;
$wgEnotifMinorEdits = true;
$wgEnotifRevealEditorAddress = true;
$wgEnotifUserTalk = true;
$wgUsersNotifiedOnAllChanges = array( 'WikiSysop', 'Stephane' );


# Experimental charset support for MySQL 5.0.
$wgDBmysql5 = false;


## Shared memory settings
$wgMainCacheType = CACHE_NONE;
$wgMemCachedServers = array();


## To enable image uploads, make sure the 'images' directory
## is writable, then set this to true:
$wgEnableUploads = true;
$wgGroupPermissions['user']['reupload'] = false;
$wgFileExtensions = array_merge($wgFileExtensions, array('doc', 'xls', 'mpp', 'pdf','ppt','pptx','docx','xlsx','jpg','tiff','odt','odg','ods','odp','svg','key'));
$wgAllowTitlesInSVG = true;
$wgUseImageMagick = true;
$wgImageMagickConvertCommand = "/usr/bin/convert";
$wgSVGConverter = 'ImageMagick';
$wgMaxShellMemory = 402400;


# InstantCommons allows wiki to use images from http://commons.wikimedia.org
$wgUseInstantCommons = false;

## If you use ImageMagick (or any other shell command) on a
## Linux server, this will need to be set to the name of an
## available UTF-8 locale
$wgShellLocale = "en_US.utf8";

## If you want to use image uploads under safe mode,
## create the directories images/archive, images/thumb and
## images/temp, and make them all writable. Then uncomment
## this, if it's not already uncommented:
#$wgHashedUploadDirectory = false;

## Set $wgCacheDirectory to a writable directory on the web server
## to make your wiki go slightly faster. The directory should not
## be publically accessible from the web.
$wgCacheDirectory = "$IP/cache";

# Site language code, should be one of the list in ./languages/Names.php
$wgLanguageCode = "en";



wfLoadSkin( 'Vector' );
wfLoadSkin( 'MonoBook' );

## Default skin: you can change the default skin. Use the internal symbolic
## names, ie 'standard', 'nostalgia', 'monobook', 'vector':
#$wgDefaultSkin = "vector";

// Vector-2022 should be used instead of Vector
$wgDefaultSkin = "vector-2022";

// Enable Vector Night Mode
$wgVectorNightMode['beta'] = true;
$wgVectorNightMode['logged_out'] = true;
$wgVectorNightMode['logged_in'] = true;
$wgDefaultUserOptions['vector-theme'] = 'os';



## For attaching licensing metadata to pages, and displaying an
## appropriate copyright notice / icon. GNU Free Documentation
## License and Creative Commons licenses are supported so far.
$wgRightsPage = ""; # Set to the title of a wiki page that describes your license/copyright
$wgRightsUrl = "http://creativecommons.org/licenses/by-sa/3.0/";
$wgRightsText = "Creative Commons Attribution Share Alike";
$wgRightsIcon = "{$wgStylePath}/common/images/cc-by-sa.png";

# Path to the GNU diff3 utility. Used for conflict resolution.
$wgDiff3 = "/usr/bin/diff3";

# Query string length limit for ResourceLoader. You should only set this if
# your web server has a query string length limit (then set it to that limit),
# or if you have suhosin.get.max_value_length set in php.ini (then set it to
# that value)
$wgResourceLoaderMaxQueryLength = -1;

# The following permissions were set based on your choice in the installer
$wgGroupPermissions['*']['createaccount'] = false;
$wgGroupPermissions['*']['edit'] = false;

# "When this option is enabled, users will be able to use the {{DISPLAYTITLE}} magic word 
#  to override the title of a page, provided the selected title normalizes to the same canonical title." 
# https://www.mediawiki.org/wiki/Manual:$wgAllowDisplayTitle
$wgAllowDisplayTitle=true;
$wgRestrictDisplayTitle=false;


# Enabled Extensions. Most extensions are enabled by including the base extension file here
# but check specific extension documentation for more details
# The following extensions were automatically enabled:
wfLoadExtension( 'WikiEditor');
wfLoadExtension( 'Cite');
wfLoadExtension( 'Interwiki');
wfLoadExtension( 'ParserFunctions');
wfLoadExtension( 'TitleBlacklist');
wfLoadExtension( 'Interwiki');


####################################################
# Extension: AuthProductOpener
#wfLoadExtension( 'AuthProductOpener' );
#$wgAuthProductOpenerDomain = 'world.openfoodfacts.org';
#wfLoadExtension( 'mediawiki-extensions-sessionprovider-productopener-master' );

# Trust reverse proxy / load balancer headers
$wgUseCdn = true;
# this is ovh proxy
$wgCdnServersNoPurge = [
    '10.1.0.101',
];

# Settings: AuthRemoteuser
$wgGroupPermissions['*']['autocreateaccount'] = true;
$wgGroupPermissions['*']['createaccount']   = false;
$wgGroupPermissions['*']['read']            = true;
$wgGroupPermissions['user']['edit']            = true;
/**
 * Whether to allow site-wide CSS (MediaWiki:Common.css and friends) on
 * restricted pages like Special:UserLogin or Special:Preferences where
 * JavaScript is disabled for security reasons. As it is possible to
 * execute JavaScript through CSS, setting this to true opens up a
 * potential security hole. Some sites may "skin" their wiki by using
 * site-wide CSS, causing restricted pages to look unstyled and different
 * from the rest of the site.
 *
 * @since 1.25
 */
# Allow to hide "Log in" link via CSS; see: https://wiki.openfoodfacts.org/MediaWiki:Vector.css
$wgAllowSiteCSSOnRestrictedPages = true;
####################################################

// code adding a 'navigation' sidebar block with a login link for logged out users.
// see:  https://www.mediawiki.org/wiki/Manual:Interface/Sidebar#Change_sidebar_content_when_logged_in_(PHP)
$wgHooks['SkinBuildSidebar'][] = 'lfHideSidebar';
function lfHideSidebar( $skin, &$bar ) {
	global $wgUser;
	// Add login link for anonymous users
	if ( !$wgUser->isRegistered() ) { // was !$wgUser->isLoggedIn() - ChN 2025
		$bar['navigation'][] = [
					'text'   => wfMessage( 'login' ) -> text(),
					'href'   => "https://world.openfoodfacts.org/",
					'id'     => 'n-login',
					'active' => '',
				];
	}
	return true;
}


// To grant sysops permissions to edit wiki CSS
$wgGroupPermissions['sysop']['editsitecss'] = true;

// To grant sysops permissions to edit interwiki data
$wgGroupPermissions['sysop']['interwiki'] = true;


# Enables use of WikiEditor by default but still allow users to disable it in preferences
$wgDefaultUserOptions['usebetatoolbar'] = 1;
$wgDefaultUserOptions['usebetatoolbar-cgd'] = 1;

# Displays the Preview and Changes tabs
$wgDefaultUserOptions['wikieditor-preview'] = 1;

# Displays the Publish and Cancel buttons on the top right side
$wgDefaultUserOptions['wikieditor-publish'] = 1;



# End of automatically generated settings.
# Add more configuration options below.
$wgShowExceptionDetails = true;
$wgFavicon = "$wgScriptPath/images/favicon.ico";

$wgExtraNamespaces[500] = "Bug";
$wgExtraNamespaces[501] = "Bug_talk";
$wgExtraNamespaces[502] = "Project";
$wgExtraNamespaces[503] = "Project_talk";
$wgExtraNamespaces[600] = "FR";
$wgExtraNamespaces[601] = "FR_talk";
$wgExtraNamespaces[1000] = "DE";
$wgExtraNamespaces[1001] = "DE_talk";
$wgExtraNamespaces[1100] = "ES";
$wgExtraNamespaces[1101] = "ES_talk";
$wgExtraNamespaces[10000] = "TEST";
$wgExtraNamespaces[15000] = "OBF";
$wgExtraNamespaces[15001] = "OBF_talk";
$wgAllowExternalImages = true;

# Namespaces to be searched by default
$wgNamespacesToBeSearchedDefault = [
   NS_MAIN => true,
   600 => true,
   601 => true,
   1000 => true,
   1001 => true,
   1100 => true,
   1101 => true,
   15000 => true,
   15001 => true,
   "_merge_strategy" => "array_plus"
];


# ####
wfLoadExtension( 'MobileFrontend');
$wgMFAutodetectMobileView = true;
#$wgDefaultMobileSkin = 'vector'; // use Vector skin


# ################################################
# Enable the Slack extension
#wfLoadExtension( 'SlackNotifications');

# Slack extension configuration options
$wgSlackTeamName = "Open Food Facts";
$wgSlackUserName = "wikien";
$wgSlackChannel = "#wiki_off";

// Required. Name the message will appear to be sent from. Change this to whatever you wish it to be.
$wgSlackFromName = $wgSitename;
// URL into your MediaWiki installation with the trailing /.
$wgSlackNotificationWikiUrl      = "https://wiki.openfoodfacts.org/";
// Wiki script name. Leave this to default one if you do not have URL rewriting enabled.
$wgWikiUrlEnding = "index.php?title=";
// What method will be used to send the data to Slack server. By default this is "curl" which only works if you have the curl extension enabled. This can be: "curl" or "file_get_contents". Default: "curl".
$wgSlackSendMethod = "curl";
# ###############################################


$wgDebugLogFile = "/var/tmp/off.wiki.en-debug-{$wgDBname}.log";


# ####
# ReplaceText extension activated
# See: https://wiki.openfoodfacts.org/Special:ReplaceText
wfLoadExtension( 'ReplaceText' );
$wgGroupPermissions['bureaucrat']['replacetext'] = true;


# ####
# MultimediaViewer extension
wfLoadExtension( 'MultimediaViewer' );

# ####
# UniversalLanguageSelector
wfLoadExtension( 'UniversalLanguageSelector' );


# ####
# FontAwesome extension
wfLoadExtension( 'FontAwesome' );


# ####
# VisualEditor config. See: https://www.mediawiki.org/wiki/Extension:VisualEditor
# Does not work for the moment, see:
# * https://phabricator.wikimedia.org/T279039
# * https://www.mediawiki.org/wiki/Topic:W04twdw0x1uegmx0
wfLoadExtension( 'VisualEditor' );
#$wgVisualEditorNamespaces = array_merge( $wgContentNamespaces, array( NS_USER, 600 ) );
# Allowing VisualEditor for our namespaces
for ($x = 500; $x <= 16000; $x++) {
    $egApprovedRevsEnabledNamespaces[$x] = true;
    $wgVisualEditorAvailableNamespaces[$x] = true;
}

# Said to be needed to make VisualEditor work, but isn't necessary in the end
#$wgGroupPermissions['user']['writeapi'] = true; # s/*/user/ after tests

# Beware! setting any property in $wgVirtualRestConfig opts you out of Parsoid auto-configuration
#$wgVirtualRestConfig['modules']['parsoid']['forwardCookies'] = true;
#$wgVirtualRestConfig['modules']['parsoid'] = array(
#    // URL to the Parsoid instance.
#    // You should change $wgServer to match the non-local host running Parsoid
#   'url' => $wgServer . $wgScriptPath . '/rest.php',
#    // Parsoid "domain", see below (optional, rarely needed)
#    'domain' => 'wiki.openfoodfacts.org',
#);
#$wgVisualEditorFullRestbaseURL = "https://wiki.openfoodfacts.org/rest.php/";
if ( $_SERVER['REMOTE_ADDR'] == '10.1.0.104' ) {
  $wgGroupPermissions['*']['read'] = true;
  $wgGroupPermissions['*']['edit'] = true;
  $wgGroupPermissions['*']['writeapi'] = true;
}


# ####
# ExternalData extension
# See: https://www.mediawiki.org/wiki/Extension:External_Data
wfLoadExtension( 'ExternalData' );


# ####
# TemplateData extension
# See: https://www.mediawiki.org/wiki/Extension:TemplateData
wfLoadExtension( 'TemplateData' );


# ####
# InputBox extension
# see: https://www.mediawiki.org/wiki/Extension:InputBox
wfLoadExtension( 'InputBox' );


# ####
# CategoryTree extension
# see: https://www.mediawiki.org/wiki/Extension%3aCategoryTree
wfLoadExtension( 'CategoryTree' );


# Matomo extension
# see: https://www.mediawiki.org/wiki/Extension:Matomo
wfLoadExtension( 'Matomo' );
$wgMatomoURL = "analytics.openfoodfacts.org";
$wgMatomoIDSite = "4";

# Echo extension
#wfLoadExtension( 'Echo' );


# Mermaid extension
# see: https://www.mediawiki.org/wiki/Extension:Mermaid
wfLoadExtension( 'Mermaid' );

wfLoadExtension( 'FlexDiagrams' );

# OpenID & PluggableAuth extensions
# see: https://www.mediawiki.org/wiki/Extension:OpenID_Connect
# and https://www.mediawiki.org/wiki/Extension:PluggableAuth

wfLoadExtension( 'PluggableAuth' );
wfLoadExtension( 'OpenIDConnect' );

$wgPluggableAuth_EnableAutoLogin = false;
$wgPluggableAuth_EnableLocalLogin = false; # Disable local login form as users don't have a password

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

$wgOpenIDConnect_MigrateUsersByUserName = true; # Migrate current users based on username
$wgOpenIDConnect_SingleLogout = true;
