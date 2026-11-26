import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";
import { describe, expect, it } from "vitest";
import {
  extractDerpibooru,
  extractE621,
  extractRule34,
  extractTags,
  extractImageUrl,
  extractImageCandidates,
  extractE621Image,
  extractRule34Image,
  extractRule34ImageCandidates,
  extractDerpibooruImage,
  extractCivitai,
  extractCivitaiImageCandidates,
  isVideoUrl,
  isLowResUrl,
} from "../src/extractors/index.js";
import { formatTags } from "../src/format.js";
import { upgradeCivitaiOriginal } from "../src/extractors/civitai.js";
import { upgradeDerpiSize } from "../src/extractors/images.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const refDir = join(__dirname, "fixtures");

/** @param {string} filename */
function refPath(filename) {
  return join(refDir, filename);
}

/** @param {string} filename @param {string} url */
function loadRefWithUrl(filename, url) {
  const html = readFileSync(refPath(filename), "utf8");
  const dom = new JSDOM(html, { url });
  return dom.window.document;
}


describe("e621 tags", () => {
  it("extracts tags from #tag-list", () => {
    const doc = loadRefWithUrl("#3227190 - e621.html", "https://e621.net/posts/3227190");
    const tags = extractE621(doc);
    expect(tags.length).toBeGreaterThan(10);
    expect(tags).toContain("solterv");
    expect(tags).toContain("anthro");
  });

  it("uses site-specific extractor via extractTags", () => {
    const doc = loadRefWithUrl("#3227190 - e621.html", "https://e621.net/posts/3227190");
    expect(extractTags(doc)).toContain("solterv");
  });
});

describe("e621 image", () => {
  it("prefers full og:image over sample #image", () => {
    const doc = loadRefWithUrl("#3227190 - e621.html", "https://e621.net/posts/3227190");
    const url = extractE621Image(doc);
    expect(url).toMatch(/^https:\/\/static1\.e621\.net\/data\/54\/24\//);
    expect(url).not.toMatch(/\/sample\//);
    expect(url).not.toMatch(/\/preview\//);
  });

  it("extractImageUrl resolves for e621 host", () => {
    const doc = loadRefWithUrl("#3227190 - e621.html", "https://e621.net/posts/3227190");
    expect(extractImageUrl(doc)).toBe(extractE621Image(doc));
  });
});

describe("isLowResUrl", () => {
  it("detects path and basename sample patterns", () => {
    expect(isLowResUrl("https://wimg.rule34.xxx//samples/1/sample_abc.jpg")).toBe(true);
    expect(isLowResUrl("https://wimg.rule34.xxx//images/1/sample_0584e05f.jpg")).toBe(true);
    expect(isLowResUrl("https://cdn.example/preview/x.jpg")).toBe(true);
    expect(isLowResUrl("https://cdn.example/thumbnails/x.jpg")).toBe(true);
    expect(isLowResUrl("https://wimg.rule34.xxx//images/1/full.png")).toBe(false);
  });
});

describe("rule34.xxx", () => {
  it("extracts tags from #tag-sidebar", () => {
    const doc = loadRefWithUrl(
      "Rule 34.html",
      "https://rule34.xxx/index.php?page=post&s=view&id=18785858"
    );
    const tags = extractRule34(doc);
    expect(tags.length).toBeGreaterThan(5);
    expect(tags).toEqual(expect.arrayContaining(["blush", "boobs", "bunny ears"]));
  });

  it("orders candidates og:image then #image", () => {
    const doc = loadRefWithUrl(
      "Rule 34.html",
      "https://rule34.xxx/index.php?page=post&s=view&id=18785858"
    );
    const candidates = extractRule34ImageCandidates(doc);
    expect(candidates.length).toBeGreaterThanOrEqual(2);
    expect(candidates[0]).toMatch(/\/images\/.*\.png/i);
    expect(candidates[0]).toMatch(/wimg\.rule34\.xxx/);
    expect(candidates.some((u) => /sample_/i.test(u))).toBe(true);
  });

  it("extracts #image src from post markup", () => {
    const imageDoc = new JSDOM(
      '<html><body><img id="image" src="https://wimg.rule34.xxx//images/5368/45e3f16f63afce1a5ede050602694226.jpeg?17935288" width="1171" height="1635"></body></html>',
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=17935288" }
    ).window.document;
    const url = extractRule34Image(imageDoc);
    expect(url).toMatch(/^https:\/\/wimg\.rule34\.xxx\//);
    expect(extractImageUrl(imageDoc)).toBe(url);
  });

  it("prefers og:image full over sample #image", () => {
    const doc = new JSDOM(
      `<html><head>
        <meta property="og:image" content="https://wimg.rule34.xxx//images/1/full.png?1">
      </head><body>
        <img id="image" src="https://wimg.rule34.xxx//samples/1/sample_abc.jpg">
      </body></html>`,
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=1" }
    ).window.document;
    const candidates = extractRule34ImageCandidates(doc);
    expect(candidates[0]).toBe("https://wimg.rule34.xxx//images/1/full.png?1");
    expect(candidates[1]).toMatch(/sample_/);
  });

  it("uses video poster when #image is missing", () => {
    const videoDoc = new JSDOM(
      `<html><body>
        <video id="gelcomVideoPlayer" poster="https://wimg.rule34.xxx//thumbnails/3924/thumbnail_abc.jpg"
          src="https://aws-mp4.rule34.xxx//images/3924/abc.mp4?1"></video>
      </body></html>`,
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=1" }
    ).window.document;
    expect(extractRule34Image(videoDoc)).toBe(
      "https://wimg.rule34.xxx//thumbnails/3924/thumbnail_abc.jpg"
    );
  });

  it("falls back to og:image for video posts", () => {
    const ogDoc = new JSDOM(
      `<html><head>
        <meta property="og:image" content="https://wimg.rule34.xxx//samples/3924/sample_abc.jpg">
      </head><body>
        <video src="https://aws-mp4.rule34.xxx//images/3924/abc.mp4"></video>
      </body></html>`,
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=2" }
    ).window.document;
    expect(extractRule34Image(ogDoc)).toBe(
      "https://wimg.rule34.xxx//samples/3924/sample_abc.jpg"
    );
  });

  it("returns null when only video src is present (no poster/og)", () => {
    const bareVideo = new JSDOM(
      `<html><body>
        <video src="https://aws-mp4.rule34.xxx//images/3924/abc.mp4?4447091"></video>
      </body></html>`,
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=3" }
    ).window.document;
    expect(extractRule34Image(bareVideo)).toBeNull();
    expect(extractImageUrl(bareVideo)).toBeNull();
  });

  it("ignores #image when it points at a video file", () => {
    const badImg = new JSDOM(
      '<html><body><img id="image" src="https://aws-mp4.rule34.xxx//images/3924/abc.mp4"></body></html>',
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=4" }
    ).window.document;
    expect(extractRule34Image(badImg)).toBeNull();
  });

  it("filters video og:image", () => {
    const doc = new JSDOM(
      `<html><head>
        <meta property="og:image" content="https://aws-mp4.rule34.xxx//images/1/clip.mp4">
      </head><body>
        <img id="image" src="https://wimg.rule34.xxx//samples/1/sample_x.jpg">
      </body></html>`,
      { url: "https://rule34.xxx/index.php?page=post&s=view&id=5" }
    ).window.document;
    expect(extractRule34Image(doc)).toMatch(/sample_x\.jpg/);
  });
});

describe("isVideoUrl", () => {
  it("detects common video extensions", () => {
    expect(isVideoUrl("https://cdn.example/a.mp4")).toBe(true);
    expect(isVideoUrl("https://cdn.example/a.webm?x=1")).toBe(true);
    expect(isVideoUrl("https://cdn.example/a.jpeg")).toBe(false);
  });
});

describe("derpibooru", () => {
  it("extracts tags from hidden input or tag-list", () => {
    const doc = loadRefWithUrl("derpibooru.html", "https://derpibooru.org/images/3898214");
    const tags = extractDerpibooru(doc);
    expect(tags.length).toBeGreaterThan(10);
    expect(tags.some((t) => /abstract background|anthro|artist:/i.test(t))).toBe(true);
  });

  it("ref candidates use /large. not /full.", () => {
    const doc = loadRefWithUrl("derpibooru.html", "https://derpibooru.org/images/3898214");
    const candidates = extractImageCandidates(doc);
    expect(candidates.length).toBeGreaterThan(0);
    expect(candidates[0]).toMatch(/\/large\./i);
    expect(candidates[0]).not.toMatch(/\/full\./i);
    expect(candidates[0]).toMatch(/derpicdn\.net/);
  });

  it("upgrades medium image URL to large when needed", () => {
    const docWithImage = new JSDOM(
      '<html><body><picture><img id="image-display" src="https://derpicdn.net/img/2026/6/28/3844783/medium.jpg"></picture></body></html>',
      { url: "https://derpibooru.org/images/3844783" }
    ).window.document;
    expect(extractDerpibooruImage(docWithImage)).toBe(
      "https://derpicdn.net/img/2026/6/28/3844783/large.jpg"
    );
  });

  it("does not change already-large URLs", () => {
    expect(upgradeDerpiSize("https://derpicdn.net/img/1/2/3/large.png")).toBe(
      "https://derpicdn.net/img/1/2/3/large.png"
    );
    expect(upgradeDerpiSize("https://derpicdn.net/img/1/2/3/full.png")).toBe(
      "https://derpicdn.net/img/1/2/3/full.png"
    );
  });

  it("uses site-specific extractor via extractTags", () => {
    const doc = loadRefWithUrl("derpibooru.html", "https://derpibooru.org/images/3898214");
    expect(extractTags(doc).length).toBeGreaterThan(5);
  });
});

describe("formatTags", () => {
  it("deduplicates and sorts", () => {
    expect(formatTags(["pony", "safe", "solo", "pony", "mlp"])).toBe("mlp, pony, safe, solo");
  });

  it("preserves a single civitai prompt block without reordering internals via split", () => {
    const block = "masterpiece, 1girl\nNegative prompt: lowres";
    expect(formatTags([block])).toBe(block);
  });
});

describe("tantabus.ai", () => {
  it("extracts tags from hidden input like derpibooru", () => {
    const doc = new JSDOM(
      '<html><body><input id="tags-form_old_tag_input" value="explicit, creator:eryth, pinkie pie"></body></html>',
      { url: "https://tantabus.ai/images/83727" }
    ).window.document;
    expect(extractTags(doc)).toEqual(["explicit", "creator:eryth", "pinkie pie"]);
  });

  it("upgrades medium image URL to large", () => {
    const doc = new JSDOM(
      '<html><body><picture><img id="image-display" src="https://tantabuscdn.net/img/2026/6/28/83727/medium.jpg" class="image-scaled"></picture></body></html>',
      { url: "https://tantabus.ai/images/83727" }
    ).window.document;
    expect(extractImageUrl(doc)).toBe(
      "https://tantabuscdn.net/img/2026/6/28/83727/large.jpg"
    );
  });

  it("ref keeps large CDN URL", () => {
    const doc = loadRefWithUrl("tantabus.ai.html", "https://tantabus.ai/images/92541");
    const candidates = extractImageCandidates(doc);
    expect(candidates[0]).toMatch(/tantabuscdn\.net.*\/large\./i);
    expect(candidates[0]).not.toMatch(/\/full\./i);
  });
});

describe("reddit.com", () => {
  it("extracts post title and subreddit as tags", () => {
    const doc = new JSDOM(
      `<html><body>
        <shreddit-post post-title="Intense anal [FM] (Bonifasko)" subreddit-prefixed-name="r/FurryPornSubreddit"></shreddit-post>
      </body></html>`,
      { url: "https://www.reddit.com/r/FurryPornSubreddit/comments/abc123/test/" }
    ).window.document;
    expect(extractTags(doc)).toEqual([
      "Intense anal [FM] (Bonifasko)",
      "r/FurryPornSubreddit",
    ]);
  });

  it("prefers largest #post-image srcset entry", () => {
    const doc = new JSDOM(
      `<html><body>
        <img id="post-image"
          src="https://cf.preview.redd.it/intense-anal-fm-bonifasko-v0-j356yhqyav9h1.jpeg?width=640&amp;crop=smart&amp;auto=webp&amp;s=8b7e5c4ae6f59ee3b4527a409f39c32f6043a9ab"
          srcset="https://cf.preview.redd.it/intense-anal-fm-bonifasko-v0-j356yhqyav9h1.jpeg?width=320&amp;crop=smart&amp;auto=webp&amp;s=fc42490674b77dafc0f7c5bfc22cf527b1645914 320w, https://cf.preview.redd.it/intense-anal-fm-bonifasko-v0-j356yhqyav9h1.jpeg?width=640&amp;crop=smart&amp;auto=webp&amp;s=8b7e5c4ae6f59ee3b4527a409f39c32f6043a9ab 640w, https://cf.preview.redd.it/intense-anal-fm-bonifasko-v0-j356yhqyav9h1.jpeg?auto=webp&amp;s=b4ce406912d0c582596224c57fee40700497d76e 980w">
      </body></html>`,
      { url: "https://www.reddit.com/r/FurryPornSubreddit/comments/abc123/test/" }
    ).window.document;
    expect(extractImageUrl(doc)).toBe(
      "https://cf.preview.redd.it/intense-anal-fm-bonifasko-v0-j356yhqyav9h1.jpeg?auto=webp&s=b4ce406912d0c582596224c57fee40700497d76e"
    );
  });

  it("prefers shreddit-post content-href for direct image links", () => {
    const doc = new JSDOM(
      `<html><body>
        <shreddit-post content-href="https://i.redd.it/abc123.jpeg"></shreddit-post>
        <img id="post-image" src="https://cf.preview.redd.it/preview.jpeg?width=640">
      </body></html>`,
      { url: "https://www.reddit.com/r/test/comments/abc123/test/" }
    ).window.document;
    expect(extractImageUrl(doc)).toBe("https://i.redd.it/abc123.jpeg");
  });

  it("Reddit-2 ref resolves i.redd.it via content-href", () => {
    const doc = loadRefWithUrl(
      "Reddit-2.html",
      "https://www.reddit.com/r/falloutequestria/comments/1whwsd2/how_mature_of_her/"
    );
    expect(extractImageUrl(doc)).toBe("https://i.redd.it/dwqt9xe0tvph1.jpeg");
  });
});

describe("civitai", () => {
  it("upgrades width= to original=true", () => {
    expect(
      upgradeCivitaiOriginal(
        "https://image.civitai.com/xG1nkqKTMzGDvpLrqFT7WA/7d87ee26-4b01-4e0e-b999-3f28dff1e926/width=450/7d87ee26-4b01-4e0e-b999-3f28dff1e926.jpeg"
      )
    ).toBe(
      "https://image.civitai.com/xG1nkqKTMzGDvpLrqFT7WA/7d87ee26-4b01-4e0e-b999-3f28dff1e926/original=true/7d87ee26-4b01-4e0e-b999-3f28dff1e926.jpeg"
    );
  });

  it("extracts prompt + negative from __NEXT_DATA__", () => {
    const doc = loadRefWithUrl("civitai.red.html", "https://civitai.red/images/106846793");
    const tags = extractCivitai(doc);
    expect(tags).toHaveLength(1);
    expect(tags[0]).toMatch(/masterpiece/i);
    expect(tags[0]).toMatch(/\nNegative prompt:/);
    expect(tags[0]).toMatch(/lowres|worst quality/i);
    const formatted = formatTags(tags);
    expect(formatted).toBe(tags[0]);
  });

  it("image candidates prefer original=true and skip api/og", () => {
    const doc = loadRefWithUrl("civitai.red.html", "https://civitai.red/images/106846793");
    const candidates = extractCivitaiImageCandidates(doc);
    expect(candidates.length).toBeGreaterThan(0);
    expect(candidates[0]).toMatch(/image\.civitai\.com/);
    expect(candidates[0]).toMatch(/\/original=true\//);
    expect(candidates.every((u) => !/\/api\/og/i.test(u))).toBe(true);
    expect(candidates.some((u) => /\/width=450\//.test(u))).toBe(true);
  });

  it("extractTags routes civitai host", () => {
    const doc = loadRefWithUrl("civitai.red.html", "https://civitai.com/images/106846793");
    const tags = extractTags(doc);
    expect(tags[0]).toMatch(/Negative prompt:/);
  });
});
