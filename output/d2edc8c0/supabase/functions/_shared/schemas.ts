import { z } from "https://deno.land/x/zod@v3.22.4/mod.ts";

const mermaidRegex = /^(graph\s+(TD|LR|TB|RL)|sequenceDiagram|classDiagram|stateDiagram(-v2)?|pie|mindmap|journey|gantt|erDiagram)/;

// Strict Mermaid Validation with Markdown Stripping
export const MermaidSchema = z.string().refine((val) => {
    if (!val || val.trim() === '') return true; 
    // Strip markdown code blocks before evaluating the first line
    const cleanVal = val.replace(/^