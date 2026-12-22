"""查看执行顺序：python -m pytest -s -v --setup-show tests/test_flow.py"""
from threading import Thread
import pytest
import requests
from werkzeug.serving import make_server
from demo import create_app
from store import Store

def pytest_addoption(parser):
    parser.addoption('--bug', action='store_true', help='练习服务故意改错 Face ID')
    parser.addoption('--db', choices=['sqlite', 'mysql'], default='sqlite')

@pytest.fixture(scope='session')
def db(pytestconfig):
    store = Store(pytestconfig.getoption('--db'))
    yield store
    store.close()

@pytest.fixture(scope='session')
def base_url(db, pytestconfig):
    app = create_app(db, pytestconfig.getoption('--bug'))
    server = make_server('127.0.0.1', 0, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print('【session】启动一次本地练习服务')
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
        print('【session】关闭练习服务')

@pytest.fixture
def client(base_url):
    print('【function】建立独立 HTTP 会话')
    with requests.Session() as session:
        session.trust_env = False
        yield session
    print('【function】关闭 HTTP 会话')

@pytest.fixture
def model_id(client, base_url):
    """一个用例上传一次，避免依赖上一条用例的执行顺序。"""
    payload = b'ISO-10303-21;' + b' ' * 60
    r = client.post(base_url + '/upload', files={'file': ('shaft.step', payload)}, timeout=5)
    assert r.status_code == 201, r.text[:400]
    return r.json()['model_id']
