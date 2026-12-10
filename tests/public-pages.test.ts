import { readFileSync, readdirSync } from "node:fs";
import { describe, expect, it } from "vitest";
import pages from "../src/content/pages.json";
import navigation from "../src/content/navigation.json";
import site from "../src/content/site.json";

function values(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (Array.isArray(value)) return value.flatMap(values);
  if (value && typeof value === "object") return Object.values(value).flatMap(values);
  return [];
}

describe("public website contracts", () => {
  it("publishes substantive unique routes and complete navigation targets", () => {
    const routes = new Set(pages.map(page => `/${page.slug}/`));
    expect(routes.size).toBe(pages.length);
    expect(pages.length).toBeGreaterThanOrEqual(20);
    for (const page of pages) {
      expect(page.sections.length, page.slug).toBeGreaterThanOrEqual(3);
      expect(page.description.length, page.slug).toBeGreaterThan(50);
      expect(page.sections.every(section => section.body.length > 80), page.slug).toBe(true);
    }
    for (const { links } of navigation) {
      for (const [, href] of links) if (href.startsWith("/")) expect(routes.has(href), href).toBe(true);
    }
    for (const { href } of site.navigation) expect(routes.has(href), href).toBe(true);
  });
  it("uses professional public language and explicit operating boundaries", () => {
    expect(values([pages, site]).join(" ")).not.toMatch(/\b(?:demo|preview|prototype|synthetic|illustrative)\b/i);
    expect(pages.find(page => page.slug === "docs/api")?.sections[0].body).toContain("/api/v1");
    expect(pages.find(page => page.slug === "status")?.description).toContain("point-in-time");
    expect(pages.find(page => page.slug === "docs/scalability")?.sections[0].body).toContain("planning assumptions");
  });
  it("describes delivered capabilities in the homepage answers, not the browser-only release", () => {
    // Escaped in 0.4.0: the FAQ still said the site ran no code and approvals only changed tab state.
    const answers = site.faq.items.map(item => item.answer).join(" ");
    expect(answers).not.toMatch(/does not connect provider accounts|run code\.|browser-tab state|future backend|follows the (published engineering )?roadmap/i);
    expect(answers).toContain("approve the same exact version");
    expect(answers).toContain("isolated sandbox");
  });

  it("describes two-step sign-in as required for owners on the live service, not merely opt-in", () => {
    // Escaped in 0.4.0: owners must use two-step sign-in since 2026-12-10, but public copy still called it opt-in.
    const stale = /opt-in (TOTP )?two-step|optional two-step/i;
    const website = [...values(pages), ...values(site)].join(" ");
    expect(website).not.toMatch(stale);
    expect(website).toMatch(/two-step sign-in[^.]*required for workspace owners/i);
    const docs = ["README.md", ...readdirSync("docs").filter(name => name.endsWith(".md")).map(name => `docs/${name}`)];
    for (const file of docs) expect(readFileSync(file, "utf8"), file).not.toMatch(stale);
  });
});
