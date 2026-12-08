import { Moon, Sun } from "lucide-react";
import type { Theme } from "../lib/theme";

export function BrandMark({ className = "h-8 w-8" }: { className?: string }) {
  return <img src="/favicon-192.png" alt="" aria-hidden="true" className={`${className} rounded-[8px]`} />;
}

export function BrandLockup({
  product = "RobotOps",
  inverted = false,
}: {
  product?: string;
  inverted?: boolean;
}) {
  return (
    <span className="flex items-center gap-2.5">
      <BrandMark />
      <span className="flex flex-col leading-none">
        <span className={`text-[15px] font-semibold tracking-tight ${inverted ? "text-white" : "text-ink"}`}>
          Sensi<span className={inverted ? "text-[#5b9bff]" : "text-accent"}>OS</span>{" "}
          <span className={inverted ? "font-medium text-white/70" : "font-medium text-muted"}>{product}</span>
        </span>
        <span className={`mt-1 text-[11px] ${inverted ? "text-white/50" : "text-faint"}`}>by Sensifai</span>
      </span>
    </span>
  );
}

export function ThemeToggle({
  theme,
  onToggle,
  inverted = false,
}: {
  theme: Theme;
  onToggle: () => void;
  inverted?: boolean;
}) {
  const next = theme === "light" ? "dark" : "light";
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={`Toggle color theme (switch to ${next})`}
      title={`Switch to ${next} theme`}
      className={`touch-target inline-flex h-9 w-9 items-center justify-center rounded-[var(--aui-radius-sm)] border transition-colors ${
        inverted
          ? "border-white/15 text-white/80 hover:bg-white/10 hover:text-white"
          : "border-line text-muted hover:bg-subtle hover:text-ink"
      }`}
    >
      {theme === "light" ? (
        <Moon className="h-4 w-4" aria-hidden="true" />
      ) : (
        <Sun className="h-4 w-4" aria-hidden="true" />
      )}
    </button>
  );
}
