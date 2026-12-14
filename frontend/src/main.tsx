import App from "@/app/App";
import { I18nProvider } from "@/i8n/I18nProvider";
import { loadMessages } from "@/i8n/messages";
import { applyCourseLocale } from "@/i8n/courses";
import { localeFromPath } from "@/i8n/routing";
import "@/styles/global.css";
import "@/design-system/design-system.css";
// Course overrides follow the shared baseline at every viewport size.
import "@/features/learning/course-layout.css";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import type { ErrorInfo, ReactNode } from "react";
import { Component } from "react";
import { createRoot } from "react-dom/client";
class ErrorBoundary extends Component<
  { children: ReactNode },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Quanta rendering error", error, info);
  }
  render() {
    return this.state.error ? (
      <div className="page">
        <h1>The workspace could not be displayed.</h1>
        <p>Your saved work is still on this device. Reload to try again.</p>
        <button className="button primary" onClick={() => location.reload()}>
          Reload workspace
        </button>
      </div>
    ) : (
      this.props.children
    );
  }
}
// The locale is the URL's first segment (`/ja/...`). Its messages and its
// translated course catalog load before the first render, so a translated page
// never flashes its English text.
const { locale, basename } = localeFromPath(window.location.pathname);
void Promise.all([loadMessages(locale), applyCourseLocale(locale)]).then(
  ([messages]) => {
    createRoot(document.getElementById("root")!).render(
      <ErrorBoundary>
        <I18nProvider locale={locale} messages={messages}>
          <App basename={basename} />
        </I18nProvider>
      </ErrorBoundary>,
    );
  },
);
