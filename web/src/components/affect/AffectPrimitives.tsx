import { useState, type ReactNode } from "react";

/* ------------------------------------------------------------------ */
/* Tones                                                               */
/* ------------------------------------------------------------------ */

export type BadgeTone = "neutral" | "accent" | "success" | "warning" | "danger" | "sim";

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "border-line bg-subtle text-ink",
  accent: "border-transparent bg-accent-soft text-accent-soft-ink",
  success: "border-transparent bg-ok-bg text-ok",
  warning: "border-transparent bg-warn-bg text-warn",
  danger: "border-transparent bg-bad-bg text-bad",
  sim: "border-transparent bg-accent-soft text-accent-soft-ink",
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-faint",
  accent: "bg-accent",
  success: "bg-ok",
  warning: "bg-warn",
  danger: "bg-bad",
  sim: "bg-accent",
};

/* ------------------------------------------------------------------ */
/* Card                                                                */
/* ------------------------------------------------------------------ */

export function AffectCard({
  title,
  subtitle,
  action,
  children,
  padded = true,
  className = "",
}: {
  title?: string;
  subtitle?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  padded?: boolean;
  className?: string;
}) {
  return (
    <section
      className={`rounded-[var(--aui-radius)] border border-line bg-surface shadow-[var(--aui-shadow)] ${className}`}
    >
      {(title || action) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-3.5">
          <div className="min-w-0">
            {title && <h2 className="text-[15px] font-semibold text-ink">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-[13px] text-muted">{subtitle}</p>}
          </div>
          {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
        </header>
      )}
      <div className={padded ? "p-5" : ""}>{children}</div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Badge / dot                                                         */
/* ------------------------------------------------------------------ */

export function AffectBadge({
  tone = "neutral",
  dot = false,
  live = false,
  children,
  className = "",
}: {
  tone?: BadgeTone;
  dot?: boolean;
  live?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]} ${className}`}
    >
      {(dot || live) && (
        <span
          aria-hidden="true"
          className={`h-1.5 w-1.5 rounded-full ${DOT_CLASSES[tone]} ${live ? "aui-live" : ""}`}
        />
      )}
      {children}
    </span>
  );
}

export function StatusDot({ tone, live = false }: { tone: BadgeTone; live?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-2 w-2 shrink-0 rounded-full ${DOT_CLASSES[tone]} ${live ? "aui-live" : ""}`}
    />
  );
}

/* ------------------------------------------------------------------ */
/* Buttons                                                             */
/* ------------------------------------------------------------------ */

export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";

export function affectButtonClass(
  variant: ButtonVariant = "secondary",
  size: "sm" | "md" | "lg" = "md",
  className = ""
) {
  const styles: Record<ButtonVariant, string> = {
    primary: "bg-accent text-accent-ink border-transparent hover:bg-accent-hover",
    secondary: "bg-surface text-ink border-line-strong hover:bg-subtle",
    danger: "bg-stop text-white border-transparent hover:bg-stop-hover",
    ghost: "bg-transparent text-muted border-transparent hover:bg-subtle hover:text-ink",
  };
  const sizes = {
    sm: "h-8 px-3 text-[13px]",
    md: "h-9 px-3.5 text-sm",
    lg: "h-11 px-5 text-[15px]",
  };
  return `touch-target inline-flex cursor-pointer select-none items-center justify-center gap-1.5 whitespace-nowrap rounded-[var(--aui-radius-sm)] border font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${sizes[size]} ${className}`;
}

export function AffectButton({
  variant = "secondary",
  size = "md",
  className = "",
  type = "button",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: "sm" | "md" | "lg";
}) {
  return <button type={type} className={affectButtonClass(variant, size, className)} {...props} />;
}

/**
 * Two-step confirmation for risky actions (clearing an E-stop, removing a member).
 * Rendered inline so it works with keyboard, screen readers and automated tests alike.
 */
export function ConfirmAction({
  label,
  confirmLabel,
  prompt,
  onConfirm,
  variant = "secondary",
  confirmVariant = "danger",
  size = "sm",
  ariaLabel,
}: {
  label: ReactNode;
  confirmLabel: string;
  prompt: string;
  onConfirm: () => void;
  variant?: ButtonVariant;
  confirmVariant?: ButtonVariant;
  size?: "sm" | "md";
  ariaLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <AffectButton size={size} variant={variant} aria-label={ariaLabel} onClick={() => setOpen(true)}>
        {label}
      </AffectButton>
    );
  }
  return (
    <span
      role="group"
      aria-label={prompt}
      className="inline-flex flex-wrap items-center gap-1.5 rounded-[var(--aui-radius-sm)] border border-line bg-subtle py-1 pr-1 pl-2.5"
    >
      <span className="text-xs text-muted">{prompt}</span>
      <AffectButton
        size="sm"
        variant={confirmVariant}
        onClick={() => {
          setOpen(false);
          onConfirm();
        }}
      >
        {confirmLabel}
      </AffectButton>
      <AffectButton size="sm" variant="ghost" onClick={() => setOpen(false)}>
        Cancel
      </AffectButton>
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Stats & meters                                                      */
/* ------------------------------------------------------------------ */

export function AffectStatTile({
  label,
  value,
  hint,
  tone,
  icon,
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: BadgeTone;
  icon?: ReactNode;
}) {
  const valueTone =
    tone === "danger" ? "text-bad" : tone === "warning" ? "text-warn" : tone === "success" ? "text-ok" : "text-ink";
  return (
    <div className="rounded-[var(--aui-radius)] border border-line bg-surface p-4 shadow-[var(--aui-shadow)]">
      <div className="flex items-center justify-between gap-2 text-[13px] font-medium text-muted">
        <span>{label}</span>
        {icon && <span className="text-faint">{icon}</span>}
      </div>
      <div className={`tabular-nums mt-1.5 text-[26px] leading-8 font-semibold tracking-tight ${valueTone}`}>
        {value}
      </div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </div>
  );
}

export function Meter({
  label,
  used,
  limit,
  hint,
}: {
  label: string;
  used: number;
  limit: number | null;
  hint?: string;
}) {
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  const tone = !limit ? "bg-accent" : pct >= 100 ? "bg-bad" : pct >= 80 ? "bg-warn" : "bg-accent";
  return (
    <div className="rounded-[var(--aui-radius)] border border-line bg-surface p-4">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[13px] font-medium text-muted">{label}</span>
        <span className="tabular-nums text-sm font-semibold text-ink">
          {used} / {limit ?? "∞"}
        </span>
      </div>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={limit ?? used}
        aria-valuenow={used}
        className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-sunken"
      >
        <div className={`h-full rounded-full ${tone}`} style={{ width: limit ? `${pct}%` : "8%" }} />
      </div>
      {hint && <div className="mt-2 text-xs text-muted">{hint}</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Layout helpers                                                      */
/* ------------------------------------------------------------------ */

export function PageHeader({
  title,
  description,
  eyebrow,
  actions,
}: {
  title: string;
  description?: ReactNode;
  eyebrow?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <div className="mb-1.5">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[var(--aui-radius)] border border-dashed border-line-strong px-6 py-10 text-center">
      {icon && <div className="mb-3 text-faint">{icon}</div>}
      <p className="text-sm font-medium text-ink">{title}</p>
      {children && <div className="mt-1 max-w-md text-[13px] text-muted">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Notice({
  tone = "neutral",
  title,
  children,
  role,
  action,
  icon,
}: {
  tone?: BadgeTone;
  title?: string;
  children?: ReactNode;
  role?: "alert" | "status";
  action?: ReactNode;
  icon?: ReactNode;
}) {
  const styles: Record<BadgeTone, string> = {
    neutral: "border-line bg-subtle text-ink",
    accent: "border-transparent bg-accent-soft text-accent-soft-ink",
    sim: "border-transparent bg-accent-soft text-accent-soft-ink",
    success: "border-transparent bg-ok-bg text-ok",
    warning: "border-transparent bg-warn-bg text-warn",
    danger: "border-transparent bg-bad-bg text-bad",
  };
  return (
    <div
      role={role}
      className={`flex items-start justify-between gap-3 rounded-[var(--aui-radius-sm)] border px-3.5 py-2.5 text-sm ${styles[tone]}`}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
        <div className="min-w-0">
          {title && <div className="font-semibold">{title}</div>}
          {children && <div className={title ? "mt-0.5 opacity-90" : ""}>{children}</div>}
        </div>
      </div>
      {action}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Forms                                                               */
/* ------------------------------------------------------------------ */

export const inputClass =
  "touch-target block h-9 w-full rounded-[var(--aui-radius-sm)] border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-[var(--aui-accent-soft)]";

export const textareaClass =
  "block w-full rounded-[var(--aui-radius-sm)] border border-line-strong bg-surface p-3 font-mono text-xs text-ink placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-[var(--aui-accent-soft)]";

export function Field({
  label,
  hint,
  children,
  className = "",
}: {
  label: string;
  hint?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1.5 block text-[13px] font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
    </label>
  );
}

export { Sheet } from "../ui/primitives";

/* ------------------------------------------------------------------ */
/* Data display                                                        */
/* ------------------------------------------------------------------ */

export function KeyValue({ items }: { items: { k: string; v: ReactNode }[] }) {
  return (
    <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-6 gap-y-2 text-sm">
      {items.map((it) => (
        <div key={it.k} className="contents">
          <dt className="text-muted">{it.k}</dt>
          <dd className="min-w-0 break-words text-ink">{it.v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function CodeBlock({
  children,
  label,
  maxHeight = "max-h-72",
}: {
  children: string;
  label?: string;
  maxHeight?: string;
}) {
  return (
    <pre
      tabIndex={0}
      aria-label={label}
      className={`${maxHeight} overflow-auto rounded-[var(--aui-radius-sm)] border border-line bg-sunken p-3.5 font-mono text-xs leading-relaxed text-ink`}
    >
      {children}
    </pre>
  );
}

export const tableClass = "w-full border-collapse text-left text-sm";
export const thClass =
  "border-b border-line bg-subtle px-4 py-2.5 text-xs font-medium whitespace-nowrap text-muted first:rounded-tl-[var(--aui-radius-sm)] last:rounded-tr-[var(--aui-radius-sm)]";
export const tdClass = "border-b border-line px-4 py-3 align-middle";

export function shortHash(h: string | null | undefined, n = 12) {
  if (!h) return "—";
  return `${h.slice(0, n)}…`;
}

export function relativeTime(iso: string | null | undefined) {
  if (!iso) return "never";
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return iso;
  const s = Math.round((Date.now() - t) / 1000);
  if (s < 0) return "just now";
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}
