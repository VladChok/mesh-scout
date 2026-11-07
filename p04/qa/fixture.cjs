'use strict';
// Owned fixture assembled before freezing its original bytes. No asset input.
const fs=require('node:fs'),path=require('node:path');
const repo=path.resolve(__dirname,'../..');
const {colors,...cube}=require(path.join(repo,'p09/tests/p096_fixtures.js')).cube('P04OwnedCube');
cube.texture=new Uint8Array(fs.readFileSync(path.join(repo,'demo/textures/albedo.png')));
const raw=require(path.join(repo,'p09/payload/extension/gpu-glb.js')).write([cube],{source:'owned-p04-fixture'}).arrayBuffer;
fs.writeFileSync(process.argv[2],Buffer.from(raw));
