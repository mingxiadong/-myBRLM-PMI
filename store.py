"""演示数据库。仅使用课程创建的临时表，关闭连接自动释放。"""
import os
import sqlite3
from threading import Lock

class Store:
    def __init__(self, backend):
        self.lock = Lock()
        if backend == 'mysql':
            import pymysql
            self.conn = pymysql.connect(
                host=os.getenv('LAB_DB_HOST', '127.0.0.1'),
                port=int(os.getenv('LAB_DB_PORT', '3306')),
                user=os.environ['LAB_DB_USER'], password=os.environ['LAB_DB_PASSWORD'],
                database=os.environ['LAB_DB_NAME'], connect_timeout=5, autocommit=True)
            self.p = '%s'
        else:
            self.conn = sqlite3.connect(':memory:', check_same_thread=False)
            self.p = '?'
        self.conn.cursor().execute("""CREATE TEMPORARY TABLE lab_pmi (
            model_id VARCHAR(40), face_id INT, mate_type VARCHAR(40),
            tolerance_mm VARCHAR(32))""")

    def insert(self, rows):
        with self.lock:
            cur = self.conn.cursor()
            cur.executemany('INSERT INTO lab_pmi VALUES (' + ','.join([self.p]*4) + ')',
                            [(r['model_id'], r['face_id'], r['mate_type'], r['tolerance_mm'])
                             for r in rows])
            self.conn.commit()
            cur.close()

    def read(self, mid):
        # 查询该模型全部行，方便同时发现额外行和遗漏行。比对时再按复合键对齐。
        with self.lock:
            cur = self.conn.cursor()
            cur.execute('SELECT model_id, face_id, mate_type, tolerance_mm '
                        'FROM lab_pmi WHERE model_id=' + self.p, (mid,))
            names = [field[0] for field in cur.description]
            result = [dict(zip(names, r)) for r in cur.fetchall()]
            cur.close()
            return result

    def close(self):
        self.conn.close()
