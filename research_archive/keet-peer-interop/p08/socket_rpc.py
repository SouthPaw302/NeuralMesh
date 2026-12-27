"""Keet-cli documented daemon socket mode; intended for permitted Linux hosts."""
import json, socket, time, uuid

class SocketRPC:
    def __init__(self, path, timeout=25, connector=None):
        self.path = str(path)
        self.timeout = timeout
        self.connector = connector or self._connect

    @staticmethod
    def _connect(path, timeout):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(timeout)
            sock.connect(path)
            return sock
        except BaseException:
            sock.close()
            raise

    def __call__(self, cmd, args):
        if cmd not in ('current', 'send', 'messages'):
            raise ValueError('command denied')
        if not isinstance(args, dict):
            raise ValueError('arguments')
        rid = uuid.uuid4().hex
        request = (json.dumps({'id':rid,'cmd':cmd,'args':args}, separators=(',',':'))+'\n').encode()
        if len(request) > 8192:
            raise ValueError('frame limit')
        deadline = time.monotonic() + self.timeout
        with self.connector(self.path, self.timeout) as sock:
            sock.sendall(request)
            buf = b''
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError('outcome unknown')
                sock.settimeout(left)
                data = sock.recv(16384)
                if not data:
                    raise RuntimeError('daemon closed before receipt')
                buf += data
                if len(buf) > 262144: 
                    raise RuntimeError('reply frame limit')
                if b'\n' in buf:
                    line, tail = buf.split(b'\n', 1)
                    if tail.strip():
                        raise RuntimeError('multiple replies')
                    event = json.loads(line)
                    if not isinstance(event,dict) or event.get('id') != rid:
                        raise RuntimeError('unbound receipt')
                    if event.get('type') == 'error':
                        raise RuntimeError('daemon rejected command')
                    return event
