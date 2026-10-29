"""Authored QA asset, no downloaded images or production-model edits."""
from pathlib import Path
import json,shutil
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'demo/p06-pbr';folder.mkdir(exist_ok=True)
doc=json.loads((ROOT/'demo/v13/textured-triangle.gltf').read_text())
shutil.copyfile(ROOT/'demo/v13/mesh.bin',folder/'mesh.bin')
colors=[(160,90,40,190),(128,128,255,255),(255,160,40,255),(200,200,200,255),(20,70,160,255)]
names=['base','normal','metal-rough','ao','emissive']
for name,color in zip(names,colors):Image.new('RGBA',(8,8),color).save(folder/(name+'.png'))
doc['images']=[{'uri':name+'.png'} for name in names]
doc['textures']=[{'source':i} for i in range(5)]
doc['materials']=[{'name':'P06 PBR five maps','alphaMode':'BLEND','doubleSided':True,
 'pbrMetallicRoughness':{'baseColorTexture':{'index':0,'texCoord':1},'metallicRoughnessTexture':{'index':2}},
 'normalTexture':{'index':1},'occlusionTexture':{'index':3},'emissiveTexture':{'index':4},'emissiveFactor':[0.2,0.2,0.2]}]
for mesh in doc['meshes']:
 for primitive in mesh['primitives']:
  primitive['material']=0
  primitive['attributes']['TEXCOORD_1']=primitive['attributes']['TEXCOORD_0']
doc['nodes']=[{'name':'P06 Parent','children':[1,2],'translation':[2,3,4]},
 {'name':'P06 Child A','mesh':0,'scale':[2,1,1]},
 {'name':'P06 Child B','mesh':0,'translation':[0,2,0]}]
doc['scenes']=[{'nodes':[0]}];doc['scene']=0
(folder/'scene.gltf').write_text(json.dumps(doc,indent=2))
(ROOT/'demo/p06-extractor.html').write_text('<!doctype html><title>P06 Extractor</title><h1>P06 source-preserving imports</h1>'+''.join('<p><a href="'+u+'">'+u+'</a></p>' for u in ['/v13/textured-triangle.glb','/p06-pbr/scene.gltf','/orphan.bin']))
print('Authored PBR hierarchy/multiple-UV fixture ready')
