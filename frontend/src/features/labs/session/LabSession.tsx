// The lab session: pinned pages kept as a strip of links on lab pages, the lab
// keyboard shortcuts, and their help (PRD §11.3). Rendered once by the app
// layout; it shows nothing outside the labs, and no strip until a page is pinned.
import { Keyboard, Pin, X } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";
import { Link, useLocation } from "react-router-dom";

import { breadcrumbsFor } from "@/app/layout/navigation";
import { Button, Modal } from "@/design-system";
import {
  isEditable,
  isLabPath,
  neighbour,
  readPins,
  setSingleKeys,
  shortcutFor,
  singleKeysOn,
  subscribePins,
  toggled,
  writePins,
} from "@/features/labs/session/session";
import "@/features/labs/session/lab-session.css";

const OPEN_HELP = "quanta-lab-shortcuts";

/** A pinned page's name: its lab and, below the lab's front page, the page. */
export function pinLabel(pathname: string): string {
  const crumbs = breadcrumbsFor(pathname);
  const tail = crumbs.length > 2 ? crumbs.slice(-2) : crumbs.slice(-1);
  return tail.map((crumb) => crumb.label).join(" · ");
}

function usePins() {
  return useSyncExternalStore(subscribePins, readPins, readPins);
}

/** Pin the current page and open the shortcuts, for a lab's page header. */
export function LabSessionActions() {
  const location = useLocation();
  const pins = usePins();
  const to = location.pathname + location.search;
  const pinned = pins.some((pin) => pin.to === to);
  return (
    <>
      <Button
        size="sm"
        className="lab-pin-button"
        aria-pressed={pinned}
        title={
          pinned
            ? "Pinned: this page stays in the strip above the lab."
            : "Keep this page in a strip of pinned lab pages."
        }
        icon={<Pin size={15} aria-hidden="true" />}
        onClick={() =>
          writePins(toggled(pins, { to, label: pinLabel(location.pathname) }))
        }
      >
        Pin page
      </Button>
      <Button
        size="sm"
        tone="ghost"
        icon={<Keyboard size={15} aria-hidden="true" />}
        onClick={() => window.dispatchEvent(new Event(OPEN_HELP))}
      >
        Shortcuts
      </Button>
    </>
  );
}

const SHORTCUTS: [string, string][] = [
  ["[ and ]", "Previous and next tab of the lab"],
  ["?", "These shortcuts"],
  ["Ctrl or ⌘ + K", "Search Quanta"],
  ["Ctrl or ⌘ + Enter", "Run the pipeline, in the Pipeline designer"],
  [
    "← and → on a pane handle",
    "Resize side-by-side panes (Shift for bigger steps)",
  ],
  ["Home on a pane handle", "Return the panes to their default widths"],
];

export function LabSession() {
  const location = useLocation();
  const lab = isLabPath(location.pathname);
  const pins = usePins();
  const [help, setHelp] = useState(false);
  const [singleKeys, setSingle] = useState(singleKeysOn);

  useEffect(() => {
    const open = () => setHelp(true);
    window.addEventListener(OPEN_HELP, open);
    return () => window.removeEventListener(OPEN_HELP, open);
  }, []);

  useEffect(() => {
    if (!lab || !singleKeys) return;
    function handle(event: KeyboardEvent) {
      const action = shortcutFor(event, {
        editing: isEditable(event.target),
        dialogOpen: !!document.querySelector('[role="dialog"]'),
      });
      if (!action) return;
      if (action === "help") {
        event.preventDefault();
        setHelp(true);
        return;
      }
      const nav = document.querySelector("nav[data-lab-tabs]");
      if (!nav) return;
      const links = [...nav.querySelectorAll<HTMLAnchorElement>("a[href]")];
      const current = links.findIndex(
        (link) => link.getAttribute("aria-current") === "page",
      );
      const next = neighbour(
        links.length,
        current,
        action === "next-tab" ? 1 : -1,
      );
      if (next === null) return;
      event.preventDefault();
      links[next].click();
      links[next].focus();
    }
    document.addEventListener("keydown", handle);
    return () => document.removeEventListener("keydown", handle);
  }, [lab, singleKeys]);

  const here = location.pathname + location.search;
  return (
    <>
      {lab && pins.length ? (
        <nav className="page lab-pins" aria-label="Pinned lab pages">
          <ul>
            {pins.map((pin) => {
              const current = pin.to === here;
              return (
                <li key={pin.to} className={current ? "current" : undefined}>
                  <Link
                    to={pin.to}
                    title={pin.to}
                    aria-current={current ? "page" : undefined}
                  >
                    {pin.label}
                  </Link>
                  <button
                    type="button"
                    aria-label={`Unpin ${pin.label}`}
                    onClick={() =>
                      writePins(pins.filter((item) => item.to !== pin.to))
                    }
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>
      ) : null}
      <Modal
        open={help}
        onOpenChange={setHelp}
        title="Lab keyboard shortcuts"
        description="Single keys work on lab pages when you are not typing in a field."
      >
        <table className="lab-shortcuts">
          <caption className="sr-only">Lab keyboard shortcuts</caption>
          <thead>
            <tr>
              <th scope="col">Keys</th>
              <th scope="col">Does</th>
            </tr>
          </thead>
          <tbody>
            {SHORTCUTS.map(([keys, does]) => (
              <tr key={keys}>
                <td>
                  <kbd>{keys}</kbd>
                </td>
                <td>{does}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <label className="lab-shortcuts-toggle">
          <input
            type="checkbox"
            checked={singleKeys}
            onChange={(event) => {
              setSingleKeys(event.target.checked);
              setSingle(event.target.checked);
            }}
          />
          Single-key shortcuts ([, ] and ?). Shortcuts with Ctrl or ⌘ always
          work.
        </label>
      </Modal>
    </>
  );
}
