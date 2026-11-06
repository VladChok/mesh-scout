'use strict';
// Apply existing composed operative regressions to the exact new product module.
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const fresh=require.resolve(path.join(root,'integration/extension/review-retirement.js'));
const original=require.resolve(path.join(root,'../p033-completion/integration/extension/review-retirement.js'));
require(fresh);
require.cache[original]=require.cache[fresh];
