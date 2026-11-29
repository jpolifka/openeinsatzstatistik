// Oberflächentests gegen die Demo (siehe docker-compose.e2e.yml)
module.exports = {
  testDir: ".",
  testMatch: "*.spec.js",
  outputDir: "results",
  retries: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.BASE_URL || "http://localhost:8113", screenshot: "only-on-failure", locale: "de-DE" },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
};
