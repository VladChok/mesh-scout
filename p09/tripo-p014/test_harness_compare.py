from copy import deepcopy
import unittest

from harness_compare import compare, pair_reports


def mesh(name):
    return {'path': name, 'part': name, 'vertices': 4, 'faces': 2, 'triangles': 2, 'face_sizes': {'3': 2},
            'border_edges': 4, 'active_uv': 'map1', 'uv_sets': {'map1': {
                'coordinates': 4, 'unmapped_faces': 0, 'nonfinite': 0}},
            'materials': [{'group': 'shapeSG', 'shaders': ['surface'], 'faces': 2}],
            'local_matrix': [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.],
            'world_axis_lengths': [1., 1., 1.], 'world_determinant': 1.,
            'issues': [{'code': 'NONMANIFOLD_EDGE', 'count': 1}]}


def report(*rows):
    return {'meshes': rows, 'mesh_instances': len(rows), 'triangles': sum(row['triangles'] for row in rows)}


class HarnessComparison(unittest.TestCase):
    def test_v1_counts_only_delivered_copy_and_keeps_known_issue(self):
        source = mesh('|import')
        repaired = deepcopy(source)
        quads = mesh('|quads')
        quads.update(faces=1, face_sizes={'4': 1}, world_determinant=1. + 1e-15)
        quads['materials'][0]['faces'] = 1
        inputs = {'import': report(source), 'repair': report(repaired), 'quads': report(repaired, quads)}
        _, final = pair_reports(inputs, {'|import': '|quads'})
        self.assertEqual(final['after']['triangles'], 2)
        self.assertEqual(final['existing_issues'], {'NONMANIFOLD_EDGE': 1})
        self.assertEqual(final['unexpected_changes'], [])
        with self.assertRaisesRegex(ValueError, 'PART_CORRESPONDENCE_HOLD'):
            pair_reports(inputs, {'|import': '|import'})

    def test_increased_defect_and_uv_loss_are_regressions(self):
        before = mesh('|source')
        after = deepcopy(before)
        after['issues'][0]['count'] = 3
        after['uv_sets']['map1']['unmapped_faces'] = 1
        row = compare(before, after, before['path'], 'repair')
        self.assertEqual(row['introduced_issues'], {'NONMANIFOLD_EDGE': 2})
        self.assertEqual(row['existing_issues'], {'NONMANIFOLD_EDGE': 1})
        self.assertEqual(row['unexpected_changes'], ['uv_sets'])


if __name__ == '__main__':
    unittest.main()
