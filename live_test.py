"""仅显式执行 python -m pytest live_test.py 时使用。默认不被 tests/ 收集。"""
import csv
from datetime import datetime
import json
import os
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
import pytest
import requests
import yaml

root = Path(__file__).parent
cfg = yaml.safe_load((root / 'live.yaml').read_text(encoding='utf-8'))
files = sorted(p for p in (root/'samples').iterdir() if p.suffix.lower() in ('.step', '.stp') and p.is_file())
out = root / 'private_runs' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')

def pick(data, path):
    for part in path.split('.') if path else []:
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data

@pytest.fixture(scope='session')
def live_client():
    assert files, '请先在 samples/ 放置非敏感的真实 STEP 文件'
    dest = urlsplit(cfg['url'])
    assert dest.scheme == 'http' and dest.hostname in ('127.0.0.1', 'localhost'), '请通过本机端口转发访问'
    out.mkdir(parents=True, mode=0o700)
    print('本次输出目录', out)
    with requests.Session() as client:
        client.trust_env = False
        yield client

@pytest.mark.live
@pytest.mark.parametrize('path', files or [None], ids=[p.name for p in files] or ['no_sample'])
def test_analyze(live_client, path):
    verdict = 'FAIL'
    status = ''
    start = perf_counter()
    elapsed = None
    try:
        with path.open('rb') as stream:
            r = live_client.post(cfg['url'], files={cfg['field']: (path.name, stream)},
                                 data=cfg.get('form') or {}, timeout=(5, cfg['timeout']),
                                 allow_redirects=False)
        elapsed = perf_counter() - start
        status = r.status_code
        (out / (path.name + '.response')).write_bytes(r.content)
        assert status == cfg['status'], f'HTTP {status}，请检查私有目录的响应文件'
        data = r.json()
        assert isinstance(data, (dict, list)) and data, '返回的 JSON 为空或类型异常'
        if isinstance(data, dict):
            assert not data.get('error') and data.get('success') is not False
        expected = (cfg.get('expected') or {}).get(path.name)
        if expected is None:
            verdict = 'HTTP_JSON_ONLY'
            pytest.skip('已保存响应，仅检查 HTTP/JSON。按真实字段填写 live.yaml 后才做业务验证')
        rows = pick(data, cfg['rows_path'])
        assert isinstance(rows, list) and rows and expected
        actual = {}
        for row in rows:
            face = str(pick(row, cfg['face_key']))
            assert face not in actual, f'面 {face} 重复，若允许一面多标注需扩展键'
            actual[face] = str(pick(row, cfg['mate_key']))
        assert actual == {str(k): str(v) for k, v in expected.items()}
        verdict = 'FACE_AND_MATE_PASS'
    finally:
        report = out / 'results.csv'
        new = not report.exists()
        with report.open('a', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['sample', 'http', 'elapsed_s', 'verdict'])
            w.writerow([path.name, status, round(elapsed if elapsed is not None else perf_counter()-start, 4), verdict])
