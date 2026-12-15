/**
 * Links to the current page in every locale. They are plain anchors, not
 * router links: a change of language is a full navigation to the other
 * locale's URL, and a crawler can follow each one to the translated page.
 */
import { Check, ChevronDown, Languages } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { localeCodes, localeConfig } from "./config";
import { useI18n } from "./I18nProvider";
import { localizePath } from "./routing";

export default function LanguageSwitcher({
  className = "",
  variant = "links",
}: {
  className?: string;
  variant?: "links" | "dropdown";
}) {
  const { locale, t } = useI18n();
  const { pathname, search, hash } = useLocation();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (variant !== "dropdown" || !open) return;
    function onPointerDown(event: PointerEvent) {
      if (!containerRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [variant, open]);

  if (variant === "dropdown") {
    const current = localeConfig.locales[locale];
    const shortCode = locale.split("-")[0].toUpperCase();
    return (
      <div
        ref={containerRef}
        className={`language-dropdown ${className}`.trim()}
      >
        <button
          ref={triggerRef}
          type="button"
          className="language-dropdown-trigger"
          aria-label={t("Language")}
          aria-haspopup="menu"
          aria-expanded={open}
          onClick={() => setOpen((value) => !value)}
        >
          <Languages size={14} aria-hidden="true" />
          <span className="language-dropdown-label">{current.nativeLabel}</span>
          <span className="language-dropdown-code" aria-hidden="true">
            {shortCode}
          </span>
          <ChevronDown size={13} aria-hidden="true" />
        </button>
        {open ? (
          <ul
            className="language-dropdown-menu"
            role="menu"
            aria-label={t("Language")}
          >
            {localeCodes.map((code) => {
              const definition = localeConfig.locales[code];
              const active = code === locale;
              return (
                <li key={code} role="none">
                  <a
                    role="menuitem"
                    href={`${localizePath(pathname, code)}${search}${hash}`}
                    hrefLang={definition.hreflang}
                    lang={definition.hreflang}
                    aria-current={active ? "true" : undefined}
                    onClick={() => setOpen(false)}
                  >
                    <span>{definition.nativeLabel}</span>
                    {active ? <Check size={14} aria-hidden="true" /> : null}
                  </a>
                </li>
              );
            })}
          </ul>
        ) : null}
      </div>
    );
  }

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
