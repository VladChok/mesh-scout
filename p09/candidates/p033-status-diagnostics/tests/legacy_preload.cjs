'use strict';
// Reuse accepted synthetic legacy tests, substituting ONLY the new retirement module.
// The composed tests retain actual core/machine/ownerAuthority; no primary data or HTTP.
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const fresh=require.resolve(path.join(root,'extension/review-retirement.js'));
const original=require.resolve(path.join(root,'../p033-completion/integration/extension/review-retirement.js'));
require(fresh);
require.cache[original]=require.cache[fresh];
