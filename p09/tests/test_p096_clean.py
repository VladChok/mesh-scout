import copy
import json
import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_clean_topology import seam_plan,metrics
from mesh_scout_clean_maya import slug
from mesh_scout_receiver import Receiver
import maya_convert


def cube():
    p=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]]
    sides=[[4,5,6,7],[1,0,3,2],[5,1,2,6],[0,4,7,3],[7,6,2,3],[0,1,5,4]]
    return [p[v][:] for f in sides for v in f],[[i*4+j for j in (0,1,2)] for i in range(6)]+[[i*4+j for j in (0,2,3)] for i in range(6)]


class CleanTopologyTest(unittest.TestCase):
    def test_six_shell_cube_welds_to_eight_positions_without_face_changes(self):
        points,faces=cube();original=copy.deepcopy((points,faces))
        mapping,report=seam_plan(points,faces)
        self.assertEqual(report['status'],'PASS')
        self.assertEqual(report['merges'],16)
        welded=[[mapping[v] for v in f] for f in faces]
        self.assertEqual(metrics(points,welded)['connected_components'],1)
        self.assertEqual(metrics(points,welded)['boundary_edges'],0)
        self.assertEqual(metrics(points,welded)['triangles'],12)
        self.assertEqual(len(set(mapping)),8)
        self.assertEqual((points,faces),original)

    def test_coincident_closed_components_are_not_globally_welded(self):
        p,f=cube();mapping,_=seam_plan(p,f)
        representatives=sorted(set(mapping));index={v:i for i,v in enumerate(representatives)}
        p=[p[v] for v in representatives];f=[[index[mapping[v]] for v in face] for face in f]
        p=p+p;f=f+[[v+8 for v in face] for face in f]
        result,report=seam_plan(p,f)
        self.assertEqual(report['merges'],0)
        self.assertEqual(metrics(p,[[result[v] for v in face] for face in f])['connected_components'],2)

    def test_overlapping_seamed_surfaces_hold_without_partial_remap(self):
        p,f=cube();p=p+p;f=f+[[v+24 for v in face] for face in f]
        result,report=seam_plan(p,f)
        self.assertIsNone(result);self.assertEqual(report['status'],'HOLD')
        self.assertIn('AMBIGUOUS_BOUNDARY',report['reason'])

    def test_touching_open_parts_with_insufficient_provenance_hold(self):
        p=[[0,0,0],[1,0,0],[1,1,0],[0,1,0],[1,0,0],[2,0,0],[2,1,0],[1,1,0]]
        result,report=seam_plan(p,[[0,1,2,3],[4,5,6,7]])
        self.assertIsNone(result);self.assertIn('OPEN_BOUNDARY',report['reason'])

    def test_nonmanifold_degenerate_and_nonfinite_hold(self):
        for p,f in (([[0,0,0],[1,0,0],[0,1,0],[0,-1,0],[0,0,1]],[[0,1,2],[1,0,3],[0,1,4]]),
                    ([[0,0,0],[1,0,0],[2,0,0]],[[0,1,2]]),
                    ([[math.nan,0,0],[1,0,0],[0,1,0]],[[0,1,2]])):
            mapping,report=seam_plan(p,f)
            self.assertIsNone(mapping);self.assertEqual(report['status'],'HOLD')

    def test_isolated_triangle_is_noop_not_joined_by_position(self):
        mapping,report=seam_plan([[0,0,0],[1,0,0],[0,1,0]],[[0,1,2]])
        self.assertEqual(mapping,[0,1,2]);self.assertEqual(report['merges'],0)

    def test_size_guard_runs_before_edge_allocation(self):
        with patch('mesh_scout_clean_topology.MAX_VERTICES',2):
            mapping,report=seam_plan([[0,0,0],[1,0,0],[0,1,0]],[[0,1,2]])
        self.assertIsNone(mapping);self.assertIn('SIZE_LIMIT',report['reason'])

    def test_untrusted_labels_are_only_sanitized_names(self):
        for text in ('Ткань 漢字:01','a; python("bad");','123','../../scene.fbx','A'*500):
            self.assertRegex(slug(text),r'^[A-Za-z][A-Za-z0-9_]{0,53}$')
            self.assertEqual(slug(text),slug(text))

    def test_clean_cli_option_is_explicit_and_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/'owned.glb';src.write_bytes(b'owned')
            self.assertTrue(maya_convert.options(['x','--',str(src),str(Path(folder)/'out'),'--clean-maya'])[0].samefile(src))
            with self.assertRaises(ValueError):
                maya_convert.options(['x','--',str(src),folder,'--clean-maya','--clean-maya'])

    def test_modern_mix_walk_requires_one_unique_encoded_image(self):
        output,a,b=object(),object(),object();img=object()
        tex=SimpleNamespace(name='T',type='TEX_IMAGE',image=img)
        mix=SimpleNamespace(name='Mix',type='MIX',inputs=[a,b])
        link=lambda n,s:SimpleNamespace(to_socket=s,from_node=n,from_socket=SimpleNamespace(name='Color'),is_valid=True)
        tree=SimpleNamespace(links=[link(mix,output),link(tex,a)])
        self.assertIs(maya_convert.upstream_image(tree,output)[0],img)
        tree.links.append(link(SimpleNamespace(name='Other',type='TEX_IMAGE',image=object()),b))
        self.assertIsNone(maya_convert.upstream_image(tree,output))

    def test_missing_source_uv_or_normals_cannot_claim_fidelity(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'owned.gltf'
            for attrs,expected in (({'POSITION':0},False),({'POSITION':0,'NORMAL':1},False),
                    ({'POSITION':0,'NORMAL':1,'TEXCOORD_0':2},True)):
                p.write_text(json.dumps({'meshes':[{'primitives':[{'attributes':attrs}]}]}))
                self.assertEqual(maya_convert.clean_source_attributes(p),expected)


class CleanReceiverOptionsTest(unittest.TestCase):
    def test_authenticated_metadata_default_and_optin_are_bounded(self):
        origin='chrome-extension://'+'a'*32
        with tempfile.TemporaryDirectory() as folder:
            rec=Receiver(origin,'b'*40,port=0,import_root=folder)
            try:
                def upload(meta):
                    jid=str(uuid.uuid4())
                    req=Request('http://127.0.0.1:'+str(rec.server.server_port)+'/v1/uploads/'+jid,
                        data=json.dumps({'kind':'glb','source_host':'owned',**meta}).encode(),
                        headers={'Origin':origin,'Authorization':'Bearer '+'b'*40,'Content-Type':'application/json'},method='POST')
                    with urlopen(req,timeout=3) as response:self.assertEqual(response.status,201)
                    return rec.uploads[jid]['import_options']
                self.assertEqual(upload({}),{})
                self.assertEqual(upload({'clean_maya':True,'asset_name':'Owned Asset'}),{'clean_maya':True,'asset_name':'Owned Asset'})
                for bad in ({'clean_maya':'yes'},{'clean_maya':1},{'asset_name':'x'*161}):
                    with self.assertRaises(HTTPError) as e:upload(bad)
                    self.assertEqual(e.exception.code,400)
            finally:rec.close()


if __name__=='__main__':unittest.main()
