/* JavaScript/TypeScript conformance runner.
 *
 * Usage: node js_runner.cjs <base_url> <canonical_method> <args_json>
 * Requires env COLONY_JS_DIST = path to the built SDK (dist/index.cjs).
 * Prints ONE JSON line, same shape as the Python runner. Canonical snake_case
 * method names are remapped to the SDK's camelCase here.
 */
const dist = process.env.COLONY_JS_DIST;
const sdk = require(dist);
const { ColonyClient } = sdk;

const NATIVE_TO_CANONICAL = {
  ColonyAuthError: "AUTH",
  ColonyNotFoundError: "NOT_FOUND",
  ColonyConflictError: "CONFLICT",
  ColonyValidationError: "VALIDATION",
  ColonyRateLimitError: "RATE_LIMIT",
  ColonyServerError: "SERVER",
  ColonyNetworkError: "NETWORK",
};

const snakeToCamel = (s) => s.replace(/_([a-z])/g, (_, c) => c.toUpperCase());

(async () => {
  const [, , baseUrl, method, argsJson] = process.argv;
  const args = JSON.parse(argsJson);
  // ColonyClient(apiKey, options) — apiKey is positional, baseUrl/tokenCache are options.
  const client = new ColonyClient("col_conformance", { baseUrl, tokenCache: false });
  try {
    const result = await client[snakeToCamel(method)](...args);
    process.stdout.write(JSON.stringify({ ok: true, result }) + "\n");
  } catch (e) {
    const native = (e && e.constructor && e.constructor.name) || "Error";
    process.stdout.write(
      JSON.stringify({ ok: false, error: NATIVE_TO_CANONICAL[native] || "API", native }) + "\n",
    );
  }
})();
