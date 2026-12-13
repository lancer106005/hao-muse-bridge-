import os, hashlib, base64, secrets
os.environ.setdefault('BRIDGE_CHATGPT_TOKEN','c'*40)
os.environ.setdefault('BRIDGE_MUSE_TOKEN','m'*40)
os.environ['BRIDGE_OWNER_PASSPHRASE']='test-passphrase-123456'
os.environ['BRIDGE_DB']='/tmp/test-bridge-oauth.sqlite3'
if os.path.exists('/tmp/test-bridge-oauth.sqlite3'): os.remove('/tmp/test-bridge-oauth.sqlite3')
from starlette.testclient import TestClient
import bridge
client=TestClient(bridge.app, base_url='https://bridge.example.com', raise_server_exceptions=False)

def test_metadata():
    r=client.get('/.well-known/oauth-protected-resource'); assert r.status_code==200
    assert r.json()['resource']=='https://bridge.example.com/mcp'
    r=client.get('/.well-known/oauth-authorization-server'); assert r.status_code==200
    assert 'S256' in r.json()['code_challenge_methods_supported']

def _register():
    r=client.post('/oauth/register',json={'redirect_uris':['https://chatgpt.com/connector_platform_oauth_redirect'],'client_name':'ChatGPT'})
    assert r.status_code==201, r.text
    return r.json()['client_id']

def test_full_flow_and_refresh():
    cid=_register()
    verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    params={'client_id':cid,'redirect_uri':'https://chatgpt.com/connector_platform_oauth_redirect','response_type':'code','code_challenge':challenge,'code_challenge_method':'S256','state':'xyz','scope':'bridge offline_access','resource':'https://bridge.example.com/mcp'}
    r=client.get('/oauth/authorize',params=params); assert r.status_code==200 and '通行碼' in r.text
    r=client.post('/oauth/authorize',data={**params,'passphrase':'wrong'},follow_redirects=False)
    assert r.status_code==200 and '錯誤' in r.text
    r=client.post('/oauth/authorize',data={**params,'passphrase':'test-passphrase-123456'},follow_redirects=False)
    assert r.status_code==302, r.text
    loc=r.headers['location']; assert 'state=xyz' in loc
    code=loc.split('code=')[1].split('&')[0]
    r=client.post('/oauth/token',data={'grant_type':'authorization_code','code':code,'client_id':cid,'redirect_uri':params['redirect_uri'],'code_verifier':'bad-verifier'})
    assert r.status_code==400
    r=client.post('/oauth/token',data={'grant_type':'authorization_code','code':code,'client_id':cid,'redirect_uri':params['redirect_uri'],'code_verifier':verifier})
    assert r.status_code==200, r.text
    tok=r.json(); assert tok['token_type']=='Bearer' and tok['refresh_token']
    # code reuse rejected
    r=client.post('/oauth/token',data={'grant_type':'authorization_code','code':code,'client_id':cid,'redirect_uri':params['redirect_uri'],'code_verifier':verifier})
    assert r.status_code==400
    # mcp with oauth token
    r=client.post('/mcp',headers={'Authorization':'Bearer '+tok['access_token'],'Content-Type':'application/json'},
        json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'bridge_status','arguments':{}}})
    assert r.status_code==200 and 'chatgpt' in r.text
    # refresh rotation
    r=client.post('/oauth/token',data={'grant_type':'refresh_token','refresh_token':tok['refresh_token'],'client_id':cid})
    assert r.status_code==200 and r.json()['access_token']!=tok['access_token']
    r=client.post('/oauth/token',data={'grant_type':'refresh_token','refresh_token':tok['refresh_token'],'client_id':cid})
    assert r.status_code==400

def test_unauthorized_challenge():
    r=client.post('/mcp',headers={'Content-Type':'application/json'},json={'jsonrpc':'2.0','id':1,'method':'ping'})
    assert r.status_code==401 and 'oauth-protected-resource' in r.headers.get('www-authenticate','')
