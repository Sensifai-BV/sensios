import * as SelectPrimitive from "@radix-ui/react-select";
import { Check, ChevronDown } from "lucide-react";
import { Children, isValidElement, type ReactNode } from "react";
import { cn } from "../../lib/cn";

/*
 * shadcn-style Select on Radix UI (MIT). Keyboard typeahead, focus management and the
 * combobox/listbox ARIA pattern come from Radix; styling comes from our design tokens.
 * Every item carries data-value so automated tests can pick by value.
 */

export type SelectOption = { value: string; label: React.ReactNode; hint?: string };

/** Accepts `<option value>` children (incl. mapped arrays) as an alternative to `options`. */
function optionsFromChildren(children: ReactNode): SelectOption[] {
  const out: SelectOption[] = [];
  Children.toArray(children).forEach((c) => {
    if (isValidElement<{ value?: string; children?: ReactNode }>(c) && c.type === "option") {
      out.push({ value: String(c.props.value ?? ""), label: c.props.children });
    }
  });
  return out;
}

export function Select({
  value,
  onValueChange,
  options: optionsProp,
  children,
  placeholder,
  size = "md",
  className,
  disabled,
  "aria-label": ariaLabel,
  id,
}: {
  value: string;
  onValueChange: (v: string) => void;
  options?: SelectOption[];
  children?: ReactNode;
  placeholder?: string;
  size?: "sm" | "md";
  className?: string;
  disabled?: boolean;
  "aria-label"?: string;
  id?: string;
}) {
  const options = optionsProp ?? optionsFromChildren(children);
  return (
    <SelectPrimitive.Root value={value} onValueChange={onValueChange} disabled={disabled}>
      <SelectPrimitive.Trigger
        id={id}
        aria-label={ariaLabel}
        data-value={value}
        className={cn(
          "touch-target inline-flex w-full items-center justify-between gap-2 rounded-[var(--aui-radius-sm)] border border-line-strong bg-surface px-3 text-left text-ink",
          "focus:border-accent focus:ring-2 focus:ring-[var(--aui-accent-soft)] focus:outline-none data-[placeholder]:text-faint disabled:opacity-50",
          size === "sm" ? "h-8 text-[13px]" : "h-9 text-sm",
          className
        )}
      >
        <span className="min-w-0 truncate">
          <SelectPrimitive.Value placeholder={placeholder} />
        </span>
        <SelectPrimitive.Icon asChild>
          <ChevronDown className="h-4 w-4 shrink-0 text-faint" aria-hidden="true" />
        </SelectPrimitive.Icon>
      </SelectPrimitive.Trigger>
      <SelectPrimitive.Portal>
        <SelectPrimitive.Content
          position="popper"
          sideOffset={4}
          className="z-[60] max-h-[min(var(--radix-select-content-available-height),320px)] min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-[var(--aui-radius-sm)] border border-line bg-surface text-ink shadow-[var(--aui-shadow-lg)]"
        >
          <SelectPrimitive.Viewport className="p-1">
            {options.map((o) => (
              <SelectPrimitive.Item
                key={o.value}
                value={o.value}
                data-value={o.value}
                className="relative flex cursor-pointer items-center rounded-[6px] py-1.5 pr-8 pl-2.5 text-sm outline-none select-none data-[highlighted]:bg-subtle data-[state=checked]:font-medium"
              >
                <div className="min-w-0">
                  <SelectPrimitive.ItemText>{o.label}</SelectPrimitive.ItemText>
                  {o.hint && <div className="text-xs text-muted">{o.hint}</div>}
                </div>
                <SelectPrimitive.ItemIndicator className="absolute right-2 inline-flex">
                  <Check className="h-4 w-4 text-accent" aria-hidden="true" />
                </SelectPrimitive.ItemIndicator>
              </SelectPrimitive.Item>
            ))}
          </SelectPrimitive.Viewport>
        </SelectPrimitive.Content>
      </SelectPrimitive.Portal>
    </SelectPrimitive.Root>
  );
}

/** Convenience: options from plain string values. */
export const opts = (values: readonly string[]): SelectOption[] => values.map((v) => ({ value: v, label: v }));
