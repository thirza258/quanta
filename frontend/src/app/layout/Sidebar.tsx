import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { useI18n } from "@/i8n/I18nProvider";
import LanguageSwitcher from "@/i8n/LanguageSwitcher";

import { ArrowUpRight, ChevronRight, LogOut, Search, X } from "lucide-react";
import { NavLink, useLocation } from "react-router-dom";
import { nav, navGroups } from "./navigation";

const under = (pathname: string, prefix: string) =>
  pathname === prefix || pathname.startsWith(`${prefix}/`);

/** Entries with a child entry below them in the sidebar. */
const parents = new Set(
  nav.flatMap((item) => (item.parent ? [item.parent] : [])),
);
/** Parents whose child's path sits under their own, as /research/artifacts does. */
const nested = new Set(
  nav.flatMap((item) =>
    item.parent && under(item.path, item.parent) ? [item.parent] : [],
  ),
);
/** Whether `pathname` is one of `parent`'s child entries, or below one. */
const onChildOf = (parent: string, pathname: string) =>
  nav.some((item) => item.parent === parent && under(pathname, item.path));
export default function Sidebar({
  open,
  collapsed,
  onClose,
  onSearch,
  onAccount,
}: {
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onSearch: () => void;
  onAccount: () => void;
}) {
  const { state, user, signOut, setError } = useWorkspace();
  const { pathname } = useLocation();
  const { t } = useI18n();
  return (
    <aside
      id="workspace-sidebar"
      className={`sidebar ${open ? "open" : ""} ${collapsed ? "collapsed" : ""}`}
      aria-label={t("Workspace sidebar")}
      inert={!open}
    >
      <div className="sidebar-header">
        <NavLink
          to="/"
          className="brand"
          aria-label={t("Quanta home")}
          onClick={onClose}
        >
          <img src="/favicon.svg" alt="" />
          <span>
            quanta<span className="brand-dot">.</span>
          </span>
        </NavLink>
        <button
          className="icon-button sidebar-close"
          aria-label={t("Close navigation")}
          onClick={onClose}
        >
          <X size={18} />
        </button>
      </div>
      <div className="sidebar-scroll">
        <div className="workspace-label">
          <span className="workspace-square">Q</span>
          <div>
            {t("Personal workspace")}
            <small>{t("Investment research & learning")}</small>
          </div>
        </div>
        <nav aria-label={t("Main navigation")}>
          {navGroups.map((group, index) => {
            const items = nav.filter((item) => item.group === group.id);
            if (items.length === 0) return null;
            return (
              <div
                key={group.id}
                role="group"
                aria-labelledby={`nav-group-${group.id}`}
              >
                <div
                  className="nav-section-label"
                  id={`nav-group-${group.id}`}
                  style={index ? { marginTop: 22 } : undefined}
                >
                  {t(group.label)}
                </div>
                {items.map(({ path, label, icon: Icon, trailing, parent }) => (
                  <NavLink
                    to={path}
                    key={path}
                    aria-label={t(label)}
                    title={collapsed ? t(label) : undefined}
                    // A parent is not also highlighted on its child's page.
                    // One whose child lives under its path stays highlighted
                    // on its own pages below it (an experiment, for research).
                    end={
                      path === "/" ||
                      (parents.has(path) &&
                        (!nested.has(path) || onChildOf(path, pathname)))
                    }
                    onClick={onClose}
                    className={({ isActive }) =>
                      `nav-item ${parent ? "nav-child" : ""} ${isActive ? "active" : ""}`
                    }
                  >
                    <Icon size={18} strokeWidth={1.7} />
                    <span>{t(label)}</span>
                    {path === "/experiments" && state.experiments.length > 0 ? (
                      <small className="nav-count">
                        {state.experiments.length}
                      </small>
                    ) : null}
                    {trailing ? (
                      <ArrowUpRight className="trailing-icon" size={14} />
                    ) : null}
                  </NavLink>
                ))}
              </div>
            );
          })}
        </nav>
        <div className="learning-note">
          <div className="little-rule" />
          <p>
            {t("Understand the principle.")}
            <br />
            {t("Test the assumption.")}
          </p>
          <span>{t("THE QUANTA APPROACH")}</span>
        </div>
        {!collapsed && (
          <div className="sidebar-legal">
            <div className="sidebar-legal-links">
              <NavLink to="/privacy" onClick={onClose}>
                {t("Privacy")}
              </NavLink>
              <span aria-hidden="true">•</span>
              <NavLink to="/terms" onClick={onClose}>
                {t("Terms")}
              </NavLink>
              <span aria-hidden="true">•</span>
              <span>{t("Self-Hosted")}</span>
            </div>
            <LanguageSwitcher />
            <p>
              {t("This project is under nevatal.id for educational purposes.")}
            </p>
          </div>
        )}
      </div>
      <div className="sidebar-bottom">
        <button
          className="quick-search"
          aria-label={t("Find a lesson")}
          title={collapsed ? t("Find a lesson") : undefined}
          onClick={onSearch}
        >
          <Search size={15} />
          <span>{t("Find a lesson")}</span>
          <kbd>⌘ K</kbd>
        </button>
        <div className="profile-row">
          <button
            className="profile-button"
            aria-label={collapsed ? t("Open workspace account") : undefined}
            title={collapsed ? user?.name || t("Guest researcher") : undefined}
            onClick={onAccount}
          >
            <span className="avatar">
              {user ? user.name.slice(0, 2).toUpperCase() : "G"}
            </span>
            <span>
              {user?.name || t("Guest researcher")}
              <small>
                {user ? t("Personal account") : t("Local workspace")}
              </small>
            </span>
          </button>
          {user ? (
            <button
              className="icon-button"
              aria-label={t("Sign out")}
              title={collapsed ? t("Sign out") : undefined}
              onClick={() => signOut().catch((e) => setError(e.message))}
            >
              <LogOut size={16} />
            </button>
          ) : (
            <button
              className="profile-arrow icon-button"
              aria-label={t("Create account")}
              onClick={onAccount}
            >
              <ChevronRight size={17} />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
