import { getChangeKey, isDelete, isNormal, parseDiff, tokenize, type HunkData } from "react-diff-view";

import type { Finding, ReviewFile } from "@/lib/api";
import { highlight, languageOf } from "@/lib/highlight";

export function parsePatch(file: ReviewFile): HunkData[] {
  if (!file.patch) return [];
  // github sends only the hunks, the parser also wants the lines git puts above them
  return parseDiff(`diff --git a/f b/f\n--- a/f\n+++ b/f\n${file.patch}`)[0].hunks;
}

export function colorHunks(hunks: HunkData[], path: string) {
  const language = languageOf(path);
  if (!language) return null;
  try {
    return tokenize(hunks, { highlight: true, refractor: { highlight }, language });
  } catch {
    return null; // plain text is fine too
  }
}

// key of the line a finding is about, or null when the diff doesn't show that line
export function changeKeyOf(hunks: HunkData[], line: number): string | null {
  for (const hunk of hunks) {
    for (const change of hunk.changes) {
      if (isDelete(change)) continue;
      const newLine = isNormal(change) ? change.newLineNumber : change.lineNumber;
      if (newLine === line) return getChangeKey(change);
    }
  }
  return null;
}

// findings keep their index in the review, it's what the list, the diff and the j/k keys share
export type IndexedFinding = { index: number; finding: Finding };
