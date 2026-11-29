import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const root = new URL("../", import.meta.url);
const read = (path) => readFileSync(new URL(path, root), "utf8");

describe("web-chat integration defaults", () => {
  it("uses the current web-chat address when no saved override exists", () => {
    const background = read("src/background.js");
    const options = read("src/options.js");
    const manifest = JSON.parse(read("manifest.json"));
    expect(background).toContain('DEFAULT_WEB_CHAT_URL = "http://192.168.88.38:8090"');
    expect(options).toContain('DEFAULT_WEB_CHAT_URL = "http://192.168.88.38:8090"');
    expect(manifest.host_permissions).toContain("http://192.168.88.38:8090/*");
    expect(manifest.host_permissions).toContain("http://chat.reembow.home/*");
    expect(background).not.toContain("192.168.88.44");
  });

  it("keeps an existing stored URL as the user's override", () => {
    const background = read("src/background.js");
    const options = read("src/options.js");
    expect(background).toContain("webChatBaseUrl: DEFAULT_WEB_CHAT_URL");
    expect(background).toContain("normalizeBaseUrl(stored.webChatBaseUrl)");
    expect(options).toContain("urlInput.value = stored.webChatBaseUrl");
  });

  it("posts API from a web-chat tab instead of a cookieless SW fetch", () => {
    const background = read("src/background.js");
    expect(background).toContain("async function withAuthPath(baseUrl, viaTab)");
    expect(background).not.toContain("return direct();");
    expect(background).toContain("ensureWebChatTab(baseUrl)");
  });
});
