import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Menu, X } from "lucide-react";
import type { Theme } from "../lib/theme";
import { BrandLockup, ThemeToggle } from "./Brand";
import { affectButtonClass } from "./affect/AffectPrimitives";

const NAV: { to: string; label: string }[] = [
  { to: "/docs", label: "How it works" },
  { to: "/#safety", label: "Safety" },
  { to: "/#editions", label: "Editions" },
  { to: "/#quickstart", label: "Quickstart" },
];

export function MarketingHeader({
  theme,
  onToggleTheme,
  overlay = false,
  floating = false,
  consoleLabel = "Open console",
}: {
  theme: Theme;
  onToggleTheme: () => void;
  overlay?: boolean;
  /** Transparent header laid over a full-bleed hero (landing page). */
  floating?: boolean;
  consoleLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const inverted = overlay || floating;
  return (
    <header
      className={
        floating
          ? `absolute inset-x-0 top-0 z-40 ${open ? "bg-navy" : "bg-gradient-to-b from-black/55 to-transparent"}`
          : `sticky top-0 z-40 border-b backdrop-blur ${
              inverted ? "border-white/10 bg-navy/85" : "border-line bg-surface/90"
            }`
      }
    >
      <div className={`mx-auto flex items-center justify-between gap-4 px-4 sm:px-6 ${floating ? "h-16 max-w-[1240px] sm:h-20 sm:px-8" : "h-16 max-w-6xl"}`}>
        <Link to="/" aria-label="SensiOS RobotOps home">
          <BrandLockup inverted={inverted} />
        </Link>
        <nav aria-label="Site navigation" className="hidden items-center gap-1 md:flex">
          {NAV.map((n) => (
            <Link
              key={n.label}
              to={n.to}
              className={`rounded-[var(--aui-radius-sm)] px-3 py-2 text-sm font-medium transition-colors ${
                inverted ? "text-white/75 hover:bg-white/10 hover:text-white" : "text-muted hover:bg-subtle hover:text-ink"
              }`}
            >
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle theme={theme} onToggle={onToggleTheme} inverted={inverted} />
          <Link to="/app/overview" className={affectButtonClass("primary", "md", "hidden sm:inline-flex")}>
            <span>{consoleLabel}</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
          <button
            type="button"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
            className={`inline-flex h-9 w-9 items-center justify-center rounded-[var(--aui-radius-sm)] border md:hidden ${
              inverted ? "border-white/15 text-white" : "border-line text-ink"
            }`}
          >
            {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>
      {open && (
        <nav
          aria-label="Mobile site navigation"
          className={`border-t px-4 py-3 md:hidden ${inverted ? "border-white/10 bg-navy" : "border-line bg-surface"}`}
        >
          {NAV.map((n) => (
            <Link
              key={n.label}
              to={n.to}
              onClick={() => setOpen(false)}
              className={`block rounded-[var(--aui-radius-sm)] px-3 py-2.5 text-sm font-medium ${
                inverted ? "text-white/85" : "text-ink"
              }`}
            >
              {n.label}
            </Link>
          ))}
          <Link to="/app/overview" className={affectButtonClass("primary", "md", "mt-2 w-full")}>
            {consoleLabel}
          </Link>
        </nav>
      )}
    </header>
  );
}

function FooterCol({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <div className="text-xs font-semibold tracking-wide text-white/50 uppercase">{title}</div>
      <ul className="mt-3 space-y-2 text-sm">{children}</ul>
    </div>
  );
}

function FooterLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <li>
      <Link to={to} className="text-white/75 hover:text-white">
        {children}
      </Link>
    </li>
  );
}

export function MarketingFooter() {
  return (
    <footer className="bg-navy text-white">
      <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div>
            <BrandLockup inverted />
            <p className="mt-4 max-w-xs text-sm text-white/60">
              One platform. Every robot. A vendor-neutral control plane for mixed robot fleets, with
              human approvals and verifiable evidence built in.
            </p>
          </div>
          <FooterCol title="Product">
            <FooterLink to="/docs">How it works</FooterLink>
            <FooterLink to="/#safety">Safety model</FooterLink>
            <FooterLink to="/#editions">Editions</FooterLink>
            <FooterLink to="/app/overview">Console</FooterLink>
          </FooterCol>
          <FooterCol title="Learn">
            <FooterLink to="/docs#architecture">Architecture</FooterLink>
            <FooterLink to="/docs#missions">Mission lifecycle</FooterLink>
            <FooterLink to="/docs#agents">AI agents (MCP)</FooterLink>
            <FooterLink to="/docs#deploy">Deploy & self-host</FooterLink>
          </FooterCol>
          <FooterCol title="Company">
            <li>
              <a href="https://sensifai.com" className="text-white/75 hover:text-white">
                sensifai.com
              </a>
            </li>
            <FooterLink to="/docs#editions">Licensing</FooterLink>
          </FooterCol>
        </div>
        <div className="mt-12 flex flex-col gap-3 border-t border-white/10 pt-6 text-xs text-white/45 md:flex-row md:items-center md:justify-between">
          <span>© {new Date().getFullYear()} Sensifai. Community Edition is Apache-2.0.</span>
          <span className="max-w-xl md:text-right">
            SensiOS RobotOps is an operations and governance layer. It does not replace certified
            safety controllers, safety PLCs or hard real-time motion control.
          </span>
        </div>
      </div>
    </footer>
  );
}
