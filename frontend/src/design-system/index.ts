/**
 * One import path for the shared primitives.
 *
 * The dialog, empty state, loading state and external link already existed and
 * are re-exported here rather than rewritten, so there is a single place to
 * import from without duplicating what works.
 */

export {
  Button,
  PageHeader,
  Section,
  StatusBadge,
  Metric,
  HelpTip,
  Field,
  format,
} from "./components";
export type { ButtonTone, StatusTone } from "./components";

export { DataTable, toCsv } from "./DataTable";
export type { Column } from "./DataTable";

export {
  Modal,
  EmptyState,
  Loading,
  ExternalLink,
} from "@/shared/components/ui";
