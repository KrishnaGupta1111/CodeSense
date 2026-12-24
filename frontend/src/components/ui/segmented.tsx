import { cn } from "@/lib/utils";

// a row of buttons where one is selected, e.g. 7 days | 30 days | 90 days
export function Segmented<T extends string | number>({
  label,
  options,
  value,
  onChange,
  className,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div role="group" aria-label={label} className={cn("inline-flex rounded-full bg-surface p-1 shadow-card", className)}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={cn(
            "h-8 rounded-full px-3.5 text-sm font-medium whitespace-nowrap text-ink-muted transition-colors hover:text-ink",
            option.value === value && "bg-accent-soft text-accent-strong hover:text-accent-strong",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
