"""Generate a temporary instrumented copy of the existing WebGL parser."""
import argparse
from pathlib import Path


HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'payload/extension/vendor/webglripper/webglripper.js'


def stage(source, output):
    engine = source.read_text(encoding='utf-8')
    changes = {
        'const onDrawArrays =': (HERE / 'provenance.js').read_text(encoding='utf-8') + '\nconst onDrawArrays =',
        'session.onDraw(gl, a[0], 0, a[1], a[2], a[3]); };':
            'session.onDraw(gl, a[0], 0, a[1], a[2], a[3], a.length === 4); };',
        'hook(P2, \'copyBufferSubData\', (gl, a) => { if (session) session.invalidateBuffer(gl, a[1]); });':
            "hook(P2, 'copyBufferSubData', (gl, a) => { if (session) session.invalidateBuffer(gl, a[1]); });\n"
            "\t\thook(P2, 'beginTransformFeedback', invalidateProvenanceContext);\n"
            "\t\thook(P2, 'endTransformFeedback', invalidateProvenanceContext);\n"
            "\t\thook(P2, 'readPixels', invalidateProvenanceContext);",
        'onDraw(gl, mode, first, count, indexType, indexOffset) {':
            'onDraw(gl, mode, first, count, indexType, indexOffset, plainIndexed = false) {',
        'context.captureDraw(mode, first, count, indexType, indexOffset);':
            'context.captureDraw(mode, first, count, indexType, indexOffset, plainIndexed);',
        'captureDraw(mode, first, count, indexType, indexOffset) {':
            'captureDraw(mode, first, count, indexType, indexOffset, plainIndexed) {',
        'vertexCount: unique.length,\n\t\t\ttriangles: remapped,':
            'vertexCount: unique.length,\n\t\t\ttriangles: remapped,\n\t\t\tprovenance: '
            'observeSourceIndices(this, position, indexBuffer, indexType, indexOffset, unique, '
            'program, matrix, plainIndexed, info.animated || indices.length !== count || posed || '\
            '(this.webgl2 && g.getParameter(this.gl.TRANSFORM_FEEDBACK_ACTIVE)), target),',
        'if (mesh.material)\n\t\t\tprimitive.material = materialOf(mesh.material);':
            'const trace = exportSourceIndices(mesh.provenance, count, options, addView);\n'
            '\t\tif (trace) primitive.extras = {meshScoutLabProvenance:trace};\n'
            '\t\tif (mesh.material)\n\t\t\tprimitive.material = materialOf(mesh.material);',
        "hookMethod(P2, 'texStorage2D', (gl, a) => {":
            "for (const name of ['bufferData', 'bufferSubData'])\n"
            "\t\t\thookMethod(P2, name, (gl, a) => noteProvenanceWrite(gl, a[0]));\n"
            "\t\thookMethod(P2, 'copyBufferSubData', (gl, a) => noteProvenanceWrite(gl, a[1]));\n"
            "\t\thookMethod(P2, 'texStorage2D', (gl, a) => {",
    }
    for marker, replacement in changes.items():
        if engine.count(marker) != 1:
            raise ValueError(f'Ripper marker changed: {marker}')
        engine = engine.replace(marker, replacement, 1)
    with output.open('x', encoding='utf-8') as stream:
        stream.write(engine)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--engine', type=Path, default=ENGINE)
    args = parser.parse_args()
    stage(args.engine, args.output)
