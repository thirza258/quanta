import {
  Award,
  BookOpen,
  Boxes,
  ChartNoAxesCombined,
  CircleHelp,
  Database,
  FileText,
  FlaskConical,
  FolderOpen,
  GraduationCap,
  LayoutDashboard,
  Library,
  Microscope,
  Network,
  type LucideIcon,
} from "lucide-react";

/**
 * The whole of the main navigation, as data.
 *
 * It used to be half a model and half hand-written markup: four groups came
 * from here and a "RESOURCES" block was pasted into the sidebar underneath
 * them, so those entries had their own spacing, their own labelling and no
 * group semantics. Everything is in one list now, which is what lets the
 * sidebar, the breadcrumb trail and the command palette agree.
 *
 * The groups follow the information architecture in §5.2. Routes are
 * unchanged: this reorganises how features are presented, not what exists.
 */

export const navGroups = [
  { id: "overview", label: "OVERVIEW" },
  { id: "learning", label: "LEARNING" },
  { id: "trading", label: "TRADING" },
  { id: "research", label: "QUANTITATIVE RESEARCH" },
  { id: "development", label: "DEVELOPMENT" },
  { id: "knowledge", label: "KNOWLEDGE" },
] as const;

export type NavGroup = (typeof navGroups)[number]["id"];

export type NavItem = {
  path: string;
  label: string;
  icon: LucideIcon;
  group: NavGroup;
  /** Show the "leaves the workflow" arrow, as the reference library does. */
  trailing?: boolean;
  /** Also claim these path prefixes when working out where the reader is. */
  owns?: string[];
};

/** Flat and in sidebar order. */
export const nav: NavItem[] = [
  {
    path: "/",
    label: "Overview",
    icon: LayoutDashboard,
    group: "overview",
  },
  {
    path: "/curriculum",
    label: "Curriculum",
    icon: BookOpen,
    group: "learning",
    owns: ["/learn", "/exams"],
  },
  {
    path: "/course-map",
    label: "Course map",
    icon: Network,
    group: "learning",
  },
  {
    path: "/simulator",
    label: "Trading simulator",
    icon: ChartNoAxesCombined,
    group: "trading",
  },
  {
    path: "/research",
    label: "Experiment registry",
    icon: Microscope,
    group: "research",
  },
  {
    path: "/models",
    label: "Model registry",
    icon: Boxes,
    group: "research",
  },
  {
    path: "/lab",
    label: "Strategy lab",
    icon: FlaskConical,
    group: "research",
  },
  {
    path: "/experiments",
    label: "Saved experiments",
    icon: FolderOpen,
    group: "research",
  },
  {
    path: "/data-lab",
    label: "Financial Data Lab",
    icon: Database,
    group: "research",
  },
  {
    path: "/notebook",
    label: "My notebook",
    icon: FileText,
    group: "development",
  },
  {
    path: "/certifications",
    label: "Certifications",
    icon: Award,
    group: "knowledge",
  },
  {
    path: "/resources",
    label: "Learning resources",
    icon: GraduationCap,
    group: "knowledge",
  },
  {
    path: "/library",
    label: "Reference library",
    icon: Library,
    group: "knowledge",
    trailing: true,
  },
  {
    path: "/methodology",
    label: "How Quanta works",
    icon: CircleHelp,
    group: "knowledge",
  },
];

const groupLabels = new Map<NavGroup, string>(
  navGroups.map((group) => [group.id, group.label]),
);

/** Title case, because a breadcrumb is read as prose, not shouted. */
function readable(label: string): string {
  return label.charAt(0) + label.slice(1).toLowerCase();
}

export type Crumb = { label: string; path?: string };

/**
 * The trail for a path: the group it belongs to, the page within it, and the
 * sub-page where there is one.
 *
 * A route the sidebar does not list still resolves, through `owns`, so a
 * lesson reads "Learning · Curriculum · Lesson" rather than falling back to
 * something generic.
 */
export function breadcrumbsFor(pathname: string): Crumb[] {
  const item =
    nav.find((entry) =>
      entry.path === "/"
        ? pathname === "/"
        : pathname === entry.path || pathname.startsWith(`${entry.path}/`),
    ) ??
    nav.find((entry) =>
      entry.owns?.some(
        (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
      ),
    );

  if (!item) {
    // Legal pages and anything else outside the product's main structure.
    const tail = pathname.split("/").filter(Boolean).pop();
    return [
      { label: "Workspace", path: "/" },
      { label: tail ? readable(tail.replace(/-/g, " ")) : "Not found" },
    ];
  }

  const crumbs: Crumb[] = [
    { label: readable(groupLabels.get(item.group) ?? "Workspace") },
  ];
  if (item.path === "/") return [{ label: "Overview" }];
  crumbs.push({ label: item.label, path: item.path });

  const sub = subPageFor(pathname, item);
  if (sub) crumbs.push({ label: sub });
  return crumbs;
}

function subPageFor(pathname: string, item: NavItem): string | null {
  if (pathname.startsWith("/learn/")) return "Lesson";
  if (pathname.startsWith("/exams/")) return "Assessment";
  if (pathname.startsWith("/curriculum/")) return "Track";
  if (pathname === "/research/new") return "New experiment";
  if (pathname === "/research/compare") return "Compare";
  if (pathname.startsWith("/research/")) return "Experiment";
  if (/^\/models\/[^/]+\/compare$/.test(pathname)) return "Compare versions";
  if (pathname.startsWith("/models/")) return "Model";
  if (pathname.startsWith("/certifications/")) return "Certificate";
  if (pathname !== item.path && pathname.startsWith(`${item.path}/`)) {
    const tail = pathname.slice(item.path.length + 1).split("/")[0];
    return tail ? readable(tail.replace(/-/g, " ")) : null;
  }
  return null;
}

/** The label for the current page, for the document title and the topbar. */
export function pageTitleFor(pathname: string): string {
  const crumbs = breadcrumbsFor(pathname);
  return crumbs[crumbs.length - 1]?.label ?? "Workspace";
}
