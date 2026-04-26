import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.39.3";
import { v5 } from "https://deno.land/std@0.168.0/uuid/mod.ts";
import { generateWithValidation, ValidationFailedError, SystemError } from "../_shared/validator.ts";
import { LessonSchema } from "../_shared/schemas.ts";

const corsHeaders = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

const NAMESPACE_URL = "6ba7b811-9dad-11d1-80b4-00c04fd430c8"; // Standard DNS namespace for UUIDv5

serve(async (req) => {
    if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });

    try {
        const { sectionId, moduleId, vertical, technicalLevel, profileSummary, userId } = await req.json();

        const supabaseUrl = Deno.env.get("SUPABASE_URL")!;
        const supabaseServiceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
        const supabase = createClient(supabaseUrl, supabaseServiceKey);

        // Deterministic UUIDv5 resolves Type Mismatch Risk on Postgres UUID columns
        const rawKey = `${userId || 'global'}_${vertical}_${sectionId}_${moduleId}_${technicalLevel}`;
        const cacheKey = await v5.generate(NAMESPACE_URL, new TextEncoder().encode(rawKey));
        
        const { data: cachedLesson } = await supabase
            .from("lessons")
            .select("content")
            .eq("id", cacheKey)
            .single();

        if (cachedLesson) {
            return new Response(JSON.stringify(cachedLesson.content), {
                headers: { ...corsHeaders, "Content-Type": "application/json" },
            });
        }

        const apiKey = Deno.env.get("OPENROUTER_API_KEY") || Deno.env.get("LOVABLE_API_KEY");
        if (!apiKey) throw new Error("AI API key not configured");

        let lastUsedPrompt = "";

        const generatorFn = async (correctionPrompt?: string, previousOutput?: any) => {
            lastUsedPrompt = `Generate a lesson for module: ${moduleId} in section: ${sectionId}.
Vertical: ${vertical}. Technical Level: ${technicalLevel}.
User Profile Context: ${profileSummary ? JSON.stringify(profileSummary) : 'None provided'}.
Tailor the content, examples, and strategic value specifically to the user's profile context and vertical.
Include a 'visual_framework' field with valid Mermaid.js syntax.
Output strictly as JSON: { "title": string, "content": string, "visual_framework": string|null, "strategic_value": string }.`;

            if (correctionPrompt && previousOutput) {
                lastUsedPrompt += `\n\n=== PREVIOUS FAILED OUTPUT ===\n${JSON.stringify(previousOutput)}\n\n=== CRITICAL QA CORRECTION REQUIRED ===\n${correctionPrompt}`;
            }

            const response = await fetch("https://openrouter.ai/api/v1/chat/completions", {
                method: "POST",
                headers: { "Authorization": `Bearer ${apiKey}`, "Content-Type": "application/json" },
                body: JSON.stringify({
                    model: "google/gemini-1.5-pro", 
                    messages: [{ role: "user", content: lastUsedPrompt }],
                    response_format: { type: "json_object" }
                })
            });

            if (!response.ok) {
                throw new SystemError(`Generator API failed: ${response.status} ${response.statusText}`);
            }

            const data = await response.json();
            if (!data?.choices?.[0]?.message?.content) {
                throw new SystemError("Generator API returned invalid structure");
            }

            return JSON.parse(data.choices[0].message.content);
        };

        let validLesson;
        try {
            validLesson = await generateWithValidation(generatorFn, LessonSchema, "Lesson Module", apiKey, 1);
        } catch (error) {
            if (error instanceof ValidationFailedError) {
                await supabase.from("qa_failures").insert({
                    content_type: "lesson",
                    original_prompt: lastUsedPrompt,
                    failed_output: error.lastOutput,
                    validation_errors: error.errors
                });

                return new Response(JSON.stringify({
                    fallback: true,
                    title: "Content Unavailable",
                    content: "This lesson is currently undergoing quality assurance. Please check back shortly.",
                    visual_framework: null
                }), { headers: { ...corsHeaders, "Content-Type": "application/json" }, status: 200 });
            }
            throw error; 
        }

        await supabase.from("lessons").upsert({
            id: cacheKey,
            content: validLesson,
            technical_level: technicalLevel
        });

        return new Response(JSON.stringify(validLesson), {
            headers: { ...corsHeaders, "Content-Type": "application/json" },
        });

    } catch (error) {
        return new Response(JSON.stringify({ error: error.message }), {
            status: 500,
            headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
    }
});
