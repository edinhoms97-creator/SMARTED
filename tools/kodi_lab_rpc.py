"""Small framed TCP JSON-RPC client used only by the disposable native lab."""
import codecs,itertools,json,socket,time
_IDS=itertools.count(1)

def request(method,params=None,host='127.0.0.1',port=19090,timeout=8):
    request_id=next(_IDS)
    message={'jsonrpc':'2.0','id':request_id,'method':method}
    if params is not None:message['params']=params
    decoder=json.JSONDecoder();utf8=codecs.getincrementaldecoder('utf-8')();buffer='';deadline=time.monotonic()+timeout
    try:
        with socket.create_connection((host,port),timeout=timeout) as connection:
            connection.sendall((json.dumps(message)+'\n').encode())
            while time.monotonic()<deadline:
                connection.settimeout(max(.1,deadline-time.monotonic()))
                chunk=connection.recv(65536)
                if not chunk:return {'transport_error':'EOF before matching JSON-RPC response','method':method}
                buffer+=utf8.decode(chunk)
                while buffer.strip():
                    buffer=buffer.lstrip()
                    try:response,end=decoder.raw_decode(buffer)
                    except ValueError:break
                    buffer=buffer[end:]
                    if isinstance(response,dict) and response.get('id')==request_id:return response
            return {'transport_error':'response deadline','method':method}
    except (OSError,UnicodeError) as error:return {'transport_error':type(error).__name__+': '+str(error),'method':method}
