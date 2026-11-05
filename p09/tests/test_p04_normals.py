from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_clean_maya import failure_job, restore_uniform_normals
from mesh_scout_clean_topology import boundary_evidence

class Mesh:
    def __init__(self, ids, table):
        self.ids=ids
        self.table=table
        self.writes=[]
        self.numEdges=1
    def getNormalIds(self):return None,list(self.ids)
    def getNormals(self,space):return self.table
    def isEdgeSmooth(self,i):return True
    def isNormalLocked(self,i):return True
    def setVertexNormals(self,normals,vertices):
        self.writes.append((normals,vertices))
        for vertex,normal in zip(vertices,normals):
            for v,i in zip(self.vertices,self.ids):
                if v==vertex:self.table[i]=normal

class NormalTests(unittest.TestCase):
    api=SimpleNamespace(MSpace=SimpleNamespace(kObject=1),MVector=lambda *v:v)
    def test_witnesses_distinguish_unique_open_and_overlapping_edges(self):
        groups=[[(0,0,1)],[(1,1,2),(2,2,1)],[(3,0,1),(4,0,1)],[(i,0,1) for i in range(10)]]
        observed=boundary_evidence(groups,[0,1,2])
        self.assertEqual(observed['group_counts'],dict(unpaired=1,opposite=1,same_direction=1,multiple=1))
        self.assertEqual(observed['examples']['multiple']['incidence_count'],10)
        self.assertEqual(len(observed['examples']['multiple']['face_and_directed_vertices']),4)
    def test_no_write_for_good_table(self):
        m=Mesh([0],[(0,1,0)])
        restore_uniform_normals(m,self.api,[0],[(0,1,0)])
        self.assertFalse(m.writes)

    def test_missing_corner_and_unrecoverable_split_hold(self):
        m=Mesh([0,1],[(0,1,0),(0,1,0)])
        for normals in ([(0,0,1)],[(0,1,0),(0,0,1)]):
            with self.assertRaisesRegex(RuntimeError,'NORMALS'):
                restore_uniform_normals(m,self.api,[0,0],normals)
        self.assertFalse(m.writes)

    def test_only_uniform_vertices_touched_and_partition_protected(self):
        m=Mesh([0,1,2],[(1,0,0),(0,0,1),(1,0,0)])
        args=([0,0,1],[(1,0,0),(0,0,1),(0,1,0)])
        m.vertices=args[0]
        restore_uniform_normals(m,self.api,*args)
        self.assertEqual(m.writes,[([(0,1,0)],[1])])
        m.table[2]=(1,0,0)
        m.setVertexNormals=lambda n,v:m.ids.reverse()
        with self.assertRaisesRegex(RuntimeError,'NORMAL_PARTITION'):
            restore_uniform_normals(m,self.api,*args)

    def test_curved_locked_normal_passes_angle_but_reverts_on_binary_reopen(self):
        authored=(-.11403759568929672,-.17023161053657532,.9787832498550415)
        blended=(-.12498897314071655,-.1718706339597702,.9771583080291748)
        self.assertGreater(sum(a*b for a,b in zip(blended,authored)),.9999)
        m=Mesh([0,0],[blended])
        m.vertices=[0,0]
        restore_uniform_normals(m,self.api,m.vertices,[authored,authored])
        self.assertEqual(m.writes,[([authored],[0])])
        self.assertEqual(m.table,[authored])

    def test_native_write_that_does_not_restore_direction_is_held(self):
        m=Mesh([0],[(.001,.9999995,0)])
        m.setVertexNormals=lambda n,v:None
        with self.assertRaisesRegex(RuntimeError,'NORMALS'):
            restore_uniform_normals(m,self.api,[0],[(0,1,0)])

    def test_native_write_that_changes_locks_is_held(self):
        m=Mesh([0],[(.001,.9999995,0)])
        m.vertices=[0]
        m.isNormalLocked=lambda i:not m.writes
        with self.assertRaisesRegex(RuntimeError,'NORMAL_PARTITION'):
            restore_uniform_normals(m,self.api,[0],[(0,1,0)])

    def test_a_source_seam_cannot_be_collapsed_to_a_vertex_direction(self):
        authored=[(0,1,0),(0,0,1)]
        m=Mesh([0,1],[(.001,.9999995,0),(0,0,1)])
        with self.assertRaisesRegex(RuntimeError,'NORMALS'):
            restore_uniform_normals(m,self.api,[0,0],authored)
        self.assertFalse(m.writes)

    def test_receipt_detail_is_exact_allowlisted_token(self):
        for reason,detail in [('CLEAN_VERIFY_HOLD: NORMALS','NORMALS'),
                ('TOPOLOGY_WELD_HOLD: AMBIGUOUS_BOUNDARY_EDGE','AMBIGUOUS_BOUNDARY_EDGE'),
                ('CLEAN_VERIFY_HOLD: NORMALS /private',''),('other: NORMALS','')]:
            job=failure_job({},'CLEAN_ERROR',reason,{'status':'PASS'})
            self.assertEqual(job['clean_reason_detail'] or '',detail)
            self.assertNotIn('private',str(job))
