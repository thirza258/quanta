/**
 * Links to the current page in every locale. They are plain anchors, not
 * router links: a change of language is a full navigation to the other
 * locale's URL, and a crawler can follow each one to the translated page.
 */
import { Languages } from "lucide-react";
import { useLocation } from "react-router-dom";
import { localeCodes, localeConfig } from "./config";
import { useI18n } from "./I18nProvider";
import { localizePath } from "./routing";

export default function LanguageSwitcher({
  className = "",
}: {
  className?: string;
}) {
  const { locale, t } = useI18n();
  const { pathname, search, hash } = useLocation();
  return (
    <nav
      className={`language-switcher ${className}`}
      aria-label={t("Language")}
    >
      <Languages size={13} aria-hidden="true" />
      <ul>
        {localeCodes.map((code) => {
          const definition = localeConfig.locales[code];
          return (
            <li key={code}>
              <a
                href={`${localizePath(pathname, code)}${search}${hash}`}
                hrefLang={definition.hreflang}
                lang={definition.hreflang}
                aria-current={code === locale ? "true" : undefined}
              >
                {definition.nativeLabel}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
