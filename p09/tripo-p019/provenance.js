/* Inserted into the isolated Ripper copy, never into the shipped extension. */
const PROVENANCE_LIMIT = 250000;
const provenanceVersions = new WeakMap();
const provenanceEpochs = new WeakMap();
const FIXTURE_POSITION_SHADER = '#version 300 es\nin vec3 position;\nin vec2 uv;\nin vec3 normal;\nuniform mat4 modelMatrix;\nout vec2 texCoord;\nout vec3 shadeNormal;\nvoid main(){texCoord=uv;shadeNormal=normal;gl_Position=modelMatrix*vec4(position,1.0);}';

function noteProvenanceWrite(gl, target) {
	const buffer = boundBuffer(gl, target);
	if (buffer)
		provenanceVersions.set(buffer, (provenanceVersions.get(buffer) || 0) + 1);
}

function invalidateProvenanceContext(gl) {
	provenanceEpochs.set(gl, (provenanceEpochs.get(gl) || 0) + 1);
}

function observeSourceIndices(context, position, indexBuffer, indexType, indexOffset, unique,
		program, matrix, plainIndexed, animated, target) {
	const session = context.session;
	if (!context.webgl2 || !plainIndexed || !indexBuffer || animated || session.settings.weldVertices || session.settings.computeNormals ||
		unique.length > PROVENANCE_LIMIT - (session.observedIndexCount || 0))
		return null;
	session.observedIndexCount = (session.observedIndexCount || 0) + unique.length;
	const version = buffer => provenanceVersions.get(buffer) || 0;
	const layout = [position.offset, position.stride || position.size * COMPONENT_SIZE[position.type],
		position.size, position.type, position.normalized];
	const placement = matrix?.m ? [matrix.kind, ...matrix.m] : null;
	const scope = [context.index, provenanceEpochs.get(context.gl) || 0, target, context.vertexArrayId(),
		idOf(program), idOf(position.buffer), version(position.buffer), ...layout, idOf(indexBuffer),
		version(indexBuffer), indexType, placement];
	// Only the independent fixture has a known shader and a declared shared author part.
	const fixtureContract = linkedVertexSources.get(program) === FIXTURE_POSITION_SHADER && !!placement &&
		position.size === 3 && position.type === GL.FLOAT && !position.normalized;
	return { scope, indexOffset, fixtureContract, unique };
}

function exportSourceIndices(trace, count, flags, appendView) {
	if (!trace || flags.quantize || trace.unique.length !== count)
		return null;
	return { schema: 1, domain: trace.scope, indexOffset: trace.indexOffset, fixtureContract: trace.fixtureContract,
		indexView: appendView(trace.unique), count };
}
