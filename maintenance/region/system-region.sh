#!/usr/bin/with-contenv bash
set -eu
case "$TZ:$LANG:$LANGUAGE" in
  Asia/Taipei:zh_TW.UTF-8:zh_TW:zh:en|America/Los_Angeles:en_US.UTF-8:en_US:en|America/New_York:en_US.UTF-8:en_US:en) ;;
  *) echo "Unexpected TZ or locale combination" >&2; exit 1 ;;
esac
test -f "/usr/share/zoneinfo/$TZ"
ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime
printf '%s\n' "$TZ" >/etc/timezone
printf 'LANG=%s\nLC_ALL=%s\nLANGUAGE=%s\n' "$LANG" "$LANG" "$LANGUAGE" >/etc/default/locale
printf 'TZ="%s"\nLANG="%s"\nLC_ALL="%s"\nLANGUAGE="%s"\n' "$TZ" "$LANG" "$LANG" "$LANGUAGE" >/etc/environment
sed 's/^/export /' /etc/environment >/etc/profile.d/99-locale.sh
chmod 644 /etc/timezone /etc/default/locale /etc/environment /etc/profile.d/99-locale.sh
