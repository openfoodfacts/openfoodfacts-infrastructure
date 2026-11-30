# Migrating  MediaWiki to Git install

Problem Statement: Currently, MediaWiki is installed manually using the [tarball](https://www.mediawiki.org/w/index.php?title=Download&oldid=8620307). This makes upgrading a bit annoying. Also, the config isnt't tracked in Git, yet.

## Implementation Plan

Migrate both Wiki instances to the [officially supported](https://www.mediawiki.org/w/index.php?title=Comparison_of_distribution_options&oldid=7603538#Git) [Git workflow](https://www.mediawiki.org/w/index.php?title=Download_from_Git&oldid=8266605#MediaWiki_tags_(stable_version)), add `composer.local.json`, and `LocalSettings.php` to `openfoodfacts-infrastructure` git (shortened to `ir` in this document for readability), and document the intended upgrade workflow, and perform an upgrade from `1.43.9` to `1.43.12`.

## Implementation

The following was done for CT 142 (`ENVIRONMENT=staging`), and CT 104 (`ENVIRONMENT=prod`) in that order.

### Clone `ir`

This guide describes the target state after this PR is merged into `develop`
(`confs/ovh1-wiki/` lives in `develop`). Until the merge, check out the
`mediawiki-git` branch instead.

```bash
set -euo pipefail
git clone --depth=5 --branch=develop https://github.com/openfoodfacts/openfoodfacts-infrastructure/ /opt/openfoodfacts-infrastructure
```

Set the environment for all steps below (`staging` on CT 142, `prod` on CT 104):

```bash
export ENVIRONMENT=staging # or: export ENVIRONMENT=prod
```

### Migrating to Git

#### Preparing the existing config

1. Copied `composer.local.json` from the live server and added it to `ir`
1. Fetched `LocalSettings.php` from the live server and split it into the shared `LocalSettings.php` (for both environments), `LocalSettings.${ENVIRONMENT}.php`, and `LocalSettings.${ENVIRONMENT}.secrets.php` (decrypted server-side to `/etc/mediawiki/LocalSettings.secrets.php`, see below).
1. Added all of the `LocalSettings*` files to `ir`, but ensured that the `*.secrets.php` files are encrypted by `git-crypt` (`git-crypt unlock` with an authorized GPG key is required before the secrets are readable).

1. Set the Gerrit user-agent for the runtime user (required by `gerrit.wikimedia.org`, see the [2026-10-21 report](2026-10-21-mediawiki-composer-gerrit-user-agent.md))

   ```bash
   set -euo pipefail
   runuser -u www-data -- git config --global http.userAgent "OpenFoodFacts Wiki (contact@openfoodfacts.org)"
   ```

1. Shallow cloned the MediaWiki `core` repo

   ```bash
   set -euo pipefail
   # Create the target as root with the runtime user as owner; the clone itself runs as www-data.
   install -d -o www-data -g www-data /var/www/mediawiki
   runuser -u www-data -- git clone --depth=1 --branch 1.43.9 --recurse-submodules --shallow-submodules https://gerrit.wikimedia.org/r/mediawiki/core.git /var/www/mediawiki
   ```

1. Installed extensions that are neither MediaWiki core submodules nor in `composer.local.json` (`MobileFrontend`, `FlexDiagrams`)

   ```bash
   set -euo pipefail
   runuser -u www-data -- git clone --depth=1 --branch REL1_43 https://gerrit.wikimedia.org/r/mediawiki/extensions/MobileFrontend.git /var/www/mediawiki/extensions/MobileFrontend
   runuser -u www-data -- git clone --depth=1 --branch REL1_43 https://gerrit.wikimedia.org/r/mediawiki/extensions/FlexDiagrams.git /var/www/mediawiki/extensions/FlexDiagrams
   ```

1. Symlinked the config from the correct environment and `composer.local.json`

   ```bash
   set -euo pipefail
   runuser -u www-data -- ln -s /opt/openfoodfacts-infrastructure/confs/ovh1-wiki/LocalSettings.${ENVIRONMENT}.php /var/www/mediawiki/LocalSettings.php
   runuser -u www-data -- ln -s /opt/openfoodfacts-infrastructure/confs/ovh1-wiki/composer.local.json /var/www/mediawiki/composer.local.json
   ```

1. Manually added the decrypted version of `LocalSettings.${ENVIRONMENT}.secrets.php` to the CT (quoted heredoc: without quotes the shell would expand PHP variables such as `$wgDBpassword` and `$keycloakClientSecret`)

   ```bash
   set -euo pipefail
   umask 077
   mkdir -p /etc/mediawiki/
   cat <<'EOF' > /etc/mediawiki/LocalSettings.secrets.php
   REDACTED
   EOF
   chown -R root:www-data /etc/mediawiki/
   chmod 640 /etc/mediawiki/LocalSettings.secrets.php
   ```

1. Installed Composer dependencies in the prepared installation, so the swapped-in wiki is never live without its `composer.local.json` extensions

   ```bash
   set -euo pipefail
   cd /var/www/mediawiki/
   runuser -u www-data -- php8.4 $(which composer) update --no-dev -o
   ```

1. Moved the existing `images` directory into the prepared installation. The default `images` directory from the Git checkout is moved aside first; its `.htaccess` is kept only if the existing upload directory does not already contain one

   ```bash
   set -euo pipefail
   mv /var/www/mediawiki/images /var/www/mediawiki/images.default
   mv -T /var/www/wiki.openfoodfacts.org/images /var/www/mediawiki/images
   cp -n /var/www/mediawiki/images.default/.htaccess /var/www/mediawiki/images/.htaccess
   rm -rf /var/www/mediawiki/images.default
   ```

1. Carried over the site root `.htaccess` (a Git checkout does not contain the live rewrite rules, e.g. the `rest.php` rule from the [wiki docs](../explanation/services/wiki.md#enabling-rest-api-routing)), and verified Apache rewrite support

   ```bash
   set -euo pipefail
   cp -n /var/www/wiki.openfoodfacts.org/.htaccess /var/www/mediawiki/.htaccess
   grep -q 'rest\.php' /var/www/mediawiki/.htaccess
   apachectl -M | grep -qi rewrite
   ```

1. Cleared pending jobs on the old installation before taking the backup (sample output shown)

   ```bash
   set -euo pipefail
   cd /var/www/wiki.openfoodfacts.org/
   export PHP="runuser -u www-data -- php8.4"
   ${PHP} maintenance/run.php runJobs
   # Sample output:
   # Job queue is empty.
   ```

1. [Backed up the database](https://www.mediawiki.org/w/index.php?title=Manual:Upgrading&oldid=8454587#Back_up_existing_files_and_the_database) with the MariaDB tools. Set the variables to the corresponding values from `/etc/mediawiki/LocalSettings.secrets.php`; `mariadb-dump` will prompt for the password.

   ```bash
   set -euo pipefail
   DB_HOST='<wgDBserver>'
   DB_NAME='<wgDBname>'
   DB_USER='<wgDBuser>'
   BACKUP_DIR="/var/backups/mediawiki/${ENVIRONMENT}"
   BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}-$(date +%F-%H%M%S).sql.gz"

   umask 077
   install -d -m 700 "$BACKUP_DIR"
   if ! mariadb-dump --host="$DB_HOST" --user="$DB_USER" --password \
     --default-character-set=utf8mb4 --single-transaction --quick \
     "$DB_NAME" | gzip > "$BACKUP_FILE"; then
     statuses=("${PIPESTATUS[@]}")
     echo "database backup failed (mariadb-dump=${statuses[0]}, gzip=${statuses[1]})" >&2
     exit 1
   fi
   test -s "$BACKUP_FILE" || { echo "backup file is empty" >&2; exit 1; }
   gzip -t "$BACKUP_FILE"
   ```

1. Backed up the live config and rewrite rules alongside the database dump

   ```bash
   set -euo pipefail
   CONFIG_BACKUP="/var/backups/mediawiki/${ENVIRONMENT}/config-$(date +%F-%H%M%S).tar.gz"
   tar -czhf "$CONFIG_BACKUP" -C /var/www/wiki.openfoodfacts.org LocalSettings.php .htaccess images/.htaccess
   ```

1. Swapped the wiki installations and reloaded PHP-FPM. Rollback (before new uploads accumulate): move `images/` back, then swap the directories back and reload PHP-FPM again.

   ```bash
   set -euo pipefail
   cd /
   mv /var/www/wiki.openfoodfacts.org /var/www/wiki.openfoodfacts.org.old
   if ! mv /var/www/mediawiki /var/www/wiki.openfoodfacts.org; then
     mv /var/www/wiki.openfoodfacts.org.old /var/www/wiki.openfoodfacts.org
     exit 1
   fi
   systemctl reload php8.4-fpm
   ```

### Upgrade

This is a patch upgrade without breaking changes according to the [release notes](https://www.mediawiki.org/w/index.php?title=Release_notes/1.43&oldid=8577105).

1. Moved to the new wiki dir and aliased PHP and git executables for later execution.

   ```bash
   set -euo pipefail
   cd /var/www/wiki.openfoodfacts.org/
   export PHP="runuser -u www-data -- php8.4"
   export GIT="runuser -u www-data -- $(which git)"
   ${PHP} -v # must show PHP 8.4; plain `php`/`composer` would use the default PHP via shebang
   ```

1. Updated the git repo to the newest tag. Composer writes generated files
   (autoload maps, `installed.json`) into the `vendor/` submodule working tree,
   so a plain `submodule update` fails on the next tag switch with
   "local changes would be overwritten". Reset submodules first
   (WARNING: discards local modifications in submodule working trees;
   they are regenerated by the `composer update` step below).

   ```bash
   set -euo pipefail
   export TAG=1.43.12
   ${GIT} fetch --depth=1 origin tag ${TAG}
   ${GIT} checkout ${TAG}
   ${GIT} submodule foreach --recursive 'git reset --hard -q && git clean -fdq'
   ${GIT} submodule update --init --recursive --depth=1
   ```

1. Updated composer deps

   ```bash
   set -euo pipefail
   ${PHP} $(which composer) update --no-dev -o
   ```

1. Ran MediaWiki update script

   ```bash
   set -euo pipefail
   ${PHP} maintenance/run.php update
   ```

1. Reloaded PHP-FPM and verified the upgrade

   ```bash
   set -euo pipefail
   systemctl reload php8.4-fpm
   # Verify https://<wiki>/Special:Version shows the new MediaWiki version and all extensions.
   ```
