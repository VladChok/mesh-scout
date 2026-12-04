"""Run isolated Maya A/B proof experiments on staged scenes and authored references."""
import argparse
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tripo-p017')]
from weld_trial import absolute, read, run, write
from weld_routes import options


def run_trial(args):
    def configure(job, report):
        proof = job / 'test-capture-indices.json'
        indices = {}
        if args.route in ('AB-id', 'AC-id') and proof.is_file():
            value = read(proof)
            request = read(job / 'request.json')
            if value['source_sha256'] != request['source_sha256']:
                raise ValueError('WELD_SOURCE_INDEX_RECEIPT_MISMATCH')
            indices = value['parts']
        report.update(experiment=args.route, test_capture_index_map=bool(indices))
        return lambda name, state: options(args.route, state, indices.get(name))

    started = time.perf_counter()
    extra = {'control_builder': contact_control} if args.crease_control else {}
    run(args, configure=configure, capture_indices=True, **extra)
    write(args.output / 'timing.json', {'route': args.route, 'wall_seconds': time.perf_counter() - started,
                                        'fixtures': len(args.factors)})


def contact_control(maya):
    """Independent folded contact whose two rims share corner values and position."""
    cmds, om = maya.cmds, maya.om
    points = [(x, y, max(x, 0)) for start in (-2, 0) for y in range(6) for x in range(start, start + 3)]
    faces = [[a, a + 1, a + 4, a + 3] for start in (0, 18) for y in range(5) for x in range(2)
             for a in (start + 3 * y + x,)]
    parent = cmds.createNode('transform', name='TouchingAcrossCrease')
    fn = om.MFnMesh()
    shape = fn.create([om.MPoint(*point) for point in points], [4] * len(faces),
                      [v for face in faces for v in face], parent=om.MSelectionList().add(parent).getDependNode(0))
    path = om.MFnDagNode(shape).fullPathName()
    fn.setUVs(*zip(*[(x, y) for x, y, _ in points]))
    fn.assignUVs([4] * len(faces), [v for face in faces for v in face])
    fn.setFaceVertexNormals([om.MVector(0, 0, 1)] * (4 * len(faces)),
                            [i for i in range(len(faces)) for _ in range(4)], [v for face in faces for v in face])
    cmds.sets(path, edit=True, forceElement='initialShadingGroup')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=absolute)
    parser.add_argument('output', type=absolute)
    parser.add_argument('--route', choices=('A', 'B', 'AB', 'AB-id', 'AC-id'), default='A')
    parser.add_argument('--fbx', type=absolute)
    parser.add_argument('--sha256')
    parser.add_argument('--source', type=absolute)
    parser.add_argument('--crease-control', action='store_true')
    parser.add_argument('--factors', nargs='+', default=('uv', 'normal', 'material', 'draw', 'combined'))
    args = parser.parse_args()
    try:
        run_trial(args)
    finally:
        from maya import standalone
        standalone.uninitialize()
