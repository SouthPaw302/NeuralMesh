import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { randomUUID } from 'node:crypto';
export default async function handler(req,res) {
  if (req.method === 'GET' || req.method === 'DELETE') {
    res.setHeader('Allow','POST'); return res.status(405).end();
  }
  if (req.method !== 'POST') return res.status(405).end();
  if (req.headers.origin && req.headers.origin !== 'https://gemini.google.com') return res.status(403).end();
  if (!req.body || typeof req.body !== 'object' || Buffer.byteLength(JSON.stringify(req.body)) > 16000) return res.status(400).end();
  const server = new McpServer({name:'nexus-ab03-qualification',version:'0.1.0'});
  server.registerTool('nexus_probe',{
    title:'Nexus connectivity probe',
    description:'Return a uniquely generated synthetic test receipt. No personal data, messaging, database or write access.',
    inputSchema:{},annotations:{readOnlyHint:true,openWorldHint:false,destructiveHint:false}
  },async ()=>{
    const result={status:'NEXUS_AB03_OK',receipt:randomUUID(),timestamp:new Date().toISOString()};
    console.log('NEXUS_AB03_RECEIPT '+JSON.stringify(result));
    return {content:[{type:'text',text:JSON.stringify(result)}],structuredContent:result};
  });
  const transport=new StreamableHTTPServerTransport({sessionIdGenerator:undefined,enableJsonResponse:true});
  res.on('close',()=>{void transport.close();void server.close()});
  await server.connect(transport);
  await transport.handleRequest(req,res,req.body);
}
