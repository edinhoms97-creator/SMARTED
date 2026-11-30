#!/usr/bin/env python3
"""Transport/tool tests only. Not playback evidence."""
import json,socket,threading,unittest
from kodi_lab_rpc import request

class Tests(unittest.TestCase):
    def serve(self,reply):
        server=socket.socket();server.bind(('127.0.0.1',0));server.listen(1)
        port=server.getsockname()[1]
        def worker():
            try:
                with server.accept()[0] as c:
                    data=b''
                    while b'\n' not in data:data+=c.recv(4096)
                    reply(c,json.loads(data))
            finally:server.close()
        t=threading.Thread(target=worker);t.start();return port,t
    def test_exact_execute_params_and_matching_id_after_notification(self):
        def reply(c,r):
            self.assertEqual(r['params'],{'addonid':'script.smartedtv.vastlab','params':[],'wait':False})
            c.sendall((json.dumps({'jsonrpc':'2.0','method':'Player.OnStop','params':{}})+json.dumps({'jsonrpc':'2.0','id':r['id'],'result':'OK'})).encode())
        port,t=self.serve(reply)
        self.assertEqual(request('Addons.ExecuteAddon',{'addonid':'script.smartedtv.vastlab','params':[],'wait':False},port=port)['result'],'OK');t.join(2)
    def test_eof_is_bounded_and_not_success(self):
        port,t=self.serve(lambda c,r:None)
        self.assertIn('EOF',request('JSONRPC.Ping',port=port,timeout=1)['transport_error']);t.join(2)
    def test_schema_error_preserved_no_ack_fabricated(self):
        port,t=self.serve(lambda c,r:c.sendall(json.dumps({'jsonrpc':'2.0','id':r['id'],'error':{'code':-32602,'message':'Invalid params.'}}).encode()))
        r=request('Addons.ExecuteAddon',{'addonid':'missing'},port=port);self.assertEqual(r['error']['code'],-32602);self.assertNotIn('result',r);t.join(2)
if __name__=='__main__':unittest.main()
