import {auth} from '../lib/protocol.mjs';
import {isRoutingRequest,routingRequest} from '../lib/deterministic-router.mjs';
import {verifiedRequest,runSyntheticGateCheck} from '../lib/evidence-ledger-gate.mjs';
export function handleEvidenceBody(body,res){
 if(body?.kind==='evidence_gate_selftest'){
  if(!body||Object.keys(body).length!==1)return res.status(400).json({error:'Invalid self-test request'});
  const result=runSyntheticGateCheck();return res.status(result.passed===result.total?200:500).json(result);
 }
 const result=verifiedRequest(body);return res.status(result.http).json(result.body);
}
export default function handler(req,res){
 res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
 const secret=process.env.NEURALMESH_ACCESS_TOKEN;if(!secret||secret.length<24)return res.status(503).json({error:'Owner access is not configured'});
 if(!auth(req.headers.authorization,secret))return res.status(401).json({error:'Access denied'});
 if(req.method!=='POST'){res.setHeader('Allow','POST');return res.status(405).json({error:'Method not allowed'});}
 let body;try{body=typeof req.body==='string'?JSON.parse(req.body):req.body;}catch{return res.status(400).json({error:'Invalid JSON'});}
 // This entry point is ALWAYS typed: stripped/mismatched envelopes never become chat.
 if(isRoutingRequest(body)){const routed=routingRequest(body);return res.status(routed.http).json(routed.body);}
 return handleEvidenceBody(body,res);
}
