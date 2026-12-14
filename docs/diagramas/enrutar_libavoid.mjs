// Traza líneas ortogonales con el enrutador del servidor MCP de draw.io (libavoid, el mismo núcleo del editor).
// Entrada JSON: {vertices:[{id,x,y,w,h}], edges:[{id,source,target}], opts:{...}}; salida: {id: [{x,y},...]}.
// Uso: node enrutar_libavoid.mjs entrada.json salida.json
import { readFileSync, writeFileSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';

const MCP = '/home/ruper/.npm-global/lib/node_modules/@drawio/mcp';
const { AvoidLib } = await import(join(MCP, 'vendor/libavoid/libavoid-node.mjs'));
await AvoidLib.load(join(MCP, 'vendor/libavoid/libavoid.wasm'));
const Avoid = AvoidLib.getInstance();
// Núcleo de enrutado: la copia que el MCP guarda en caché (o la incluida en el paquete).
try {
  (0, eval)(JSON.parse(readFileSync(join(homedir(), '.cache/drawio-mcp/libavoid-routing.json'), 'utf8')).src);
} catch {
  await import(join(MCP, 'vendor/libavoid/libavoid-routing.js'));
}
const input = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const edges = input.edges.map((e) => ({ ...e, sourceConstraint: null, targetConstraint: null }));
const vertices = input.vertices.map((v) => ({ ...v, frame: null }));
writeFileSync(process.argv[3], JSON.stringify(globalThis.AvoidRouting.computeRoutes(Avoid, vertices, edges, input.opts)));
