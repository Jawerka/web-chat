import { extractRedditImage } from "./reddit.js";
import { extractCivitaiImageCandidates } from "./civitai.js";

export { extractRedditImage };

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
 * @param {string} url
 * @returns {boolean}
 */
export function isVideoUrl(url) {
  if (!url || typeof url !== "string") return false;
  try {
    const path = new URL(url, "https://example.invalid").pathname.toLowerCase();
    return /\.(mp4|webm|mkv|mov|m4v|avi)$/i.test(path);
  } catch {
    return /\.(mp4|webm|mkv|mov|m4v|avi)(\?|#|$)/i.test(url);
  }
}

/**
 * @param {string} url
 * @returns {boolean}
 */
export function isLowResUrl(url) {
  if (!url || typeof url !== "string") return false;
  if (/\/(?:preview|sample|thumb(?:nail)?s?)[\/_]/i.test(url)) return true;
  try {
    const name = new URL(url, "https://example.invalid").pathname.split("/").pop() || "";
    return /^sample_/i.test(name);
  } catch {
    return /(?:^|[\/_])sample_/i.test(url);
  }
}

/**
 * Dedupe while preserving order; drop videos and empties.
 * @param {Array<string | null | undefined>} candidates
 * @returns {string[]}
 */
export function uniqueImageUrls(candidates) {
  const seen = new Set();
  const out = [];
  for (const value of candidates) {
    if (typeof value !== "string" || !value || isVideoUrl(value)) continue;
    if (seen.has(value)) continue;
    seen.add(value);
    out.push(value);
  }
  return out;
}

/**
 * Prefer non-low-res URLs, preserving relative order within each group.
 * @param {Array<string | null | undefined>} candidates
 * @returns {string[]}
 */
function orderByQuality(candidates) {
  const valid = uniqueImageUrls(candidates);
  const full = valid.filter((url) => !isLowResUrl(url));
  const low = valid.filter((url) => isLowResUrl(url));
  return [...full, ...low];
}

/**
 * Static preview candidates shared across sites (video posts often lack #image).
 * @param {Document} doc
 * @returns {Array<string | null>}
 */
function previewFallbacks(doc) {
  const gelcomPoster = doc
    .querySelector("video#gelcomVideoPlayer")
    ?.getAttribute("poster");
  const anyPoster = doc.querySelector("video[poster]")?.getAttribute("poster");
  const og = doc.querySelector('meta[property="og:image"]')?.getAttribute("content");
  const imageSrc = doc.querySelector('link[rel="image_src"]')?.getAttribute("href");
  const twitter = doc
    .querySelector('meta[name="twitter:image"], meta[property="twitter:image"]')
    ?.getAttribute("content");

  return [
    toAbsoluteUrl(doc, gelcomPoster),
    toAbsoluteUrl(doc, anyPoster),
    toAbsoluteUrl(doc, og),
    toAbsoluteUrl(doc, imageSrc),
    toAbsoluteUrl(doc, twitter),
  ];
}

/**
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractE621ImageCandidates(doc) {
  const og = doc.querySelector('meta[property="og:image"]')?.getAttribute("content");
  const download = doc.querySelector("a.ptbr-etc-download")?.getAttribute("href");
  const img = doc.querySelector("#image")?.getAttribute("src");

  return orderByQuality([
    toAbsoluteUrl(doc, og),
    toAbsoluteUrl(doc, download),
    toAbsoluteUrl(doc, img),
    ...previewFallbacks(doc),
  ]);
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractE621Image(doc) {
  return extractE621ImageCandidates(doc)[0] || null;
}

/**
 * Full og:image first, then sample #image, then posters.
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractRule34ImageCandidates(doc) {
  const og = doc.querySelector('meta[property="og:image"]')?.getAttribute("content");
  const img = doc.querySelector("#image")?.getAttribute("src");
  return uniqueImageUrls([
    toAbsoluteUrl(doc, og),
    toAbsoluteUrl(doc, img),
    ...previewFallbacks(doc),
  ]);
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractRule34Image(doc) {
  return extractRule34ImageCandidates(doc)[0] || null;
}

/**
 * Upgrade derpibooru/tantabus medium CDN URLs to large (bounded size).
 * @param {string} url
 * @returns {string}
 */
export function upgradeDerpiSize(url) {
  if (/\/medium\./i.test(url)) {
    return url.replace(/\/medium\./i, "/large.");
  }
  return url;
}

/**
 * True for derpicdn / tantabuscdn (or CDN-style /img/YYYY/ paths).
 * Saved page refs often rewrite #image-display to a local file.
 * @param {string} url
 * @returns {boolean}
 */
function isDerpiCdnUrl(url) {
  try {
    const host = new URL(url).hostname;
    if (/derpicdn\.net$|tantabuscdn\.net$/i.test(host)) return true;
  } catch {
    // ignore
  }
  return /\/img\/\d{4}\/\d+\//i.test(url);
}

/**
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractDerpibooruImageCandidates(doc) {
  let src =
    doc.querySelector("#image-display")?.getAttribute("src") ||
    doc.querySelector("picture img")?.getAttribute("src");

  let url = src ? toAbsoluteUrl(doc, src) : null;
  if (url && isVideoUrl(url)) {
    url = null;
  }
  if (url) {
    url = upgradeDerpiSize(url);
  }

  const og = toAbsoluteUrl(
    doc,
    doc.querySelector('meta[property="og:image"]')?.getAttribute("content")
  );
  const ogUrl = og && !isVideoUrl(og) ? upgradeDerpiSize(og) : null;

  /** @type {string[]} */
  const primary = [];
  /** @type {string[]} */
  const secondary = [];

  for (const candidate of [url, ogUrl, ...previewFallbacks(doc)]) {
    if (!candidate || isVideoUrl(candidate)) continue;
    const upgraded = upgradeDerpiSize(candidate);
    if (isDerpiCdnUrl(upgraded)) primary.push(upgraded);
    else secondary.push(upgraded);
  }

  // If we only have large, also offer medium as a bounded fallback candidate
  const withMediumFallback = [];
  for (const candidate of primary) {
    withMediumFallback.push(candidate);
    if (/\/large\./i.test(candidate)) {
      withMediumFallback.push(candidate.replace(/\/large\./i, "/medium."));
    }
  }

  return uniqueImageUrls([...withMediumFallback, ...secondary]);
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractDerpibooruImage(doc) {
  return extractDerpibooruImageCandidates(doc)[0] || null;
}

/**
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractGenericImageCandidates(doc) {
  const img =
    doc.querySelector("#image")?.getAttribute("src") ||
    doc.querySelector("picture img")?.getAttribute("src");
  return orderByQuality([toAbsoluteUrl(doc, img), ...previewFallbacks(doc)]);
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractGenericImage(doc) {
  return extractGenericImageCandidates(doc)[0] || null;
}

/**
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractRedditImageCandidates(doc) {
  const url = extractRedditImage(doc);
  return url ? [url] : [];
}

/** @type {{ match: RegExp, extract: (doc: Document) => string[] }[]} */
const SITE_IMAGE_EXTRACTORS = [
  { match: /(^|\.)e621\.net$|(^|\.)e926\.net$/, extract: extractE621ImageCandidates },
  { match: /(^|\.)rule34\.xxx$/, extract: extractRule34ImageCandidates },
  {
    match: /(^|\.)derpibooru\.org$|(^|\.)tantabus\.ai$/,
    extract: extractDerpibooruImageCandidates,
  },
  { match: /(^|\.)reddit\.com$/, extract: extractRedditImageCandidates },
  {
    match: /(^|\.)civitai\.(red|com)$/,
    extract: extractCivitaiImageCandidates,
  },
];

/**
 * Ordered image URL candidates for the current page (best first).
 * @param {Document} doc
 * @returns {string[]}
 */
export function extractImageCandidates(doc) {
  const host = doc.location?.hostname ?? "";

  for (const { match, extract } of SITE_IMAGE_EXTRACTORS) {
    if (match.test(host)) {
      const urls = extract(doc);
      if (urls.length > 0) return urls;
    }
  }

  return extractGenericImageCandidates(doc);
}

/**
 * @param {Document} doc
 * @returns {string | null}
 */
export function extractImageUrl(doc) {
  return extractImageCandidates(doc)[0] || null;
}
