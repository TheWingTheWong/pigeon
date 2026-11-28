import { parseAndValidateExtraction, type ExtractionV1 } from "@pigeon/codec";
import extractionSchema from "../../codec/extraction.schema.json";
import {
  diffChangedFields,
  emptyPartialExtraction,
  parsePartialExtraction,
  type PartialExtraction,
} from "./partialJson.js";
import { SYSTEM_PROMPT } from "./scenarios.js";

export interface StreamExtractionOptions {
  baseUrl: string;
  message: string;
  signal?: AbortSignal;
  onPartial?: (partial: PartialExtraction, newlyChangedFields: string[], rawText: string) => void;
}

export interface StreamExtractionResult {
  extraction: ExtractionV1;
  rawText: string;
  elapsedMs: number;
}

export async function streamExtractionFromLlama(
  opts: StreamExtractionOptions
): Promise<StreamExtractionResult> {
  const start = performance.now();
  const url = `${opts.baseUrl.replace(/\/$/, "")}/v1/chat/completions`;

  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal: opts.signal,
    body: JSON.stringify({
      model: "pigeon",
      temperature: 0,
      stream: true,
      max_tokens: 512,
      chat_template_kwargs: { enable_thinking: false },
      response_format: {
        type: "json_schema",
        json_schema: {
          name: "pigeon_extraction_v1",
          strict: true,
          schema: extractionSchema,
        },
      },
      messages: [
        { role: "system", content: SYSTEM_PROMPT },
        { role: "user", content: opts.message },
      ],
    }),
  });

  if (!response.ok || !response.body) {
    const errText = await response.text().catch(() => response.statusText);
    throw new Error(`llama-server ${response.status}: ${errText}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let sseBuffer = "";
  let fullContent = "";
  let prevPartial = emptyPartialExtraction();

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    sseBuffer += decoder.decode(value, { stream: true });

    let lineEnd: number;
    while ((lineEnd = sseBuffer.indexOf("\n")) >= 0) {
      const line = sseBuffer.slice(0, lineEnd).trim();
      sseBuffer = sseBuffer.slice(lineEnd + 1);
      if (!line.startsWith("data:")) continue;
      const payload = line.slice(5).trim();
      if (!payload || payload === "[DONE]") continue;

      try {
        const parsed = JSON.parse(payload) as {
          choices?: Array<{ delta?: { content?: string } }>;
        };
        const delta = parsed.choices?.[0]?.delta?.content;
        if (delta) {
          fullContent += delta;
          const nextPartial = parsePartialExtraction(fullContent);
          const changed = diffChangedFields(prevPartial, nextPartial);
          if (changed.length > 0 || opts.onPartial) {
            opts.onPartial?.(nextPartial, changed, fullContent);
            prevPartial = nextPartial;
          }
        }
      } catch {
        // Ignore partial SSE JSON lines
      }
    }
  }

  const cleaned = fullContent.trim();
  const extraction = parseAndValidateExtraction(cleaned);
  return {
    extraction,
    rawText: cleaned,
    elapsedMs: Math.round(performance.now() - start),
  };
}

export async function checkLlamaHealth(baseUrl: string): Promise<boolean> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 1500);
  try {
    const res = await fetch(`${baseUrl.replace(/\/$/, "")}/health`, {
      signal: controller.signal,
    });
    return res.ok;
  } catch {
    return false;
  } finally {
    window.clearTimeout(timer);
  }
}
