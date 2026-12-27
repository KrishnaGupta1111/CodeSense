import bash from "refractor/bash";
import { refractor } from "refractor/core";
import css from "refractor/css";
import json from "refractor/json";
import jsx from "refractor/jsx";
import markdown from "refractor/markdown";
import markup from "refractor/markup";
import python from "refractor/python";
import sql from "refractor/sql";
import tsx from "refractor/tsx";
import typescript from "refractor/typescript";
import yaml from "refractor/yaml";

for (const language of [bash, css, json, jsx, markdown, markup, python, sql, tsx, typescript, yaml]) {
  refractor.register(language);
}

const LANGUAGES: Record<string, string> = {
  py: "python",
  js: "jsx",
  jsx: "jsx",
  mjs: "jsx",
  ts: "typescript",
  tsx: "tsx",
  css: "css",
  json: "json",
  md: "markdown",
  html: "markup",
  sql: "sql",
  sh: "bash",
  yml: "yaml",
  yaml: "yaml",
};

export function languageOf(path: string): string | null {
  return LANGUAGES[path.split(".").pop() ?? ""] ?? null;
}

// the colored pieces of the code, as a list of nodes. react-diff-view wants the list too, not refractor's root around it
export function highlight(code: string, language: string) {
  return refractor.highlight(code, language).children;
}
