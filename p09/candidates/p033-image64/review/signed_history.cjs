'use strict';
// Exercise the previously accepted complete synthetic record/witness suites against the new modules.
// Fixture transports and IndexedDB are in-memory. Only module paths and historical manifest fixtures vary.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');

const root = path.resolve(__dirname, '..');
const work = path.dirname(root);
const oldMachine = '330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad';
const oldRetire = '8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f';
const previous = 'e641e15fa186e65830aff9798e8432820e71c528806d469a85e2692c7f1e0367';
const previousFile = path.resolve(root, 'baseline/recovery-machine-cohort.json');
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(previousFile)).digest('hex'), previous);

function replace(source, from, to) {
  assert.ok(source.includes(from), 'Fixture should contain ' + from);
  return source.split(from).join(to);
}

function runSuite(originalFile, source, label) {
  source = replace(source, "const test=require('node:test')",
    "const test=(name,fn)=>require('node:test')(" + JSON.stringify(label + ' ') + "+name,fn)");
  const fixture = new Module(originalFile, module);
  fixture.filename = originalFile;
  fixture.paths = Module._nodeModulePaths(path.dirname(originalFile));
  fixture._compile(source, originalFile);
}

function machine(pin) {
  const file = path.join(work, 'p033-completion/compat/test_generation_compat.cjs');
  const moduleFile = JSON.stringify(path.join(root, 'extension/recovery-machine.js'));
  let test = fs.readFileSync(file, 'utf8');
  test = replace(test, "require('./recovery-machine.js')", 'require(' + moduleFile + ')');
  test = replace(test, "path.join(__dirname,'recovery-machine.js')", moduleFile);
  if (pin === previous) {
    test = replace(test, oldMachine, previous);
    test = replace(test, "path.join(__dirname,'historical-cohort.fixture.json')", JSON.stringify(previousFile));
    test = replace(test, 'Object.keys(HISTORICAL.extensionFiles).length,9', 'Object.keys(HISTORICAL.extensionFiles).length,13');
  }
  runSuite(file, test, 'machine ' + pin.slice(0, 8));
}

function retirement(pin) {
  const file = path.join(work, 'p033-image16/review/test_active_cohort.cjs');
  const moduleFile = JSON.stringify(path.join(root, 'extension/review-retirement.js'));
  let test = fs.readFileSync(file, 'utf8');
  test = replace(test, "path.join(__dirname,'review-retirement.js')", moduleFile);
  if (pin === previous) {
    test = replace(test, oldRetire, previous);
    test = replace(test, "path.resolve(__dirname,'../../p033-legacy-undefined/extension/recovery-machine-cohort.json')", JSON.stringify(previousFile));
  }
  runSuite(file, test, 'retirement ' + pin.slice(0, 8));
}

machine(oldMachine);
machine(previous);
retirement(oldRetire);
retirement(previous);
