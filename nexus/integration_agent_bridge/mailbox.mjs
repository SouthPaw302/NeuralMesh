import { DatabaseSync } from 'node:sqlite';
import { createHash, randomUUID } from 'node:crypto';
export const peers = ['atlas','gemi','nexus'];
const hash = v => createHash('sha256').update(JSON.stringify(v)).digest('hex');
export class Mailbox {
  constructor(path) {
    this.db = new DatabaseSync(path);
    this.db.exec(`PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS message (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
        sender TEXT NOT NULL, recipient TEXT NOT NULL, nonce TEXT NOT NULL,
        body TEXT NOT NULL, digest TEXT NOT NULL, reply_to TEXT, sent_at TEXT NOT NULL,
        acknowledged_at TEXT, UNIQUE(sender,nonce));
      CREATE INDEX IF NOT EXISTS inbox_idx ON message(recipient,seq);`);
  }
  send(sender,{recipient,nonce,body,reply_to}) {
    if(!peers.includes(sender)||!peers.includes(recipient)||sender===recipient) throw Error('invalid peer');
    if(!/^[a-zA-Z0-9_-]{8,100}$/.test(nonce)||typeof body!=='string'||!body.trim()||Buffer.byteLength(body)>8192) throw Error('invalid message');
    if(reply_to) {
      const parent=this.db.prepare('SELECT * FROM message WHERE id=? AND sender=? AND recipient=?').get(reply_to,recipient,sender);
      if(!parent)throw Error('invalid reply lineage');
    }
    const digest=hash([sender,recipient,nonce,body,reply_to??null]);
    this.db.prepare('INSERT INTO message(id,sender,recipient,nonce,body,digest,reply_to,sent_at) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(sender,nonce) DO NOTHING').run(randomUUID(),sender,recipient,nonce,body,digest,reply_to??null,new Date().toISOString());
    const row=this.db.prepare('SELECT * FROM message WHERE sender=? AND nonce=?').get(sender,nonce);
    if(row.digest!==digest)throw Error('idempotency conflict');
    return this.receipt(sender,row.id);
  }
  inbox(recipient,{after=0,limit=20}={}) {
    if(!peers.includes(recipient)||!Number.isSafeInteger(after)||after<0||!Number.isInteger(limit)||limit<1||limit>50)throw Error('invalid cursor');
    const rows=this.db.prepare('SELECT * FROM message WHERE recipient=? AND seq>? ORDER BY seq LIMIT ?').all(recipient,after,limit);
    // Treat body as untrusted message content; it is not a tool or command.
    return {messages:rows.map(({nonce,...r})=>r),next_cursor:rows.at(-1)?.seq??after};
  }
  acknowledge(recipient,id) {
    const row=this.db.prepare('SELECT id FROM message WHERE recipient=? AND id=?').get(recipient,id);
    if(!row)throw Error('not found');
    this.db.prepare('UPDATE message SET acknowledged_at=COALESCE(acknowledged_at,?) WHERE id=? AND recipient=?').run(new Date().toISOString(),id,recipient);
    return this.receipt(recipient,id);
  }
  receipt(actor,id) {
    const row=this.db.prepare('SELECT id,seq,sender,recipient,digest,reply_to,sent_at,acknowledged_at FROM message WHERE id=? AND (sender=? OR recipient=?)').get(id,actor,actor);
    if(!row)throw Error('not found');
    return {...row,state:row.acknowledged_at?'acknowledged':'stored'};
  }
  close(){this.db.close();}
}
