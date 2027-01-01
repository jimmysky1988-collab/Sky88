const MAX_BODY = 100_000;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}

async function providerPost(url, headers, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: JSON.stringify(payload),
  });
  const raw = await response.text();
  let data;
  try { data = JSON.parse(raw); } catch { data = { error: raw.slice(0, 2000) }; }
  if (!response.ok) {
    throw new Error(`Penyedia AI menolak permintaan (HTTP ${response.status}): ${JSON.stringify(data).slice(0, 2000)}`);
  }
  return data;
}

async function runPipeline(task, env) {
  const required = ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_MODEL", "CLAUDE_MODEL", "SKY_AI_ACCESS_TOKEN"];
  const missing = required.filter((key) => !env[key]);
  if (missing.length) throw new Error("Konfigurasi belum lengkap: " + missing.join(", "));

  const openai = await providerPost(
    (env.OPENAI_BASE_URL || "https://api.openai.com/v1").replace(/\/$/, "") + "/chat/completions",
    { authorization: "Bearer " + env.OPENAI_API_KEY },
    { model: env.OPENAI_MODEL, messages: [{ role: "user", content: task }] }
  );
  const draft = openai.choices?.[0]?.message?.content;
  if (!draft) throw new Error("OpenAI tidak mengembalikan draf.");

  const reviewPrompt =
    "Tinjau draf untuk menjawab tugas. Perbaiki kekeliruan dan kejelasan. " +
    "Jangan mengarang fakta; tandai ketidakpastian bila perlu. Berikan hasil akhir saja.\n\n" +
    "TUGAS:\n" + task + "\n\nDRAF GPT:\n" + draft;

  const claude = await providerPost(
    (env.ANTHROPIC_BASE_URL || "https://api.anthropic.com").replace(/\/$/, "") + "/v1/messages",
    { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01" },
    {
      model: env.CLAUDE_MODEL,
      max_tokens: 8000,
      messages: [{ role: "user", content: reviewPrompt }],
    }
  );
  const reviewed = (claude.content || [])
    .filter((block) => block.type === "text")
    .map((block) => block.text || "")
    .join("");
  return { draft, reviewed_result: reviewed };
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return json({ status: "ok", service: "SKY AI" });
    }
    if (request.method !== "POST" || url.pathname !== "/run") {
      return json({ error: "Not found" }, 404);
    }
    if (!env.SKY_AI_ACCESS_TOKEN || request.headers.get("authorization") !== "Bearer " + env.SKY_AI_ACCESS_TOKEN) {
      return json({ error: "Unauthorized" }, 401);
    }
    const length = Number(request.headers.get("content-length") || 0);
    if (length > MAX_BODY) return json({ error: "Ukuran permintaan tidak valid" }, 413);
    try {
      const raw = await request.text();
      if (!raw || new TextEncoder().encode(raw).length > MAX_BODY) {
        return json({ error: "Ukuran permintaan tidak valid" }, 413);
      }
      const data = JSON.parse(raw);
      const task = typeof data.task === "string" ? data.task.trim() : "";
      if (!task || task.length > 20000) {
        return json({ error: "Isi 'task' wajib diisi (maksimal 20.000 karakter)" }, 400);
      }
      return json(await runPipeline(task, env));
    } catch (error) {
      return json({ error: error instanceof Error ? error.message : "Terjadi kesalahan internal" }, 400);
    }
  },
};
