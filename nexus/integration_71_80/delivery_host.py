"""Opt-in extension of the existing authenticated host."""
from delivery import Delivery, strict
from transport import FederationHost
from orchestrator import require
class DeliveryHost(FederationHost):
    operations=FederationHost.operations|{'delivery-enqueue','delivery-claim','delivery-release','delivery-receive','delivery-ack','delivery-status'}
    def __init__(self,*args,delivery_config,delivery_db,**kwargs):
        super().__init__(*args,**kwargs)
        require(all(g in self.policy['exchange'] for g in delivery_config['grants']),'delivery cannot expand host grants')
        self.delivery=Delivery(delivery_db,delivery_config,clock=self.clock)
    def _run(self,b):
        op,r,a=b['op'],b['repo'],b['args']
        if not op.startswith('delivery-'):return super()._run(b)
        d=self.delivery
        if op=='delivery-status':
            strict(a,['id']);return d.state(r,a['id'])
        require(b['role'] in ('specialist','swarm'),'delivery role denied')
        if op=='delivery-enqueue':
            strict(a,['envelope']);return {'id':d.enqueue(r,a['envelope'])}
        if op=='delivery-claim':
            strict(a,['id']);return d.claim(r,a['id'])
        if op=='delivery-release':
            strict(a,['id','lease']);d.release(r,a['id'],a['lease']);return {'released':True}
        if op=='delivery-receive':
            strict(a,['envelope']);require(r in self.signing,'no destination key')
            return d.receive(self.root,r,a['envelope'],self.signing[r][0])
        if op=='delivery-ack':
            strict(a,['id','ack']);return d.acknowledge(r,a['id'],a['ack'])
        raise ValueError('unknown operation')
