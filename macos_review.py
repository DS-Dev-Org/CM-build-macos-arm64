"""只读取标准 macOS arm64 构建库的指定作业，各组按派发顺序锁定。"""
import hashlib
import io
import json
import zipfile
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path("cm/xtask/src/ci").resolve()))
from environment import execution_inputs
from monitor import api
from nextest import digest, parse, passed
from performance import document, emit, paired, rust_intervals, service_times
from proof import decode, exact
from retention import summary
from review import require
from timeline import intervals, job_times, timestamp

MAIN = "271b476b9fd194f3cf88adf6024bb7ce9abd0c80"
BASE = "c0bfb513e79b67b7d0adba2f5682222846787eb2"
CANDIDATE = "9dbf816c14e39a1d3239dee5675da6e5b816a1b9"
WORKER = "039ea5bd1b7a599f8b9bb1f79610d63a41beee24"
REPO = "DS-Dev-Org/CM-build-macos-arm64"
URL = f"repos/{REPO}/actions"
PAIRS = [
    [[{"id":53188084314,"created_at":"2027-01-01T19:29:46Z","jobs":[[164706900125,"2027-01-01T19:29:49Z","2027-01-01T19:30:16Z"],[164707073483,"2027-01-01T19:30:34Z","2027-01-01T19:31:08Z"]],"dispatch":[18421162632,"sha256:e4db9236ff2d5db07c2230f0785cb3cd01a3067e007ab0a4bb74857a44c271c7"],"worker_attempt":1},53188251076],[{"id":53188088582,"created_at":"2027-01-01T19:29:49Z","jobs":[[164706913699,"2027-01-01T19:29:52Z","2027-01-01T19:30:18Z"],[164707089534,"2027-01-01T19:30:20Z","2027-01-01T19:30:48Z"]],"dispatch":[18420632882,"sha256:41edafd6e128871480a99d8fc1b425467f347f0d8fee717ff2dd454869e8e7ae"],"worker_attempt":1},53188211701]],
    [[{"id":53199182628,"created_at":"2027-01-01T21:02:19Z","jobs":[[164742114515,"2027-01-01T21:02:22Z","2027-01-01T21:02:51Z"],[164742309485,"2027-01-01T21:02:53Z","2027-01-01T21:03:28Z"]],"dispatch":[18424264846,"sha256:7f05784b05c1b61c58321abec6953ad6acd6fb6d87d73735c0bc994d313dfe13"],"worker_attempt":1},53199312683],[{"id":53199182644,"created_at":"2027-01-01T21:02:19Z","jobs":[[164742114862,"2027-01-01T21:02:22Z","2027-01-01T21:02:56Z"],[164742340431,"2027-01-01T21:02:58Z","2027-01-01T21:03:28Z"]],"dispatch":[18424653066,"sha256:5338b4c873747e61cb9205be0aea533428f287ba146df1846ef188662a0917a2"],"worker_attempt":1},53199311638]],
    [[{"id":53211578252,"created_at":"2027-01-01T22:46:56Z","jobs":[[164781414917,"2027-01-01T22:46:59Z","2027-01-01T22:47:23Z"],[164781578485,"2027-01-01T22:47:25Z","2027-01-01T22:48:02Z"]],"dispatch":[18429218988,"sha256:7a457a2d306de4c481d8fd3b0216ef8f77cfa7d6e8be2330ff79fe753c78d38e"],"worker_attempt":1},53211698769],[{"id":53211561744,"created_at":"2027-01-01T22:46:47Z","jobs":[[164781367778,"2027-01-01T22:46:52Z","2027-01-01T22:47:26Z"],[164781593197,"2027-01-01T22:47:28Z","2027-01-01T22:48:07Z"]],"dispatch":[18429954490,"sha256:947a7d2940ed9b8a0006a79cc4d2975872ab660ed83ac8e1b776c87dde054ce0"],"worker_attempt":1},53211707465]],
    [[{"id":53218200029,"created_at":"2027-01-01T23:45:05Z","jobs":[[164802419855,"2027-01-01T23:45:08Z","2027-01-01T23:45:40Z"],[164802627478,"2027-01-01T23:45:41Z","2027-01-01T23:46:11Z"]],"dispatch":[18431804748,"sha256:dc2f5cb1702085e204f66c9fb85b55d7fa491c74baf5477a8c70502d5aa2b80e"],"worker_attempt":1},53218324251],[{"id":53218200624,"created_at":"2027-01-01T23:45:05Z","jobs":[[164802420231,"2027-01-01T23:45:08Z","2027-01-01T23:45:41Z"],[164802637038,"2027-01-01T23:45:43Z","2027-01-01T23:46:21Z"]],"dispatch":[18433356089,"sha256:a4c0899eef47a8ec45014f96e8eba5b4fc798c2f3d351c2b4dc6a7146fd5571b"],"worker_attempt":1},53218340660]],
    [[{"id":53230303152,"created_at":"2027-01-02T01:35:24Z","jobs":[[164841592279,"2027-01-02T01:35:27Z","2027-01-02T01:35:51Z"],[164841739745,"2027-01-02T01:36:05Z","2027-01-02T01:36:37Z"]],"dispatch":[18438081730,"sha256:38c2cc285535b7acb4ed48a4e36a620fde9c8d2c09c8d5c592a9b6e4b13c1b4a"],"worker_attempt":1},53230426708],[{"id":53230303108,"created_at":"2027-01-02T01:35:24Z","jobs":[[164841592217,"2027-01-02T01:35:27Z","2027-01-02T01:35:53Z"],[164841745576,"2027-01-02T01:35:55Z","2027-01-02T01:36:35Z"]],"dispatch":[18438117445,"sha256:41da83b0677b701d7c82923be850da7fee22b21bcf8dfd9ffe65bcdf1457dd7d"],"worker_attempt":1},53230420681]],
    [[{"id":53257023750,"created_at":"2027-01-02T05:56:57Z","jobs":[[164927169225,"2027-01-02T05:57:01Z","2027-01-02T05:57:34Z"],[164927343380,"2027-01-02T05:57:36Z","2027-01-02T05:58:16Z"]],"dispatch":[18448603172,"sha256:e9a788c0efcd94e7302d5c767c4db315a0b22710f69790fa9c618226617903e5"],"worker_attempt":1},53257138437],[{"id":53257023716,"created_at":"2027-01-02T05:56:57Z","jobs":[[164927168950,"2027-01-02T05:57:12Z","2027-01-02T05:57:43Z"],[164927387401,"2027-01-02T05:57:45Z","2027-01-02T05:58:27Z"]],"dispatch":[18448348410,"sha256:4c2d0314d405444fbec1e70a48eaf51028ad2f41e68aff063bf6a37cb6f24b07"],"worker_attempt":1},53257154526]],
    [[{"id":53257031488,"created_at":"2027-01-02T05:57:02Z","jobs":[[164927192705,"2027-01-02T05:57:24Z","2027-01-02T05:57:56Z"],[164927448909,"2027-01-02T05:57:58Z","2027-01-02T05:58:26Z"]],"dispatch":[18448483024,"sha256:07d7070bb725ff84cdd71fc026ff6c07e36aef18e5c16688f85ea064e090d076"],"worker_attempt":1},53257156026],[{"id":53257031671,"created_at":"2027-01-02T05:57:02Z","jobs":[[164927192296,"2027-01-02T05:57:14Z","2027-01-02T05:57:44Z"],[164927394794,"2027-01-02T05:57:46Z","2027-01-02T05:58:27Z"]],"dispatch":[18448938768,"sha256:8c170c30ead8ff2245ae995a910b5c5642a1ae047b9381e59a3bbc2d4b74d6b1"],"worker_attempt":1},53257155674]],
    [[{"id":53257054691,"created_at":"2027-01-02T05:57:17Z","jobs":[[164927263980,"2027-01-02T05:57:20Z","2027-01-02T05:57:49Z"],[164927417395,"2027-01-02T05:57:51Z","2027-01-02T05:58:27Z"]],"dispatch":[18448178838,"sha256:3ec4f40130d5567cf6ef416b70ea1f02ceda62a310f51ac0744ad76ede2e180e"],"worker_attempt":1},53257155015],[{"id":53257054592,"created_at":"2027-01-02T05:57:17Z","jobs":[[164927267923,"2027-01-02T05:57:29Z","2027-01-02T05:57:57Z"],[164927456936,"2027-01-02T05:57:59Z","2027-01-02T05:58:31Z"]],"dispatch":[18449521420,"sha256:c9d911ff71c48f9698cb7459de9e45c2371a8305e3f4640be8ab12a6f0f11719"],"worker_attempt":1},53257163685]],
    [[{"id":53267427519,"created_at":"2027-01-02T07:40:08Z","jobs":[[164960021762,"2027-01-02T07:40:11Z","2027-01-02T07:40:46Z"],[164960213172,"2027-01-02T07:40:48Z","2027-01-02T07:41:25Z"]],"dispatch":[18453665783,"sha256:1e4d7b9852574bed5bd61249581d2dc2d2d8daf6acab971e6e4e0413f4f67533"],"worker_attempt":1},53267549800],[{"id":53267391764,"created_at":"2027-01-02T07:39:47Z","jobs":[[164959913136,"2027-01-02T07:39:51Z","2027-01-02T07:40:23Z"],[164960090592,"2027-01-02T07:40:25Z","2027-01-02T07:40:54Z"]],"dispatch":[18453222387,"sha256:b1e5674c95e6f804774c5b0efb9fd5116490ad8e081868628fafd08431f172e0"],"worker_attempt":1},53267500549]],
    [[{"id":53277875989,"created_at":"2027-01-02T09:22:36Z","jobs":[[164993534733,"2027-01-02T09:22:39Z","2027-01-02T09:23:08Z"],[164993704651,"2027-01-02T09:23:09Z","2027-01-02T09:23:42Z"]],"dispatch":[18457227402,"sha256:428e3d52e2900b29cb2957e56cbb4e2cbb75bae39bed5404108424339a4bc994"],"worker_attempt":1},53277985640],[{"id":53277764843,"created_at":"2027-01-02T09:21:33Z","jobs":[[164993182817,"2027-01-02T09:21:37Z","2027-01-02T09:22:12Z"],[164993388451,"2027-01-02T09:22:13Z","2027-01-02T09:22:45Z"]],"dispatch":[18456499721,"sha256:4f2035a3f5b5b71bbc19ef174b74a5fa026b86e2dbdb4dca4d639357b2a7d8ea"],"worker_attempt":1},53277884851]],
]


def receipt(items, run, label, name):
    key = f"cm-{label}-{run['id']}-{run['run_attempt']}"
    item, = [i for i in items if i["name"] == key]
    source = item["workflow_run"]
    require(not item["expired"] and source["id"] == run["id"] and source["head_sha"] == WORKER
            and source["head_branch"] == "ci-test" and 0 < item["size_in_bytes"] <= 8 << 20, key)
    raw = api(f"{URL}/artifacts/{item['id']}/zip", binary=True)
    return [item["id"], item["digest"]], decode(raw, item, name)


def check_units(items, run, raw, plan):
    name = f"cm-units-{run['id']}-{run['run_attempt']}"
    item, = [i for i in items if i["name"] == name]
    require(not item["expired"] and item["workflow_run"]["id"] == run["id"]
            and item["workflow_run"]["head_sha"] == WORKER and item["id"] == raw["artifact"]["id"]
            and 0 < item["size_in_bytes"] <= 512 << 20, "程序来源")
    data = api(f"{URL}/artifacts/{item['id']}/zip", binary=True)
    require(len(data) == item["size_in_bytes"] and
            "sha256:" + hashlib.sha256(data).hexdigest() == item["digest"] == "sha256:" + raw["artifact"]["sha256"],
            "程序归档摘要")
    files = raw["programs"]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = {f"{key}.bin" for key in files} | {"programs.json"}
        require(set(z.namelist()) == names and len(z.namelist()) == len(names)
                and z.getinfo("programs.json").file_size <= 10 << 20, "程序清单")
        index = json.loads(z.read("programs.json"), object_pairs_hook=exact)
        require(index["run_id"] == run["id"] and index["attempt"] == run["run_attempt"]
                and index["plan"] == plan and index["programs"].keys() == files.keys(), "清单来源")
        for key, entry in files.items():
            record = index["programs"][key]
            member = z.getinfo(f"{key}.bin")
            require(8 < member.file_size == record["size"] == entry["size"] <= 1 << 30 and
                    record["fingerprint"]["digest"] == entry["fingerprint"], "程序身份")
            with z.open(member) as f:
                head = f.read(8)
                require(head.hex() == "cffaedfe0c000001", "程序切片 " + key)
                digest = hashlib.sha256(head)
                for part in iter(lambda: f.read(1 << 20), b""):
                    digest.update(part)
                require(digest.hexdigest() == record["sha256"] == entry["sha256"], "程序摘要 " + key)
    return dict(id=item["id"], digest=item["digest"], count=len(files), header=head.hex())


def stored_value(value):
    return json.loads(subprocess.check_output(["cm/target/debug/report_roundtrip"],
                      input=json.dumps(value, ensure_ascii=False, allow_nan=False).encode()))


def check_run(run_id, controller, sha):
    path = f"{URL}/runs/{run_id}"
    run = api(path)
    require(run["id"] == run_id and run["repository"]["full_name"] == REPO and run["run_attempt"] == controller["worker_attempt"]
            and run["event"] == "workflow_dispatch" and run["head_sha"] == WORKER
            and run["head_branch"] == "ci-test" and run["path"] == ".github/workflows/build.yml"
            and run["conclusion"] == "success", "运行归属")
    jobs = api(path + f"/attempts/{run['run_attempt']}/jobs")["jobs"]
    unassigned = []
    for n in range(1, run["run_attempt"]):
        previous = api(path + f"/attempts/{n}/jobs")["jobs"]
        failed, = [j for j in previous if j["name"] == "verify"]
        require(failed["run_id"] == run_id and failed["run_attempt"] == n and failed["runner_id"] == 0
                and not failed["steps"] and failed["conclusion"] in ("failure", "cancelled")
                and all(j["name"] == "verify" or j["conclusion"] == "skipped" for j in previous),
                "只继承未分配运行器的前次尝试")
        attempt = api(path + f"/attempts/{n}")
        require(attempt["id"] == run_id and attempt["head_sha"] == WORKER and attempt["run_attempt"] == n
                and attempt["conclusion"] == "failure" and failed["head_sha"] == WORKER, "历史尝试归属")
        times = job_times(dict(attempt, queued_at=attempt["created_at"]), [failed])["jobs"][0]
        require(times["runner"] is None and times["queue"] >= 0 and times["gaps"] == ["unassigned"],
                "缺运行器尝试")
        unassigned.append(dict(attempt=n, job=failed["id"], ready=times["ready"], end=times["end"]))
    job, = [j for j in jobs if j["conclusion"] != "skipped"]
    require(job["name"] == "verify" and job["conclusion"] == "success" and job["labels"] == ["macos-26"]
            and job["head_sha"] == WORKER and all(j["name"] in ("verify", "native-smoke") for j in jobs), "作业")
    items = api(path + "/artifacts")["artifacts"]
    route, route_data = receipt(items, run, "route", "route.json")
    artifact, raw = receipt(items, run, "test-report", "cache-report.json")
    metrics, compact = receipt(items, run, "performance-worker", "summary.json")
    plan = route_data["plan"]
    require(plan["source"]["sha"] == raw["sha"] == sha and plan["source"] == raw["source"]
            and plan["dispatch"] == raw["dispatch"] == dict(sha=MAIN, run_id=controller["id"], attempt=1)
            and plan["worker"] == raw["worker"] and raw["worker"]["sha"] == WORKER
            and plan["reuse"] == raw["reuse"] == "rebuild" and plan["pipeline"] == "standard"
            and plan["stages"] == ["setup","compile","test","report"] and not plan["suites"]
            and raw["run_id"] == run_id and raw["attempt"] == run["run_attempt"] and plan["cache"]["write"] is False
            and raw["cache_write"] is False and all(v["status"] == "not_allowed" for v in raw["save"].values()),
            "派发和缓存边界")
    # 汇总由 Python 直接写出，worker 的完整报告由 Rust 解析后再写出。
    measured = document(raw, "worker")
    require(compact == summary(measured), "Python 汇总原件")
    stored = stored_value(measured)
    require(raw["performance"] == stored, "Rust 持久化原件")
    rate = measured["caches"]["sccache"]
    require(rate["requests"] > 0 and rate["rate"] == rate["hits"] / rate["requests"], "原始命中率")
    print("cache evidence", run_id, rate["hits"], rate["requests"], rate["rate"], stored["caches"]["sccache"]["rate"])
    test, = raw["rust_tests"]
    ev = test["evidence"]
    programs = raw["programs"]
    inputs = test["inputs"]
    require(raw["tests"] == "passed" and raw["required_stages_passed"] and test["starts"] == 1
            and test["retries"] == 0 and passed(test) and test["counts"]["passed"] == 250
            and test["counts"]["ignored"] == 9 and test["counts"]["unrun"] == 0
            and ev["junit"] == test["sha256"] and ev["workflow"] == WORKER and ev["repository"] == REPO
            and ev["run"] == str(run_id) and ev["attempt"] == str(run["run_attempt"]) and ev["passed"] and ev["uuid"] == test["uuid"]
            and digest(test["selection"]) == inputs["selection"] and digest(inputs) == test["fingerprint"] == ev["execution"]
            and digest(ev) == test["evidence_sha256"], "测试执行及清单")
    require(len(programs) == 26 and raw["compile_counts"] == dict.fromkeys(programs, 1)
            and all(p["action"] == "compiled" and not p["unknown"] for p in programs.values())
            and sorted(p["sha256"] for k,p in programs.items() if k != "host")
            == sorted([*inputs["binaries"].values(), *inputs["mods"].values()]), "程序与实际执行")
    info = raw["environments"]["worker"]
    identity = info["identity"]
    require(identity["runner"] == "macos-26" and identity["host_arch"] == "aarch64" and
            identity["execution"] == "native" and identity["arch"] == "aarch64" and
            identity["target"] == "aarch64-apple-darwin", "架构")
    require(raw["artifact"]["reusable"] and plan["worker"]["sha256"] == "ef0c95dbe649724a7e1a69eb685d5c6ab1e861324922cec6f1613e3174a60b77", "生产任务")
    units = check_units(items, run, raw, plan)
    selection = {(k,n):status for k,n,status in test["selection"]}
    parsed = stored_value(parse(test["junit"].encode(), selection, False))
    require(all(test[k] == v for k,v in parsed.items()) and len(selection) == len(test["selection"]), "JUnit 原件")
    last = api(path + f"/attempts/{run['run_attempt']}") if unassigned else run
    require(last["id"] == run_id and last["head_sha"] == WORKER and last["conclusion"] == "success"
            and last["run_attempt"] == job["run_attempt"] == run["run_attempt"], "最终尝试归属")
    step_data = job_times(dict(last, queued_at=last["created_at"]), [job])
    step_data["unassigned"] = unassigned
    row = document(raw, "worker", job["steps"])
    hosts = row["observations"]["host"]
    (a,b), = hosts["intervals_us"]
    named = {s["name"]: (timestamp(s["started_at"]), timestamp(s["completed_at"]))
             for s in job["steps"] if s["conclusion"] == "success"}
    service = service_times(job["steps"])
    early, finish = named["准备并编译"]
    require(early <= a/1e6 < b/1e6 <= finish, "独立 Host 编译区间")
    # 先扣除独立 Host，合并缓存、引导、Rust 步骤和进程内实测区间。
    service.setdefault("prepare", []).extend([ (early,a/1e6), (b/1e6,finish)])
    service["rust"] = [named["工作区测试"]]
    full = rust_intervals(raw["measurements"], raw["compiler_runs"], service)
    require(full["host"] == hosts and not any(left < b and right > a for left,right in full["rust"]["intervals_us"]),
            "重复计入 Host")
    return run, job, step_data, raw, test, row, full, dict(route=route, raw=artifact, summary=metrics, units=units)


def sample(item, sha):
    controller, run_id = item
    run, job, timing, raw, test, row, full, receipts = check_run(run_id, controller, sha)
    url = f"{URL}/jobs/{job['id']}/logs"
    try:
        data = api(url, binary=True)
    except subprocess.CalledProcessError as exc:
        if b"--allow-escape-sequences" not in exc.stderr:
            raise
        data = subprocess.check_output(["gh", "api", url, "--allow-escape-sequences"])
    env = test["inputs"]["environment"]
    image = [env["ImageOS"],env["ImageVersion"]]
    require(all(image) and all(env[k] == raw["environments"]["worker"]["audit"][k]
                               for k in ("ImageOS","ImageVersion")), "构建镜像")
    clocks = {}
    require(b"CM test architecture runner=aarch64-apple-darwin tests=aarch64-apple-darwin rosetta=false" in data,
            "实际执行工具链")
    for name in ("sccache", "deps"):
        entry = raw["restore"][name]
        require(entry["status"] == "miss" and entry["key"] is None and
                f"Cache not found for input keys: cm-g1-{name}-macos-arm64-".encode() in data, "缓存起点")
    issues = row["gaps"] + timing["jobs"][0]["gaps"] + [g for s in timing["steps"] for g in s["gaps"]]
    for key in ("setup","compile","test","report"):
        m = raw["measurements"][key]
        if not (m["logical_cpu"] == m["cargo_build_jobs"] == m["bootstrap_jobs"] == 3):
            issues.append(key+"-jobs")
        usage = m["resources"]
        clock = clocks[key] = usage.get("family_clock_ns")
        if (usage.get("samples", 0) < 2 or usage.get("cpu_seconds") is None or usage.get("gaps")
                or not clock or len(clock) != 2 or clock[1] < clock[0]
                or not usage["peak"].get("tree_rss_bytes") or usage["peak"].get("cpu_cores", -1) < 0
                or usage["family_cpu_seconds"] != stored_value((clock[1] - clock[0]) / 1e9)
                or usage["cpu_seconds"] != max(usage["family_cpu_seconds"], usage["sampled_cpu_seconds"])
                or (key in ("compile", "test") and not usage["family_cpu_seconds"] > 0)):
            issues.append(key + "-clock")
    slots = test["trace"]["jobs"]
    if slots["unknown"] or slots["observed"] != [3] or slots["slots"] != [3] or not 0 < slots["peak"] <= 3:
        issues.append("author-slots")
    inputs = execution_inputs(test["inputs"], "rust")
    require(digest(inputs) == test["effective"], "执行指纹")
    files = inputs.pop("binaries")
    require(len(files) == 24 and len(inputs["mods"]) == 1, "测试程序和辅助程序范围")
    files = files | inputs["mods"] | {"host": raw["programs"]["host"]["sha256"]}
    require(len(files) == 26 and all("upload_error" not in p for p in raw["programs"].values()), "程序暂存")
    transfers = raw["transfers"]
    require(transfers["recovered_bytes"] == 0 and transfers["stage_and_verify_us"] > 0 and
            transfers["staged_bytes"] == sum(p["size"] for p in raw["programs"].values()), "程序字节数")
    measures = {k: raw["measurements"][k]["duration_us"] for k in ("setup","compile","test")}
    times = {s["number"]: timestamp(s["completed_at"])-timestamp(s["started_at"])
             for s in job["steps"] if s["number"] in (6,7,8,19,20) and s["conclusion"] == "success"}
    require(len(times) == 5, "服务端步骤")
    expected = {"new_test_pack_update_and_rejections", "template_without_nextest"}
    cases = {n:[t,ms] for k,n,t,ms in test["cases_ms"] if k == "cargo-cm::author" and n in expected}
    require(cases.keys() == expected and all(ms > 0 for t,ms in cases.values()), "作者用例")
    overlap = max(0, min(t+ms for t,ms in cases.values()) - max(t for t,ms in cases.values()))
    author = test["author_dependencies"]
    require(author["status"] == "not-piloted", "作者依赖模式")
    if author["status"] == "prepared":
        require(author["units"] > 0 and author["bytes"] > 0 and author["copied_bytes"] == 2 * author["bytes"]
                and author["verify_seconds"] > 0, "作者依赖复制及核对")
    commands = {}
    for kind in ("cargo", "nextest"):
        commands[kind] = [(c["action"], c["success"]) for c in test["trace"]["commands"][kind]]
        require([ok for action,ok in commands[kind] if action == "test"] == [True,False]
                and ("new",True) in commands[kind] and ("pack",True) in commands[kind], "作者命令")
    if overlap <= 0:
        issues.append("author-overlap")
    worker = timing["jobs"][0]
    trigger = timestamp(controller["created_at"])
    end = worker["end"]
    # 分开计算托管排队和两次尝试之间的等待。
    attempts = timing["unassigned"]
    waits = [(r["ready"], r["end"]) for r in attempts] + [(worker["ready"], worker["start"])]
    require(all(a[1] <= b[0] for a,b in zip(waits, waits[1:])), "尝试次序")
    retry_wait = sum(b[0] - a[1] for a,b in zip(waits, waits[1:]))
    ready = trigger
    cost = worker["runner"]
    for ident, start, finish in controller["jobs"]:
        start, finish = timestamp(start), timestamp(finish)
        require(ready <= start <= finish <= end, "主仓时间线")
        cost += finish - start
        waits.append((ready, start))
        ready = finish
    require(trigger <= waits[0][0] <= ready, "派发时间")
    details = dict(controller=controller, worker=worker, artifact=receipts,
                   unassigned=attempts, retry_wait_s=retry_wait, phase=row["service"],
                   host=full["host"], rust=full["rust"], resources=row["resources"],
                   fixture=test["trace"]["fixture"], slots=slots, junit=test["sha256"], uuid=test["uuid"],
                   requests=row["compilation"]["workspace"], compiles=raw["compile_counts"],
                   selection=test["counts"], execution=test["effective"], host_sha=files["host"],
                   kernel=raw["environments"]["worker"]["audit"]["release"],
                   clocks=clocks, cases_ms=cases, peaks=test["peaks"], identity=raw["environments"]["worker"]["identity"],
                   author=author, author_overlap_ms=overlap, author_calls=commands, run_attempt=run["run_attempt"], files=files, transfers=transfers, measures_us=measures, steps_s=times,
                   restore=raw["restore"], caches=row["caches"])
    return dict(entry="worker", platform="macos-arm64", pipeline="standard", scenario="cold", mode="rebuild",
                experiment="xtask.dev.sha2.opt-level=3", source=BASE, revision=sha, baseline=MAIN,
                assertions=digest([inputs,commands]), selection=inputs["selection"], case_inventory=digest(test["selection"]),
                resources=["macos-26",3,*image], toolchain=digest(raw["environments"]["worker"]["tools"]),
                artifacts=digest(files), cache=digest(raw["restore"]), result=digest(test["counts"]),
                executed=row["executed"], status=run["conclusion"], issues=issues, origin=f"{REPO}/{run_id}/{run['run_attempt']}/{job['id']}",
                rust=full["rust"]["seconds"], rust_us=full["rust"]["duration_us"], runner=cost, wall=end-trigger,
                queue=intervals(waits)["seconds"], evidence=details)


pairs = [[sample(a, BASE), sample(b, CANDIDATE)] for a,b in PAIRS]
for side in zip(*pairs):
    if len({s["artifacts"] for s in side}) != 1:
        for s in side:
            s["issues"].append("unstable-programs")
for left, right in pairs:
    if left["evidence"]["files"] != right["evidence"]["files"]:
        left["issues"].append("different-programs")
result = paired(pairs)
print(result["summary"])
with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
    emit([result], f)
    print("\n| 基线作业 | 候选作业 | Rust 秒 | 夹具归档秒 | 加载秒 | 降幅或排除原因 |\n|---|---|---|---|---|---|", file=f)
    for pair in result["pairs"]:
        left, right = pair["baseline"], pair["candidate"]
        sides = left, right
        jobs = [s["evidence"]["worker"]["id"] for s in sides]
        times = " → ".join(f"{s['rust']:.3f}" for s in sides)
        archive, load = [" → ".join(f"{s['evidence']['fixture'][key]['seconds']:.3f}" for s in sides)
                         for key in ("archive","load")]
        status = ", ".join(pair["excluded"]) or f"{pair['reduction']:.3f}%"
        print(f"| {jobs[0]} | {jobs[1]} | {times} | {archive} | {load} | {status} |", file=f)
Path("worker-pairs.json").write_text(json.dumps(result, ensure_ascii=False, allow_nan=False), encoding="utf-8")
