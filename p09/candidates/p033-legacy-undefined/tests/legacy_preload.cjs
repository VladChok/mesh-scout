'use strict';
// Run the accepted synthetic operative regressions with the new product module.
// No added consent fields, owner-authority replacement or primary access.
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const fresh=require.resolve(path.join(root,'extension/review-retirement.js'));
const original=require.resolve(path.join(root,'../p033-completion/integration/extension/review-retirement.js'));
require(fresh);
require.cache[original]=require.cache[fresh];
