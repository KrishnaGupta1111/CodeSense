import { createElement } from "react";

import { CopyButton } from "@/components/ui/copy-button";
import { highlight, languageOf } from "@/lib/highlight";

export function CodeBlock({ title, code, path }: { title: string; code: string; path: string }) {
  const language = languageOf(path);
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line py-1.5 pr-1.5 pl-4 text-sm text-ink-muted">
        {title}
        <CopyButton text={code} />
      </div>
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[0.8125rem] leading-6">
        <code>{language ? highlight(code, language).map(renderNode) : code}</code>
      </pre>
    </div>
  );
}

function renderNode(node: ReturnType<typeof highlight>[number], key: number): React.ReactNode {
  if (node.type === "text") return node.value;
  if (node.type !== "element") return null;
  const className = (node.properties.className as string[]).join(" ");
  return createElement("span", { key, className }, node.children.map(renderNode));
}
