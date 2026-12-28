ARG BASE=ccd-base:local
FROM ${BASE}
RUN localedef -i zh_TW -f UTF-8 zh_TW.UTF-8
ARG ZONE
ARG LOCALE
ARG LANGSET
ENV TZ=${ZONE} LANG=${LOCALE} LC_ALL=${LOCALE} LANGUAGE=${LANGSET}
COPY system-region.sh /custom-cont-init.d/05-locale-proxy
RUN chmod 755 /custom-cont-init.d/05-locale-proxy && bash /custom-cont-init.d/05-locale-proxy && \
    if [ "$LOCALE" = "zh_TW.UTF-8" ]; then \
        sed -i 's/--lang=en-US/--lang=zh-TW/g' /usr/local/bin/box-launchers && \
        sed -i '/^# 5b)/,/^fi$/d' /custom-cont-init.d/30-user-setup && \
        for file in /etc/opt/chrome/policies/managed/managed_policies.json /etc/chromium/policies/managed/managed_policies.json; do \
          jq '.ApplicationLocaleValue="zh-TW" | .ForcedLanguages=["zh-TW","zh","en-US"] | del(.SpellcheckLanguage)' "$file" > "$file.new" && mv "$file.new" "$file" || exit 1; \
        done; \
    fi && locale charmap | grep UTF-8 && dpkg-query -W claude-desktop
