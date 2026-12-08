import * as AccordionPrimitive from "@radix-ui/react-accordion";
import * as CheckboxPrimitive from "@radix-ui/react-checkbox";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import * as ToggleGroupPrimitive from "@radix-ui/react-toggle-group";
import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { Check, ChevronDown, X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "../../lib/cn";

/* shadcn-style wrappers over Radix UI primitives (MIT), styled with the SensiOS tokens. */

/* ---------------------------------------------------------------- Tabs */

export const Tabs = TabsPrimitive.Root;

export function TabsList({ className, ...p }: TabsPrimitive.TabsListProps) {
  return (
    <TabsPrimitive.List
      className={cn("grid auto-cols-fr grid-flow-col gap-1 rounded-[10px] border border-line bg-subtle p-1", className)}
      {...p}
    />
  );
}

export function TabsTrigger({ className, ...p }: TabsPrimitive.TabsTriggerProps) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "touch-target inline-flex h-9 items-center justify-center gap-1.5 rounded-[7px] px-3 text-[13px] font-medium text-muted transition-colors hover:text-ink",
        "data-[state=active]:bg-surface data-[state=active]:text-ink data-[state=active]:shadow-[var(--aui-shadow)]",
        className
      )}
      {...p}
    />
  );
}

export const TabsContent = TabsPrimitive.Content;

/* ------------------------------------------------------- Segmented filter */

export function Segmented({
  value,
  onValueChange,
  items,
  "aria-label": ariaLabel,
}: {
  value: string;
  onValueChange: (v: string) => void;
  items: { value: string; label: string }[];
  "aria-label": string;
}) {
  return (
    <ToggleGroupPrimitive.Root
      type="single"
      value={value}
      onValueChange={(v) => v && onValueChange(v)}
      aria-label={ariaLabel}
      className="inline-flex rounded-[var(--aui-radius-sm)] border border-line bg-subtle p-0.5"
    >
      {items.map((i) => (
        <ToggleGroupPrimitive.Item
          key={i.value}
          value={i.value}
          className="rounded-[6px] px-2.5 py-1 text-xs font-medium text-muted data-[state=on]:bg-surface data-[state=on]:text-ink data-[state=on]:shadow-[var(--aui-shadow)]"
        >
          {i.label}
        </ToggleGroupPrimitive.Item>
      ))}
    </ToggleGroupPrimitive.Root>
  );
}

/* ---------------------------------------------------------------- Checkbox */

export function Checkbox({
  checked,
  onCheckedChange,
  label,
}: {
  checked: boolean;
  onCheckedChange: (v: boolean) => void;
  label: string;
}) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-[13px] text-muted">
      <CheckboxPrimitive.Root
        checked={checked}
        onCheckedChange={(v) => onCheckedChange(v === true)}
        className="inline-flex h-4 w-4 items-center justify-center rounded-[4px] border border-line-strong bg-surface data-[state=checked]:border-accent data-[state=checked]:bg-accent"
      >
        <CheckboxPrimitive.Indicator>
          <Check className="h-3 w-3 text-accent-ink" aria-hidden="true" />
        </CheckboxPrimitive.Indicator>
      </CheckboxPrimitive.Root>
      <span>{label}</span>
    </label>
  );
}

/* ---------------------------------------------------------------- Sheet (Dialog) */

export function Sheet({
  open,
  title,
  description,
  onClose,
  children,
  footer,
}: {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <DialogPrimitive.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-[rgb(6_11_24/0.45)]" />
        <DialogPrimitive.Content
          aria-describedby={description ? undefined : undefined}
          className="aui-sheet fixed inset-y-0 right-0 z-50 flex h-full w-full max-w-lg flex-col border-l border-line bg-surface text-ink shadow-[var(--aui-shadow-lg)] focus:outline-none"
        >
          <div className="flex items-start justify-between gap-3 border-b border-line px-6 py-4">
            <div>
              <DialogPrimitive.Title className="text-base font-semibold">{title}</DialogPrimitive.Title>
              {description ? (
                <DialogPrimitive.Description className="mt-0.5 text-[13px] text-muted">{description}</DialogPrimitive.Description>
              ) : (
                <DialogPrimitive.Description className="sr-only">{title}</DialogPrimitive.Description>
              )}
            </div>
            <DialogPrimitive.Close
              aria-label="Close panel"
              className="rounded-[var(--aui-radius-sm)] p-1.5 text-muted hover:bg-subtle hover:text-ink"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </DialogPrimitive.Close>
          </div>
          <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
          {footer && <div className="border-t border-line px-6 py-3.5">{footer}</div>}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}

/* ---------------------------------------------------------------- Accordion */

export function Accordion({
  items,
  className,
}: {
  items: { q: string; a: ReactNode }[];
  className?: string;
}) {
  return (
    <AccordionPrimitive.Root type="single" collapsible className={className}>
      {items.map((it, i) => (
        <AccordionPrimitive.Item key={it.q} value={`q${i}`} className="border-b border-line last:border-b-0">
          <AccordionPrimitive.Header>
            <AccordionPrimitive.Trigger className="group flex w-full items-center justify-between gap-4 py-5 text-left text-[16px] font-semibold text-ink">
              {it.q}
              <ChevronDown className="h-4 w-4 shrink-0 text-muted transition-transform group-data-[state=open]:rotate-180" aria-hidden="true" />
            </AccordionPrimitive.Trigger>
          </AccordionPrimitive.Header>
          <AccordionPrimitive.Content className="pb-5 text-[15px] leading-relaxed text-muted">{it.a}</AccordionPrimitive.Content>
        </AccordionPrimitive.Item>
      ))}
    </AccordionPrimitive.Root>
  );
}

/* ---------------------------------------------------------------- Tooltip */

export function Tooltip({ content, children }: { content: ReactNode; children: ReactNode }) {
  return (
    <TooltipPrimitive.Provider delayDuration={300}>
      <TooltipPrimitive.Root>
        <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
        <TooltipPrimitive.Portal>
          <TooltipPrimitive.Content
            sideOffset={6}
            className="z-[70] max-w-xs rounded-[6px] bg-ink px-2.5 py-1.5 text-xs text-bg shadow-[var(--aui-shadow-lg)]"
          >
            {content}
          </TooltipPrimitive.Content>
        </TooltipPrimitive.Portal>
      </TooltipPrimitive.Root>
    </TooltipPrimitive.Provider>
  );
}
