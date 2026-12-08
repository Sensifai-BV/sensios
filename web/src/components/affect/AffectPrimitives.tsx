import type { ReactNode } from "react";

type BadgeTone = "neutral" | "accent" | "success" | "warning" | "danger" | "sim";

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] text-[var(--aui-ink)]",
  accent: "border-transparent bg-[var(--aui-accent)] text-[var(--aui-accent-ink)]",
  success: "border-transparent bg-[var(--aui-success-bg)] text-[var(--aui-success)]",
  warning: "border-transparent bg-[var(--aui-warning-bg)] text-[var(--aui-warning)]",
  danger: "border-transparent bg-[var(--aui-danger-bg)] text-[var(--aui-danger)]",
  sim: "border-transparent bg-[var(--aui-sim-bg)] text-[var(--aui-sim-ink)]",
};

export function AffectCard({
  title,
  subtitle,
  action,
  children,
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-[var(--aui-radius)] border border-[var(--aui-border)] bg-[var(--aui-surface)] p-4 shadow-xs">
      {(title || action) && (
        <header className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--aui-border)] pb-2.5">
          <div>
            {title && <h2 className="text-sm font-semibold text-[var(--aui-ink)]">{title}</h2>}
            {subtitle && <p className="text-xs text-[var(--aui-ink-muted)]">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function AffectBadge({
  tone = "neutral",
  children,
}: {
  tone?: BadgeTone;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]}`}
    >
      {children}
    </span>
  );
}

export function affectButtonClass(
  variant: "primary" | "secondary" | "danger" = "secondary",
  size: "sm" | "md" = "md",
  className = ""
) {
  const styles = {
    primary: "bg-[var(--aui-accent)] text-[var(--aui-accent-ink)] border-transparent",
    secondary:
      "bg-[var(--aui-surface)] text-[var(--aui-ink)] border-[var(--aui-border)] hover:bg-[var(--aui-surface-subtle)]",
    danger: "bg-[var(--aui-danger-solid)] text-[var(--aui-danger-solid-ink)] border-transparent",
  };
  const sizes = {
    sm: "px-2.5 py-1 text-xs",
    md: "px-3.5 py-1.5 text-sm",
  };
  return `inline-flex cursor-pointer items-center justify-center gap-1.5 rounded-[8px] border font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--aui-accent)] disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${sizes[size]} ${className}`;
}

export function AffectButton({
  variant = "secondary",
  size = "md",
  className = "",
  type = "button",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger";
  size?: "sm" | "md";
}) {
  return (
    <button
      type={type}
      className={affectButtonClass(variant, size, className)}
      {...props}
    />
  );
}

export function AffectStatTile({
  label,
  value,
  hint,
}: {
  label: string;
  value: string | number;
  hint?: string;
}) {
  return (
    <div className="rounded-[var(--aui-radius)] border border-[var(--aui-border)] bg-[var(--aui-surface)] p-3.5">
      <div className="text-xs font-medium text-[var(--aui-ink-muted)]">{label}</div>
      <div className="tabular-nums mt-1 text-2xl font-semibold text-[var(--aui-ink)]">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-[var(--aui-ink-muted)]">{hint}</div>}
    </div>
  );
}
