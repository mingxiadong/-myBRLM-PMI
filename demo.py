"""只模拟业务数据流。上传内容是占位字节，不执行 OCC 或模型推理。"""
from pathlib import Path
from uuid import uuid4
from flask import Flask, request, jsonify

def create_app(db, bug):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 64 * 1024
    models = {}

    @app.post('/upload')
    def upload():
        item = request.files.get('file')
        if item is None:
            return jsonify(code='MISSING'), 400
        if Path(item.filename).suffix.lower() not in ('.step', '.stp'):
            return jsonify(code='EXTENSION'), 415
        raw = item.read()
        if not raw:
            return jsonify(code='EMPTY'), 400
        if not 16 <= len(raw) <= 1024:
            return jsonify(code='SIZE'), 413
        if not raw.startswith(b'ISO-10303-21;'):
            return jsonify(code='FORMAT'), 422
        # 教学数据：两个零件都带 Face 1，但标注不同。顺序故意与断言相反。
        mid = uuid4().hex
        faces = [(1, 'FASTENED', '0.040')] if item.filename == 'bore.stp' else [
            (8, 'FASTENED', '0.025'), (1, 'CYLINDRICAL', '0.015')]
        rows = [dict(model_id=mid, face_id=i, mate_type=m, tolerance_mm=t)
                for i, m, t in faces]
        db.insert(rows)
        models[mid] = rows
        return jsonify(code='CREATED', model_id=mid), 201

    @app.get('/result/<mid>')
    def query(mid):
        if mid not in models:
            return jsonify(code='NOT_FOUND'), 404
        rows = [dict(r) for r in models[mid]]
        if bug and len(rows) > 1:
            # 人工注入故障：接口成功，但把 Face 1 的结果归给了 Face 99。
            rows[1]['face_id'] = 99
        return jsonify(model_id=mid, annotations=rows)

    return app
