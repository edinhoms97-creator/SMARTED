#!/usr/bin/env python3
"""Exercise real TCP framing, including a UTF-8 character split across reads."""
import json
import socket
import threading
import unittest
from unittest.mock import patch
from kodi_lab_rpc import request


class FramingTests(unittest.TestCase):
    def test_split_utf8_notifications_and_matching_id(self):
        client, server = socket.socketpair()
        first_read = threading.Event()
        errors = []

        class ObservedConnection:
            def __enter__(self): return self
            def __exit__(self, *args): client.close()
            def sendall(self, data): client.sendall(data)
            def settimeout(self, timeout): client.settimeout(timeout)
            def recv(self, size):
                data = client.recv(size)
                first_read.set()
                return data

        def respond():
            try:
                with server:
                    incoming = json.loads(server.recv(65536))
                    prefix = json.dumps({'jsonrpc':'2.0','method':'notification'})
                    reply = json.dumps({'jsonrpc':'2.0','id':incoming['id'],
                                        'result':{'label':'Séries, ação 日本語','large':'x'*150000}}, ensure_ascii=False).encode()
                    split = reply.index('é'.encode()) + 1
                    server.sendall(prefix.encode() + reply[:split])
                    if not first_read.wait(3): raise AssertionError('client did not read partial packet')
                    server.sendall(reply[split:])
            except Exception as error: errors.append(error)

        worker = threading.Thread(target=respond)
        worker.start()
        with patch('kodi_lab_rpc.socket.create_connection', return_value=ObservedConnection()):
            response = request('Files.GetDirectory', timeout=5)
        worker.join(6)
        self.assertFalse(worker.is_alive())
        self.assertFalse(errors)
        self.assertEqual(response['result']['label'], 'Séries, ação 日本語')
        self.assertEqual(len(response['result']['large']), 150000)

    def test_eof_is_not_success(self):
        client, server = socket.socketpair()
        def respond():
            with server:
                server.recv(65536)
                server.sendall(b'{"jsonrpc":"2.0",')
        worker = threading.Thread(target=respond)
        worker.start()
        with patch('kodi_lab_rpc.socket.create_connection', return_value=client):
            response = request('Files.GetDirectory', timeout=3)
        worker.join(4)
        self.assertIn('EOF', response['transport_error'])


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

