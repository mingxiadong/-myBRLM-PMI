# CAD 项目接口测试





## 1. 动手写夹具

先运行 python -m pytest -vs --setup-show tests/test_first.py。找到输出里的 SETUP、上传返回值、查询结果和 TEARDOWN。打开 conftest.py，按依赖关系读 db、base_url、client、model_id。

练习：在项目根目录新建 practice.py，自己敲下面的代码。文件显式运行，不干扰默认的 18 条用例。

    import pytest

    @pytest.fixture
    def part():
        print("准备零件")
        yield ("workpiece.step", b"ISO-10303-21;" + b" " * 40)
        print("用例结束")

    def test_my_upload(part, client, base_url):
        r = client.post(base_url + "/upload", files={"file": part}, timeout=5)
        assert r.status_code == 201, r.text
        assert r.json()["model_id"]

执行 python -m pytest -vs --setup-show practice.py。把 workpiece.step 改成 workpiece.txt 再运行，观察断言失败后打印的内容。针对这个非法输入，把预期改成 415，第二条断言改成 assert r.json()["code"] == "EXTENSION"。请保留合法与非法两条独立用例。这里改预期是因为主动改变了输入。发现产品缺陷时不能为通过而改预期。

- part 是你写的函数级夹具，pytest 按参数名注入。yield 前准备，yield 后清理，实际关闭连接的实现见 client。
- base_url 依赖 db，按 session 启动本轮测试共用的服务。client 按 function 为每条用例新建 Session，结束时关闭。requests.Session 的名字与 pytest 的 scope 没有绑定关系。
- model_id 通过 HTTP 上传文件，以 return 交给当前用例。它不依赖另一条测试先通过。
- 再运行 python -m pytest -vs --setup-show tests/test_flow.py。数一数哪些夹具只创建一次，哪些创建三次。

## 2. YAML 参数化和边界值

    python -m pytest -v tests/test_upload.py
    python -m pytest -v tests/test_upload.py -k "lower or upper"

tests/test_upload.py 用 safe_load 读取 cases/uploads.yaml，再由 parametrize 把每一行收集为一个独立用例。边界取 15/16/17 和 1023/1024/1025。没有文件字段、上传空文件、伪装成 STEP 的错误内容是三个不同场景。

动手：向 YAML 末尾新增一行后，执行 python -m pytest -v -k mixed_ext。结束后默认套件将从 18 条变成 19 条。

    - {id: mixed_ext, name: bracket.StP, size: 64, status: 201, code: CREATED}

## 3. 串联接口、定位业务错误、回归

    python -m pytest -q
    python -m pytest -vs tests/test_flow.py::test_face_assignment --bug --alluredir=reports/bad --clean-alluredir
    python -m pytest --lf -v --alluredir=reports/retest --clean-alluredir
    python -m pytest -q --alluredir=reports/full --clean-alluredir





缺陷记录示例
- 标题：查询接口返回成功，但轴类零件 Face 1 的圆柱配合标注被关联到 Face 99。
- 前提：教学服务 --bug，记录运行时间和环境。
- 复现：上传 shaft.step，取 model_id，按 ID 获取标注。
- 预期：Face 1 / CYLINDRICAL / 0.015 mm，Face 8 / FASTENED / 0.025 mm。
- 实际：HTTP 200，缺少 Face 1，出现 Face 99。保留 model_id、响应和差异。
- 定位：启用 --bug 后运行 python -m pytest -v -m db --bug，比较数据库与响应，判断数据在保存还是在返回阶段发生变化。
- 回归：记录受影响用例与全量通过、失败、跳过数。

## 4. Allure

双击 Allure_failure_example.html 可直接查看已跑出的示例，查看 Suites 下失败用例的步骤、实际响应、人工预期及 Face ID 差异。示例包含教学数据。自己生成的原始结果位于 reports/bad 等目录。allure-pytest 是 Python 插件，生成可浏览报告还需 Allure CLI。若已装 Java 和 Node.js，可在本机运行

    npx --yes allure-commandline@2.46.2 generate reports/bad --single-file -o reports/bad-html --clean

双击 reports/bad-html/index.html。远程服务器不需要桌面，可将 reports/bad 下载到本地生成，或在服务器上生成后只下载 HTML。不要将真实 CAD 文件、私有响应或令牌上传公共报告网站。

## 5. SQL 一致性

    python -m pytest -vs -m db


    export LAB_DB_HOST=127.0.0.1
    export LAB_DB_PORT=3306
    export LAB_DB_USER=替换成测试用户名
    export LAB_DB_NAME=替换成练习库名
    read -rsp 'MySQL password: ' LAB_DB_PASSWORD
    echo
    export LAB_DB_PASSWORD
    python -m pytest -vs -m db --db=mysql
    unset LAB_DB_PASSWORD




1
## 7. 人工集成测试

打开网页或 FreeCAD 后逐项保留截图、版本、时间和结果。接口通过不能验证渲染。仅测试系统确实具备的功能。

|操作|预期|
|---|---|
|上传轴类零件，点击一个配合面|几何面高亮与标注指向同一面|
|切换到另一个也含 Face 1 的零件|不显示上个零件的数值和高亮|
|上传损坏文件后重新上传合法文件|给出明确错误，之后可正常使用|
|修改一条建议并确认，重新打开保存结果|修改值对应原目标面，未确认项按需求处理|
|若支持多轮对话，连续询问目标面后再切换零件|同一模型保持上下文，切换后无旧模型串用|


