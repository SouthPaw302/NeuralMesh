// Stage 14's exact Beta(1,1) posterior mean, shared by both adaptive-path and mesh-edge code.
import assert from 'node:assert/strict';
export function posteriorReliability({wins,trials}){
 assert(Number.isInteger(trials)&&trials>=0&&Number.isInteger(wins)&&wins>=0&&wins<=trials);
 return (wins+1)/(trials+2);
}
