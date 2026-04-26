import { z } from "https://deno.land/x/zod@v3.22.4/mod.ts";
import { getJudgePrompt } from "./judge-prompts.ts";

export class ValidationFailedError extends Error {
    constructor(public errors: string, public lastOutput: any) {
        super("Validation failed after maximum retries");
        this.name = "ValidationFailedError";
    }
}

export class SystemError extends Error {
    constructor(message: string) {
        super(message);
        this.name = "SystemError";
    }
}

export class JudgeError extends Error {
    constructor(message: string) {
        super(message);
        this.name = "JudgeError";
    }
}

async function runAIJudge(content: string, contentType: string, apiKey: string): Promise<{ pass: boolean, reason: string, correction_prompt: string }> {
    const response = await fetch("https://openrouter.ai/api/v1/chat/completions", {
        method: "POST",
        headers: {
            "Authorization": `Bearer ${apiKey}`,
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            model: "google/gemini-1.5-flash", 
            messages: [{ role: "user", content: getJudgePrompt(contentType, content) }],
            temperature: 0.0, 
            response_format: { type: "json_object" }
        })
    });

    if (!response.ok) {
        throw new SystemError(`Judge API failed: ${response.status} ${response.statusText}`);
    }

    const data = await response.json();
    if (!data?.choices?.[0]?.message?.content) {
        throw new SystemError("Judge API returned invalid structure");
    }

    try {
        const result = JSON.parse(data.choices[0].message.content);
        return {
            pass: Boolean(result.pass),
            reason: result.reason || "Unknown",
            correction_prompt: result.correction_prompt || ""
        };
    } catch (e) {
        throw new JudgeError("Judge failed to return valid JSON");
    }
}

export async function generateWithValidation<T>(
    generatorFn: (correctionPrompt?: string, previousOutput?: any) => Promise<any>,
    schema: z.ZodType<T>,
    contentType: string,
    apiKey: string,
    maxRetries = 1
): Promise<T> {
    let attempt = 0;
    let correctionPrompt: string | undefined = undefined;
    let lastOutput: any = null;

    while (attempt <= maxRetries) {
        try {
            const rawOutput = await generatorFn(correctionPrompt, lastOutput);
            lastOutput = rawOutput;

            let parsed: T;
            try {
                parsed = schema.parse(rawOutput);
            } catch (zodError) {
                correctionPrompt = `Schema validation failed. Errors: ${JSON.stringify((zodError as z.ZodError).errors)}. Fix the JSON structure.`;
                attempt++;
                continue;
            }

            let judgeResult;
            try {
                judgeResult = await runAIJudge(JSON.stringify(parsed), contentType, apiKey);
            } catch (judgeErr) {
                if (judgeErr instanceof JudgeError) {
                    return parsed; // Fallback: Zod passed, Judge hallucinated format
                }
                throw judgeErr;
            }

            if (judgeResult.pass) {
                return parsed; 
            } else {
                correctionPrompt = `QA Failed. Reason: ${judgeResult.reason}. Fix: ${judgeResult.correction_prompt}`;
                attempt++;
            }
        } catch (e) {
            if (e instanceof SystemError) {
                throw e; // Hard break on Network/API errors
            }
            if (e instanceof SyntaxError) {
                correctionPrompt = `Output was not valid JSON. You must return strictly formatted JSON without markdown wrappers.`;
                attempt++;
                continue;
            }
            throw e;
        }
    }

    throw new ValidationFailedError(correctionPrompt || "Max retries exceeded", lastOutput);
}
