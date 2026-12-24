import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

// joins class names, and the last one wins when two conflict (p-2 + p-4 = p-4)
export function cn(...classes: ClassValue[]) {
  return twMerge(clsx(classes));
}
