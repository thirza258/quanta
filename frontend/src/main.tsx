import App from "@/app/App";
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
createRoot(document.getElementById("root")!).render(
  <ErrorBoundary>
    <App />
  </ErrorBoundary>,
);
