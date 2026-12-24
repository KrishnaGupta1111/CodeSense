import { CopyButton } from "@/components/ui/copy-button";

export function CodeBlock({ title, code }: { title: string; code: string }) {
  return (
    <div className="overflow-hidden rounded-xl bg-code text-code-ink">
      <div className="flex items-center justify-between border-b border-code-line py-2 pr-2 pl-4 text-sm text-code-faint">
        {title}
        <CopyButton text={code} />
      </div>
      <pre className="overflow-x-auto p-4 font-mono text-sm leading-6">
        <code>{code}</code>
      </pre>
    </div>
  );
}
