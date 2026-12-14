/**
 * The active locale and its messages, for the whole app.
 *
 * The locale comes from the URL, once, before the first render (see
 * `main.tsx`): changing language is a full navigation to the other locale's
 * URL, so every locale is a separate page a crawler can fetch and index.
 */
import { createContext, useContext, useMemo, type ReactNode } from "react";
import { localeConfig, type LocaleCode } from "./config";
import { localizeHref } from "./routing";
import { createTranslator, type Messages, type Translate } from "./translate";

export type I18n = {
  locale: LocaleCode;
  /** The English text's translation, or the English text itself. */
  t: Translate;
  /** A content href (lesson Markdown) moved under the active locale. */
  localizeHref: (href: string) => string;
};

const english: I18n = {
  locale: localeConfig.defaultLocale,
  t: createTranslator({}),
  localizeHref: (href) => href,
};

const I18nContext = createContext<I18n>(english);

export function I18nProvider({
  locale,
  messages,
  children,
}: {
  locale: LocaleCode;
  messages: Messages;
  children: ReactNode;
}) {
  const value = useMemo<I18n>(
    () => ({
      locale,
      t: createTranslator(messages),
      localizeHref: (href) => localizeHref(href, locale),
    }),
    [locale, messages],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

/** Outside a provider (a unit test), this is English with no messages. */
export function useI18n(): I18n {
  return useContext(I18nContext);
}
