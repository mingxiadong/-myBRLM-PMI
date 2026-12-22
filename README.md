# CAD 项目接口测试实操

你要完成一次有证据的回归：启动夹具 → 发请求 → 核对业务数据 → 制造失败 → 查看报告 → 回归 → 接入自己的推理服务。

## 0. 两套环境分开

- 本包默认使用练习服务，自动分配本机端口。真的执行 HTTP、pytest、SQL 和断言。模型结果是人为构造的固定值，示例字节不是真实 STEP 文件。16～1024 字节和状态码只属于课堂规则。
- 真实推理需要你已有的服务和真实零件，只在明确指定 live_test.py 时发请求。不会改动你的训练环境。
- Linux / FinalShell 中将压缩包上传到用户主目录，执行

    cd ~
    python3 -m zipfile -e CAD_Pytest_Lab.zip .
    cd CAD_Pytest_Lab
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m pytest --collect-only -q

如果服务器 python3 缺少 venv，可以改用 conda create -n cad_qa python=3.11 -y，然后 conda activate cad_qa，再安装依赖。不要在 brepllm2 中更换依赖。新开终端后回到项目目录并重新激活测试环境。

Windows 也可以直接解压，在有 pytest.ini 的文件夹打开 PowerShell，执行

    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pytest -vs tests/test_first.py

如果没有 Python 3.11，可以用已安装的 3.10～3.12。后续命令里的 python 也换成 .\.venv\Scripts\python.exe 即可。

## 1. 动手写夹具（建议先做完这一节）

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

第二条故意失败。第三条在同一工作目录使用上次失败缓存，去掉 --bug 代表恢复正常响应，不代表你实际修过生产缺陷。--clean-alluredir 会清空指定结果目录，仅使用本练习的专用目录。

打开 demo.py 的 query。定位 rows[1]['face_id'] = 99。对照 test_flow.py，先比较 model_id 和 Face ID 集合，然后核对约束与公差。若直接按列表位置比较，顺序变化易误报。若不先检查重复，转换成字典会覆盖重复行。

再试：在练习副本中分别让 query 重复返回一行、少返回一行、把某条记录的 model_id 改成 'other'。每次只改一处，用 python -m pytest -v tests/test_flow.py 检查报错，之后还原。若实际产品允许一个面有多个标注，应按标注 ID，或按模型、面、标注类型和基准等业务字段扩展键。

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

默认使用 SQLite 内存临时表。两个模型共享同一个 Face 1，但其约束和公差不同。分别按 model_id 查出整组数据，再以 (model_id, face_id) 对齐，校验数据库、接口与独立预期。演示表的公差单位是 mm，用 Decimal 比较。真实项目先确认单位、精度、版本以及一对多关系。

若有独立的 MySQL 练习库，使用只允许该练习库并具有创建临时表权限的账户。在 FinalShell 的 bash 中执行

    export LAB_DB_HOST=127.0.0.1
    export LAB_DB_PORT=3306
    export LAB_DB_USER=替换成测试用户名
    export LAB_DB_NAME=替换成练习库名
    read -rsp 'MySQL password: ' LAB_DB_PASSWORD
    echo
    export LAB_DB_PASSWORD
    python -m pytest -vs -m db --db=mysql
    unset LAB_DB_PASSWORD

同一连接内建临时表 lab_pmi，连接结束自动释放。不要连接生产库。store.py 中的查询使用参数绑定。若想查真实项目，必须先确认它是否真的把标注保存到 MySQL，并使用只读账号和真实表结构。临时表模式不能证明项目的持久化功能有效。

## 6. 把测试接到自己的 H20 项目

1. 终端 A 在 brepllm2 环境正常启动 GPU 服务。先通过网页用非敏感的小零件成功推理一次。终端 B 在 cad_qa 或 .venv 环境运行接口测试，不需要安装 torch。二者在同一台服务器时可通过 127.0.0.1 访问。Windows 测试端可使用已配置的 SSH 本地端口转发。
2. 在浏览器按 F12 → 网络 → 选择上传请求，核对 Request URL、方法、表单文件字段、其他表单项、响应结构。先确认 /analyze 是同步返回，还是只返回任务 ID。可用 grep -nE 'route\(|request.files|request.form|jsonify' 你的服务脚本.py 辅助定位。
3. 配置 live.yaml 的 url、field、form、status 和 timeout。真实脚本只支持本机 HTTP 的同步 multipart 接口，默认 6008 端口和 file 字段是待核对值。若是 6007 就修改。若为异步接口，应另按真实查询路径、完成状态、失败状态和总超时写轮询，不要套用演示 /result 路由。
4. 在 samples/ 放一个真实的 .step 或 .stp，例 bracket.step。第一次运行

    python -m pytest -vs live_test.py

5. 查看 private_runs/本次时间/results.csv 与 .response。HTTP_JSON_ONLY 和 SKIPPED 表示暂未提供人工预期。HTTP、JSON 或通用错误检查失败会标为 FAIL。如果收到 HTML，先看状态码、URL 及服务端异常栈。不要复制响应作为正确答案。输出留在本地，分享时去除图纸、公司信息及凭证。
6. 按响应调整 rows_path、face_key、mate_key，把人工核准的完整配合面及类别写到 expected。先确认 CAD 和后端 Face ID 是从 0 还是 1 开始，是否经过重新编号。再次运行，FACE_AND_MATE_PASS 只代表这两个字段符合预期。当前模板没有实测你的响应，也没有自动证明公差选型正确。多标注或嵌套返回按真实模型调整校验。
7. 批量测试时再添加其他零件。CSV 的 elapsed_s 是本次请求的客户端耗时，含上传和接收，不是 GPU 内核耗时。结果的统计口径要分开记录失败、跳过和业务通过。

## 7. 人工集成测试

打开网页或 FreeCAD 后逐项保留截图、版本、时间和结果。接口通过不能验证渲染。仅测试系统确实具备的功能。

|操作|预期|
|---|---|
|上传轴类零件，点击一个配合面|几何面高亮与标注指向同一面|
|切换到另一个也含 Face 1 的零件|不显示上个零件的数值和高亮|
|上传损坏文件后重新上传合法文件|给出明确错误，之后可正常使用|
|修改一条建议并确认，重新打开保存结果|修改值对应原目标面，未确认项按需求处理|
|若支持多轮对话，连续询问目标面后再切换零件|同一模型保持上下文，切换后无旧模型串用|

简历应区分教学练习与项目工作。等真实服务、MySQL、界面各自验证后，再按自己做过的部分描述。
