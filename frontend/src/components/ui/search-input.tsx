import { Search } from "lucide-react";

export function SearchInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="relative w-full sm:w-72">
      <Search className="pointer-events-none absolute top-3 left-4 size-4 text-ink-faint" />
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={label}
        aria-label={label}
        className="h-10 w-full rounded-full bg-surface pr-4 pl-10 shadow-card placeholder:text-ink-faint"
      />
    </div>
  );
}
