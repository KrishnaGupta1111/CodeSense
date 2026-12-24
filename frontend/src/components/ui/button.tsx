import { cn } from "@/lib/utils";

const VARIANTS = {
  primary: "bg-accent text-white hover:bg-accent-strong",
  secondary: "border border-line-strong bg-surface text-ink hover:bg-raised",
  ghost: "text-ink-muted hover:bg-hover hover:text-ink",
  // the two on the blue header
  light: "bg-white text-ink hover:bg-white/90",
  glass: "border border-white/30 bg-white/10 text-white backdrop-blur-sm hover:bg-white/20",
};

type Variant = keyof typeof VARIANTS;

// also used on links that should look like a button
export function buttonStyles(variant: Variant = "secondary", className?: string) {
  return cn(
    "inline-flex h-9 shrink-0 items-center justify-center gap-2 rounded-full px-4 text-sm font-medium whitespace-nowrap",
    "transition-colors disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
    VARIANTS[variant],
    className,
  );
}

export function Button({ variant, className, ...props }: React.ComponentProps<"button"> & { variant?: Variant }) {
  return <button type="button" className={buttonStyles(variant, className)} {...props} />;
}
