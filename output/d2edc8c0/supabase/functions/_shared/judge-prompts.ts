export function getJudgePrompt(contentType: string, content: string): string {
    return `You are an impartial Quality Assurance Judge evaluating a generated ${contentType}.

CRITERIA:
1. Structural Integrity: Does the content match the expected JSON format for a ${contentType}?
2. Factual Consistency: Is the content free of obvious hallucinations, contradictory statements, or logical errors?
3. Syntax: If there is Mermaid.js syntax, is it perfectly valid and free of unescaped characters or markdown syntax errors?
4. Completeness: Are all required fields populated with meaningful content (not placeholders like "TODO" or "...")?

CONTENT TO EVALUATE:
${content}

OUTPUT INSTRUCTIONS:
Return strictly a JSON object with exactly three keys:
{
  "pass": boolean, // true if it perfectly meets all criteria, false if any errors exist
  "reason": string, // brief explanation of the decision
  "correction_prompt": string // if pass=false, provide explicit, actionable instructions for the generator to fix the error. if pass=true, leave empty.
}`;
}
