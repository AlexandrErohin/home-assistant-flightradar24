// Load Lovelace card scripts into a vm context (cards use top-level await import).
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const FRONTEND = path.join(
  __dirname,
  '../custom_components/flightradar24/frontend'
);

function readFrontend(name) {
  return fs.readFileSync(path.join(FRONTEND, name), 'utf8');
}

/**
 * Evaluate flightradar24-i18n.js into the context as globalThis.__fr24I18n.
 * Wrapped in an IIFE so names like `t` do not clash with the card's
 * `const { t, ... } = __fr24I18n` destructuring in the same vm scope.
 */
function loadI18n(context) {
  const body = readFrontend('flightradar24-i18n.js')
    .replace(/^export const /gm, 'const ')
    .replace(/^export function /gm, 'function ');
  const source =
    '(function () {\n' +
    body +
    '\nglobalThis.__fr24I18n = {' +
    ' CARD_STRINGS_EN, EMERGENCY_SQUAWK, t, formatSquawk,' +
    ' ensureCardTranslations, formatLocaleNumber, localizeCustomCard' +
    ' };\n' +
    '})();\n';
  vm.runInContext(source, context);
}

/**
 * Card sources start with `const __fr24I18n = await import(...)`.
 * Replace that with the stub already installed by loadI18n().
 */
function prepareCardSource(name) {
  const source = readFrontend(name);
  const rewritten = source.replace(
    /const __fr24I18n = await import\(\s*`\.\/flightradar24-i18n\.js\$\{new URL\(import\.meta\.url\)\.search\}`\s*\);?/,
    'const __fr24I18n = globalThis.__fr24I18n;'
  );
  if (rewritten === source) {
    throw new Error(`Could not rewrite top-level i18n import in ${name}`);
  }
  return rewritten;
}

function runCardScript(name, context) {
  loadI18n(context);
  vm.runInContext(prepareCardSource(name), context);
}

module.exports = { runCardScript, prepareCardSource, loadI18n };
