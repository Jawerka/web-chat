/**
 * Civitai image + prompt extractors (civitai.com / civitai.red).
 */

/**
 * @param {Document} doc
 * @param {string | null | undefined} url
 * @returns {string | null}
 */
function toAbsoluteUrl(doc, url) {
  if (!url) return null;
  try {
    return new URL(url, doc.location?.href || undefined).href;
  } catch {
    return null;
  }
}

/**
 * Recursively find the first object with meta.prompt.
 * @param {unknown} node
 * @param {number} depth
 * @returns {{ prompt: string, negativePrompt?: string } | null}
 */
function findMetaPrompt(node, depth = 0) {
  if (!node || depth > 40) return null;
  if (Array.isArray(node)) {
    for (const item of node) {
      const found = findMetaPrompt(item, depth + 1);
      if (found) return found;
    }
    return null;
  }
  if (typeof node !== "object") return null;

  const obj = /** @type {Record<string, unknown>} */ (node);
  const meta = obj.meta;
  if (meta && typeof meta === "object") {
    const m = /** @type {Record<string, unknown>} */ (meta);
    if (typeof m.prompt === "string" && m.prompt.trim()) {
      return {
        prompt: m.prompt,
        negativePrompt: typeof m.negativePrompt === "string" ? m.negativePrompt : "",
      };
    }
  }

  for (const value of Object.values(obj)) {
    const found = findMetaPrompt(value, depth + 1);
    if (found) return found;
  }
  return null;
}

/**
 * @param {string} raw
 * @returns {{ prompt: string, negativePrompt?: string } | null}
 */
function parsePromptFromRawScript(raw) {
  const promptMatch = raw.match(/"prompt"\s*:\s*"((?:[^"\\]|\\.)*)"/);
  if (!promptMatch) return null;
  let prompt = promptMatch[1];
  try {
    prompt = JSON.parse(`"${prompt}"`);
  } catch {
    prompt = prompt.replace(/\\"/g, '"').replace(/\\n/g, "\n");
  }
  if (!prompt.trim()) return null;

  let negativePrompt = "";
  const negMatch = raw.match(/"negativePrompt"\s*:\s*"((?:[^"\\]|\\.)*)"/);
  if (negMatch) {
    try {
      negativePrompt = JSON.parse(`"${negMatch[1]}"`);
    } catch {
      negativePrompt = negMatch[1].replace(/\\"/g, '"').replace(/\\n/g, "\n");
    }
  }
  return { prompt, negativePrompt };
}

/**
 * Format as a single "tag" so formatTags sort/join does not reorder the prompt.
 * @param {{ prompt: string, negativePrompt?: string }} meta
 * @returns {string}
 */
export function formatCivitaiPromptText(meta) {
  const prompt = meta.prompt.trim();
  const negative = (meta.negativePrompt || "").trim();
  if (!negative) return prompt;
  return `${prompt}\nNegative prompt: ${negative}`;
}

/**
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractCivitai(doc) {
  const script = doc.querySelector("script#__NEXT_DATA__");
  let meta = null;

  if (script?.textContent) {
    try {
      meta = findMetaPrompt(JSON.parse(script.textContent));
    } catch {
      meta = null;
    }
    if (!meta) {
      meta = parsePromptFromRawScript(script.textContent);
    }
  }

  if (!meta) {
    const html = doc.documentElement?.innerHTML || "";
    meta = parsePromptFromRawScript(html);
  }

  if (!meta) return [];
  return [formatCivitaiPromptText(meta)];
}

/**
 * Upgrade width=N path segment to original=true.
 * @param {string} url
 * @returns {string}
 */
export function upgradeCivitaiOriginal(url) {
  return url.replace(/\/width=\d+\//i, "/original=true/");
}

/**
 * @param {string} url
 * @returns {boolean}
 */
function isTinyCivitaiThumb(el) {
  if (!el || el.nodeType !== 1) return false;
  const style = el.getAttribute("style") || "";
  if (/max-width\s*:\s*3[0-9]px|width\s*:\s*3[0-9]px/i.test(style)) return true;
  const w = Number(el.getAttribute("width") || 0);
  const h = Number(el.getAttribute("height") || 0);
  if ((w > 0 && w <= 64) || (h > 0 && h <= 64)) return true;
  return false;
}

/**
 * Collect image.civitai.com URLs from DOM + page text (saved refs may use local img src).
 * @param {Document} doc
 * @returns {string[]}
 */
function collectCivitaiUrls(doc) {
  /** @type {string[]} */
  const found = [];

  const imgs = [...doc.querySelectorAll('img[src*="image.civitai.com"]')];
  imgs.sort((a, b) => {
    const aScore = (a.className || "").includes("max-h-full") ? 1 : 0;
    const bScore = (b.className || "").includes("max-h-full") ? 1 : 0;
    return bScore - aScore;
  });

  for (const img of imgs) {
    if (isTinyCivitaiThumb(img)) continue;
    const abs = toAbsoluteUrl(doc, img.getAttribute("src"));
    if (abs) found.push(abs);
  }

  // JSON-LD / inline URLs (refs often rewrite <img src> to local files)
  const html = doc.documentElement?.innerHTML || "";
  const re = /https:\/\/image\.civitai\.com\/[^\s"'<>]+/gi;
  let m;
  while ((m = re.exec(html)) !== null) {
    found.push(m[0].replace(/&amp;/g, "&"));
  }

  // Rebuild from __NEXT_DATA__ hash if needed
  const script = doc.querySelector("script#__NEXT_DATA__")?.textContent || "";
  const baseMatch =
    found.find((u) => /image\.civitai\.com\//i.test(u))?.match(
      /^(https:\/\/image\.civitai\.com\/[^/]+)/i
    ) ||
    html.match(/(https:\/\/image\.civitai\.com\/[^/"'\s]+)/i);
  const base = baseMatch ? baseMatch[1] : null;
  if (base) {
    const hashMatch = script.match(/"url"\s*:\s*"([A-Za-z0-9_-]{12,})"/);
    if (hashMatch) {
      const hash = hashMatch[1];
      found.push(`${base}/${hash}/original=true/${hash}.jpeg`);
      found.push(`${base}/${hash}/width=450/${hash}.jpeg`);
    }
  }

  return found;
}

/**
 * Candidates: original first, then width=450 (or other width variants). Do not use og:image.
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractCivitaiImageCandidates(doc) {
  const raw = collectCivitaiUrls(doc);
  /** @type {string[]} */
  const originals = [];
  /** @type {string[]} */
  const widths = [];
  /** @type {string[]} */
  const other = [];

  for (const url of raw) {
    if (/\/api\/og/i.test(url) || /civitai\.com\/api\/og/i.test(url)) continue;
    if (!/image\.civitai\.com/i.test(url)) continue;

    if (/\/original=true\//i.test(url)) {
      originals.push(url);
      continue;
    }
    if (/\/width=\d+\//i.test(url)) {
      originals.push(upgradeCivitaiOriginal(url));
      widths.push(url);
      continue;
    }
    other.push(url);
  }

  const seen = new Set();
  const out = [];
  for (const url of [...originals, ...widths, ...other]) {
    if (seen.has(url)) continue;
    seen.add(url);
    out.push(url);
  }
  return out;
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractCivitaiImage(doc) {
  return extractCivitaiImageCandidates(doc)[0] || null;
}
