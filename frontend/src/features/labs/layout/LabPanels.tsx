// A dashboard's panels in the owner's order, each one collapsible (PRD §11.3:
// configurable dashboards). The order changes with Move up and Move down buttons,
// which work from the keyboard; there is no free-form drag-and-drop docking.
import { ChevronDown, ChevronRight, ArrowDown, ArrowUp } from "lucide-react";
import type { ReactNode } from "react";

import { orderedIds, moved } from "@/features/labs/layout/layoutStore";
import type { LabLayout } from "@/features/labs/layout/useLabLayout";
import "@/features/labs/layout/lab-layout.css";

export type LabPanelSpec = {
  id: string;
  title: string;
  /** The panel's content; null leaves the panel out (nothing to show yet). */
  content: ReactNode;
};

export function LabPanelGroup({
  group,
  panels,
  layout,
  headingLevel = 3,
}: {
  group: string;
  panels: LabPanelSpec[];
  layout: LabLayout;
  headingLevel?: 2 | 3;
}) {
  const shown = panels.filter((panel) => panel.content !== null);
  const order = orderedIds(
    layout.layout.order[group],
    shown.map((panel) => panel.id),
  );
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className="lab-panels">
      {order.map((id, index) => {
        const panel = shown.find((item) => item.id === id)!;
        const closed = !!layout.layout.collapsed[id];
        const body = `lab-panel-${group}-${id}`;
        return (
          <section
            key={id}
            className="lab-panel"
            aria-labelledby={`${body}-title`}
          >
            <div className="lab-panel-head">
              <button
                type="button"
                className="lab-panel-toggle"
                aria-expanded={!closed}
                aria-controls={body}
                onClick={() => layout.toggle(id)}
              >
                {closed ? (
                  <ChevronRight size={16} aria-hidden="true" />
                ) : (
                  <ChevronDown size={16} aria-hidden="true" />
                )}
                <Heading id={`${body}-title`}>{panel.title}</Heading>
              </button>
              <div className="lab-panel-tools">
                <button
                  type="button"
                  aria-label={`Move ${panel.title} up`}
                  disabled={index === 0}
                  onClick={() => layout.setOrder(group, moved(order, id, -1))}
                >
                  <ArrowUp size={15} aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label={`Move ${panel.title} down`}
                  disabled={index === order.length - 1}
                  onClick={() => layout.setOrder(group, moved(order, id, 1))}
                >
                  <ArrowDown size={15} aria-hidden="true" />
                </button>
              </div>
            </div>
            <div id={body} hidden={closed}>
              {panel.content}
            </div>
          </section>
        );
      })}
    </div>
  );
}

/** "Reset layout", shown only when the page's layout was changed. */
export function ResetLayout({ layout }: { layout: LabLayout }) {
  if (!layout.customised) return null;
  return (
    <button
      type="button"
      className="button secondary small"
      onClick={layout.reset}
    >
      Reset layout
    </button>
  );
}
