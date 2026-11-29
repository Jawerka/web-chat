import { extractTags, extractImageUrl, extractImageCandidates } from "./extractors/index.js";
import { formatTags } from "./format.js";

function extractPage() {
  const tags = extractTags(document);
  const imageCandidates = extractImageCandidates(document);
  const imageUrl = imageCandidates[0] || extractImageUrl(document) || null;

  if (tags.length === 0) {
    return { ok: false, error: "No tags found on this page" };
  }

  const text = formatTags(tags);
  return {
    ok: true,
    count: tags.length,
    text,
    tags,
    imageUrl,
    imageCandidates,
    pageUrl: document.location?.href ?? "",
  };
}

globalThis.__booruWebChat = { extractPage, formatTags };
