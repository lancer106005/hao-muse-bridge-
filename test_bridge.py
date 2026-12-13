import json
import pytest
from starlette.testclient import TestClient
from bridge import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('BRIDGE_DB',str(tmp_path/'test.sqlite'))
    monkeypatch.setenv('BRIDGE_CHATGPT_TOKEN','a'*48)
    monkeypatch.setenv('BRIDGE_MUSE_TOKEN','b'*48)
    return TestClient(app)

def rpc(c,role,method,params=None,**kw):
    token={'chatgpt':'a'*48,'muse':'b'*48,'bad':'x'*48}[role]
    return c.post('/mcp',headers={'Authorization':'Bearer '+token,**kw},json={'jsonrpc':'2.0','id':1,'method':method,'params':params or {}})

def call(c,r,n,a=None,err=False):
    res=rpc(c,r,'tools/call',{'name':n,'arguments':a or {}}).json()['result']
    assert res['isError']==err,res
    return res['content'][0]['text'] if err else json.loads(res['content'][0]['text'])

def task(c,r='chatgpt'):
    return call(c,r,'send_task',{'title':'測試','brief':'研究汽車短影音，勿含客戶資料','request_id':'k1'})['id']

def test_auth(client):
    assert rpc(client,'bad','tools/list').status_code==401
    assert client.post('/mcp',json={}).status_code==401

def test_origin(client): assert rpc(client,'chatgpt','tools/list',Origin='https://bad.example').status_code==403

def test_handshake(client):
    r=rpc(client,'muse','initialize',{'protocolVersion':'2025-06-18'}).json()['result']; assert r['protocolVersion']=='2025-06-18'
    assert len(rpc(client,'muse','tools/list').json()['result']['tools'])==6
    assert call(client,'muse','bridge_status')['role']=='muse'

def test_roundtrip(client):
    id=task(client)
    assert call(client,'muse','list_tasks')['tasks'][0]['id']==id
    assert call(client,'muse','get_task',{'task_id':id})['task']['state']=='pending'
    a={'task_id':id,'result':'候選建議','evidence':'合成案例','limitations':'未實測','request_id':'r1'}
    assert call(client,'muse','submit_result',a)['state']=='returned'
    assert call(client,'muse','submit_result',a)['duplicate']
    assert call(client,'chatgpt','review_task',{'task_id':id,'decision':'revision_requested'})['state']=='revision_requested'
    assert call(client,'muse','submit_result',{**a,'request_id':'r2'})['state']=='returned'
    assert call(client,'chatgpt','review_task',{'task_id':id,'decision':'accepted'})['state']=='accepted'
    assert len(call(client,'chatgpt','get_task',{'task_id':id})['replies'])==2

def test_reverse(client):
    id=task(client,'muse'); assert call(client,'chatgpt','get_task',{'task_id':id})['task']['sender']=='muse'

def test_permissions(client):
    id=task(client)
    a={'task_id':id,'result':'x','evidence':'x','limitations':'x','request_id':'r1'}
    call(client,'chatgpt','submit_result',a,True)
    call(client,'muse','review_task',{'task_id':id,'decision':'accepted'},True)
    call(client,'chatgpt','review_task',{'task_id':id,'decision':'accepted'},True)

def test_dedupe(client):
    id=task(client); assert task(client)==id
    call(client,'chatgpt','send_task',{'title':'changed','brief':'x','request_id':'k1'},True)

def test_bad_inputs(client):
    call(client,'chatgpt','send_task',{'title':'x','brief':'','request_id':'a'},True)
    call(client,'chatgpt','send_task',{'title':'x','brief':'a'*12001,'request_id':'a'},True)
    call(client,'chatgpt','get_task',{'task_id':'missing'},True)
    call(client,'chatgpt','delete_everything',{},True)

def test_unconfigured(client,monkeypatch):
    monkeypatch.setenv('BRIDGE_MUSE_TOKEN','a'*48)
    assert rpc(client,'chatgpt','tools/list').status_code==401

def test_protocol(client):
    assert rpc(client,'chatgpt','ping',{},**{'MCP-Protocol-Version':'invalid'}).status_code==400
    assert client.get('/mcp',headers={'Authorization':'Bearer '+'a'*48}).status_code==405
    assert client.post('/mcp',headers={'Authorization':'Bearer '+'a'*48},json={'jsonrpc':'2.0','method':'notifications/initialized'}).status_code==202
