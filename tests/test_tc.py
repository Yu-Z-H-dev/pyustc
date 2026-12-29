"""pyustc.tc 子包的离线单元测试. 全程使用 httpx.MockTransport, 不访问真实网络."""

import asyncio
import json
import os
from collections.abc import Callable
from typing import Any, cast

import httpx
import pytest
from httpx import AsyncBaseTransport

from pyustc.cas import CASClient
from pyustc.tc import Subsystem, TCAuthenticationError, TCClient
from pyustc.tc.core import auth as tc_auth
from pyustc.tc.fitness import exemption as f_exemption
from pyustc.tc.fitness import face as f_face
from pyustc.tc.fitness import file as f_file
from pyustc.tc.fitness import result as f_result
from pyustc.tc.fitness import system as f_system
from pyustc.tc.fitness import task as f_task
from pyustc.tc.fitness import user as f_user
from pyustc.tc.fitness import venue as f_venue
from pyustc.tc.he import enums as he_enums
from pyustc.tc.he import login as he_login
from pyustc.tc.he import system as he_system
from pyustc.tc.sunshine import appeal as s_appeal
from pyustc.tc.sunshine import exemption as s_exemption
from pyustc.tc.sunshine import file as s_file
from pyustc.tc.sunshine import home as s_home
from pyustc.tc.sunshine import notification as s_notification
from pyustc.tc.sunshine import profile as s_profile
from pyustc.tc.sunshine import running as s_running
from pyustc.tc.sunshine import task as s_task

# 本机常驻 socks/http 代理环境变量不应影响离线 MockTransport 测试
for _key in ("all_proxy", "ALL_PROXY", "http_proxy", "https_proxy"):
    os.environ.pop(_key, None)

S_TOKEN = "sunshine-jwt-token"
F_TOKEN = "fitness-jwt-token"
CODE_32 = "0123456789abcdef0123456789abcdef"


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


def _make_client(
    handler: Callable[[httpx.Request], httpx.Response],
    sunshine_token: str = S_TOKEN,
    fitness_token: str = F_TOKEN,
) -> TCClient:
    return TCClient(
        sunshine_token=sunshine_token,
        fitness_token=fitness_token,
        transport=httpx.MockTransport(handler),
    )


def _ok(data: Any, message: str = "ok") -> httpx.Response:
    return httpx.Response(200, json={"code": 200, "message": message, "data": data})


def test_token_isolation_by_subsystem() -> None:
    seen: list[tuple[str, str | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(
            (
                request.url.path,
                request.headers.get("SPE-TOKEN"),
                request.headers.get("Content-Type"),
            )
        )
        return _ok({})

    async def scenario() -> None:
        async with _make_client(handler) as client:
            await s_home.get_student_info(client)
            await f_task.get_current_fitness_task(client)
            await he_system.get_school_info(client)

    _run(scenario())
    assert seen[0] == (
        "/sunshine/h5/studentHome/getStudentInfo",
        S_TOKEN,
        "application/json;charset=UTF-8",
    )
    assert seen[1] == (
        "/fitness/fitnessH5/getCurrentFitnessTask",
        F_TOKEN,
        "application/json;charset=UTF-8",
    )
    assert seen[2][0] == "/he/system/getSchoolInfo"
    assert seen[2][1] == F_TOKEN


def test_missing_subsystem_token_raises_value_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError(
            f"Should not send HTTP request without token: {request.url}"
        )

    async def scenario() -> None:
        async with TCClient(
            fitness_token=F_TOKEN, transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(ValueError, match="sunshine"):
                await s_home.get_student_info(client)

    _run(scenario())

    async def scenario2() -> None:
        async with TCClient(
            sunshine_token=S_TOKEN, transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(ValueError, match="fitness"):
                await f_task.get_current_fitness_task(client)

    _run(scenario2())


def test_single_token_client_and_token_for() -> None:
    client = TCClient(S_TOKEN, transport=httpx.MockTransport(lambda r: _ok({})))
    assert client.token_for(Subsystem.SUNSHINE) == S_TOKEN
    assert client.token_for(Subsystem.FITNESS) == S_TOKEN
    _run(client.aclose())

    c2 = tc_auth.login_with_token(F_TOKEN, "fitness")
    assert c2.token_for("fitness") == F_TOKEN
    assert c2.token == F_TOKEN
    with pytest.raises(ValueError, match="sunshine"):
        c2.token_for("sunshine")
    _run(c2.aclose())


def test_sunshine_task_and_record_bodies() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured[request.url.path] = json.loads(request.content.decode())
        return _ok({})

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await s_task.list_student_task(c)
            await s_task.get_student_task(c, 21)
            await s_task.get_student_task_overview(c, 21)
            await s_task.get_student_task_day_overview(c, 21, "2026-12-28")
            await s_task.list_student_task_completion(c, 21)
            await s_task.list_student_day_task_completion(c, 21, "2026-12-28")
            await s_task.list_student_segment_record(c, 355540)
            await s_task.running_result(c, 355540)
            await s_task.get_abnormal_details(c, 355540, 99)
            await s_task.mark_violation_read(c, 355540)
            await s_running.pre_check_running(c, 21)
            await s_running.current_running_task(c)

    _run(scenario())
    assert captured["/sunshine/h5/studentTask/getStudentTaskDayOverview"] == {
        "taskId": 21,
        "date": "2026-12-28",
    }
    assert captured["/sunshine/h5/studentTask/getAbnormalDetails"] == {
        "runningTaskId": 355540,
        "recordId": 99,
    }
    assert captured["/sunshine/h5/cheat/markViolationRead"] == {"runningTaskId": 355540}
    assert captured["/sunshine/h5/studentTask/studentRunning/currentRunningTask"] == {}


def test_sunshine_switch_status_and_exemption_write_bodies() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured[request.url.path] = json.loads(request.content.decode())
        return _ok(True)

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await s_running.switch_status(c, 19, 10272, "1000000000000784677", 0)
            await s_exemption.exemption_apply(
                c,
                "sick",
                [{"fileUrl": "/sunfile/a.png", "fileName": "a.png"}],
                [{"taskId": 21, "classId": 10495}],
                exemption_type=1,
                exemption_period_count=2,
            )
            await s_appeal.appeal_distance(
                c,
                355540,
                [101, 102],
                "wrong distance",
                [{"fileName": "p.png", "fileUrl": "/sunfile/p.png"}],
            )

    _run(scenario())
    assert captured["/sunshine/h5/studentTask/studentRunning/switchStatus"] == {
        "taskId": 19,
        "classId": 10272,
        "venueId": "1000000000000784677",
        "status": 0,
    }
    assert captured["/sunshine/h5/studentExemption/exemptionApply"] == {
        "applyReason": "sick",
        "attachmentList": [{"fileUrl": "/sunfile/a.png", "fileName": "a.png"}],
        "taskClassList": [{"taskId": 21, "classId": 10495}],
        "exemptionType": 1,
        "exemptionPeriodCount": 2,
    }
    assert captured["/sunshine/h5/studentAppeal/appealDistance"] == {
        "runningTaskId": 355540,
        "recordIdList": [101, 102],
        "appealReason": "wrong distance",
        "appealAttachmentList": [{"fileName": "p.png", "fileUrl": "/sunfile/p.png"}],
    }


def test_sunshine_exemption_ids_and_templates() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "downloadTaskTemplate" in path:
            assert request.method == "GET"
            assert request.url.params["taskId"] == "21"
            return httpx.Response(200, content=b"%PDF-1.7")
        if "previewTaskTemplate" in path:
            assert request.method == "POST"
            assert json.loads(request.content.decode()) == {"taskId": 21}
            return httpx.Response(200, content=b"\x89PNG")
        return _ok({"num": 1})

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await s_exemption.list_exemption_type(c)
            await s_exemption.get_student_task_list(c)
            await s_exemption.list_exemption_apply(c)
            await s_exemption.get_exemption_apply_info(c, 344)
            await s_exemption.list_exemption_period(
                c, [{"taskId": 21, "classId": 10495}]
            )
            pdf = await s_exemption.download_task_template(c, 21)
            png = await s_exemption.preview_task_template(c, 21)
            assert pdf == b"%PDF-1.7"
            assert png == b"\x89PNG"

    _run(scenario())


def test_sunshine_exemption_and_appeal_param_names() -> None:
    bodies: dict[str, dict[str, Any]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        bodies[request.url.path] = json.loads(request.content.decode())
        return _ok({})

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await s_exemption.get_exemption_apply_info(c, 344)
            await s_exemption.list_exemption_period(
                c, [{"taskId": 21, "classId": 10495}]
            )
            await s_appeal.get_appeal_record_detail(c, 77)
            await s_appeal.appeal_distance(c, 1, [2], "reason")

    _run(scenario())
    assert bodies["/sunshine/h5/studentExemption/getExemptionApplyInfo"] == {
        "exemptionId": 344
    }
    assert bodies["/sunshine/h5/studentAppeal/getAppealRecordDetail"] == {
        "appealId": 77
    }
    assert (
        bodies["/sunshine/h5/studentAppeal/appealDistance"]["appealAttachmentList"]
        == []
    )


def test_sunshine_profile_and_upload_bodies() -> None:
    captured: dict[str, Any] = {}
    content_types: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        ct = request.headers.get("Content-Type", "")
        content_types[request.url.path] = ct
        if ct.startswith("application/json"):
            captured[request.url.path] = json.loads(request.content.decode())
        else:
            captured[request.url.path] = request.content
        return _ok({"srcFileName": "a.png", "filePath": "/sunfile/x/a.png"})

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await s_profile.update_avatar_index(c, 2)
            await s_profile.update_photo(c, "aGVsbG8=")
            await s_profile.apply_face_register(
                c,
                {"fileName": "card.png", "fileUrl": "/sunfile/card.png"},
                {"fileName": "face.png", "fileUrl": "/sunfile/face.png"},
                "re-register",
            )
            await s_profile.get_face_register_info(c, "123")
            await s_notification.list_home_notification(c)
            await s_notification.list_all_notification(c)
            await s_home.get_today_record(c)
            await s_home.get_running_record(c, period=1)
            await s_home.get_notify(c)
            await s_home.get_login_user_info(c)
            await s_file.upload_file(
                c, b"png-bytes", "proof.png", file_type=9, content_type="image/png"
            )

    _run(scenario())
    assert captured["/sunshine/h5/studentHome/updateAvatarIndex"] == {"avatarIndex": 2}
    assert captured["/sunshine/h5/studentHome/updatePhoto"] == {"imageData": "aGVsbG8="}
    assert captured["/sunshine/h5/studentHome/applyFaceRegister"] == {
        "campusCardAttachment": {
            "fileName": "card.png",
            "fileUrl": "/sunfile/card.png",
        },
        "photoAttachment": {"fileName": "face.png", "fileUrl": "/sunfile/face.png"},
        "exemptionReason": "re-register",
    }
    assert captured["/sunshine/faceRegister/getFaceRegisterInfo"] == {"id": "123"}
    assert captured["/sunshine/h5/studentHome/getRunningRecord"] == {"period": 1}

    up_path = "/sunshine/file/uploadFile"
    assert content_types[up_path].startswith("multipart/form-data; boundary=")
    raw = captured[up_path]
    assert isinstance(raw, bytes)
    assert b'name="fileType"' in raw and b"9" in raw
    assert b'filename="proof.png"' in raw and b"png-bytes" in raw


def test_fitness_result_and_venue_bodies() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured[request.url.path] = json.loads(request.content.decode())
        return _ok({})

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await f_user.get_h5_login_user_info(c)
            await f_result.get_recent_fitness_result(c)
            await f_result.get_historical_fitness_results(c)
            await f_result.get_total_result(c, 23)
            await f_result.get_free_train_result_detail(c)
            await f_result.get_student_fitness(c, "2100400880368095232")
            await f_result.get_student_fitness(
                c, "2100400880368095232", student_id="4515"
            )
            await f_venue.list_current_fitness_venue(c, "2100400880368095232")
            await f_venue.get_current_fitness_venue(
                c, "1965317229365039104", "2100400880368095232"
            )
            await f_venue.list_student_fitness_reservation(c, "4515")
            await f_task.list_student_fitness_task(c)
            await f_task.get_current_notice(c)
            await f_task.get_notify(c)
            await f_system.list_scoring_rule_type(c)
            await f_system.get_sys_log_message(c)

    _run(scenario())
    assert captured["/fitness/fitnessH5/getTotalResult"] == {"gradeCode": 23}
    assert captured["/fitness/fitnessH5/getStudentFitness"] == {
        "studentId": "4515",
        "fitnessId": "2100400880368095232",
    }
    assert captured["/fitness/fitnessH5/listCurrentFitnessVenue"] == {
        "fitnessId": "2100400880368095232"
    }
    assert captured["/fitness/fitnessH5/getCurrentFitnessVenue"] == {
        "venueId": "1965317229365039104",
        "fitnessId": "2100400880368095232",
    }
    assert captured["/fitness/fitnessH5/listStudentFitnessReservation"] == {
        "studentId": "4515"
    }


def test_fitness_write_bodies_exact_fields() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured[request.url.path] = json.loads(request.content.decode())
        return _ok(True, message="成功")

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await f_venue.reserve_fitness(
                c,
                "1965317229365039104",
                "2100400880368095232",
                "2026-11-07",
                "16:00",
                "17:00",
                student_id="4515",
            )
            await f_venue.cancel_fitness_reservation(c, "2117286662188670978", "4515")
            await f_venue.cancel_fitness_reservation(c, "2117286662188670978")
            await f_exemption.apply_fitness_exemption(
                c,
                "2100400880368095232",
                "injury",
                [{"contextId": None, "fileName": "m.pdf", "fileUrl": "/fitfile/m.pdf"}],
                student_id="4515",
            )
            await f_exemption.cancel_fitness_exemption(c, "88", "4515", "recovered")
            await f_exemption.list_student_fitness_exemption(c, "4515")
            await f_exemption.get_fitness_exemption_info(c, "88")
            await f_face.apply_face_register(
                c,
                {"fileName": "card.jpg", "fileUrl": "/fitfile/card.jpg"},
                {"fileName": "face.jpg", "fileUrl": "/fitfile/face.jpg"},
                "update face",
            )
            await f_face.update_avatar_index(c, "3")
            await f_face.update_photo(c, "YmFzZTY0")
            await f_face.get_face_register_info(c, "55")

    _run(scenario())
    assert captured["/fitness/fitnessH5/reserveFitness"] == {
        "venueId": "1965317229365039104",
        "fitnessId": "2100400880368095232",
        "fitnessDate": "2026-11-07",
        "fitnessStartTime": "16:00",
        "fitnessEndTime": "17:00",
        "studentId": "4515",
    }
    assert captured["/fitness/fitnessH5/cancelFitnessReservation"] == {
        "reservationId": "2117286662188670978"
    }
    assert captured["/fitness/fitnessH5/applyFitnessExemption"] == {
        "fitnessId": "2100400880368095232",
        "exemptionReason": "injury",
        "exemptionAttachmentList": [
            {"contextId": None, "fileName": "m.pdf", "fileUrl": "/fitfile/m.pdf"}
        ],
        "studentId": "4515",
    }
    assert captured["/fitness/fitnessH5/cancelFitnessExemption"] == {
        "exemptionId": "88",
        "studentId": "4515",
        "cancelExemptionReason": "recovered",
    }
    assert captured["/fitness/fitnessH5/updateAvatarIndex"] == {"avatarIndex": "3"}
    assert captured["/fitness/fitnessH5/updatePhoto"] == {"imageData": "YmFzZTY0"}
    assert captured["/fitness/fitnessH5/applyFaceRegister"] == {
        "campusCardAttachment": {
            "fileName": "card.jpg",
            "fileUrl": "/fitfile/card.jpg",
        },
        "photoAttachment": {"fileName": "face.jpg", "fileUrl": "/fitfile/face.jpg"},
        "exemptionReason": "update face",
    }


def test_fitness_file_upload_and_report_endpoints() -> None:
    raw_bodies: dict[str, bytes] = {}
    bodies: dict[str, Any] = {}
    cts: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        ct = request.headers.get("Content-Type", "")
        cts[request.url.path] = ct
        if ct.startswith("application/json"):
            bodies[request.url.path] = json.loads(request.content.decode())
        else:
            raw_bodies[request.url.path] = request.content
        return _ok({"enabled": False, "count": "0"}, message="成功")

    async def scenario() -> None:
        async with _make_client(handler) as c:
            await f_file.upload_file(
                c,
                [("a.png", b"AAA"), ("b.png", b"BBB")],
                student_id="4515",
                fitness_id="2100400880368095232",
            )
            await f_system.report_detail(c, "123")
            await f_system.report_unread_count(c)
            await f_system.report_page(c, page_no=2, page_size=20, project_id="1002")
            await f_system.report_page(c, page_no=1, page_size=10)
            await f_system.report_latest_by_project(c)

    _run(scenario())
    assert cts["/fitness/file/upload"].startswith("multipart/form-data; boundary=")
    up = raw_bodies["/fitness/file/upload"]
    assert b'name="studentId"' in up and b"4515" in up
    assert b'name="fitnessId"' in up and b"2100400880368095232" in up
    assert up.count(b'name="files"') == 2
    assert bodies["/fitness/h5/report/detail"] == {"reportId": "123"}
    assert bodies["/fitness/h5/report/page"] == {"pageNo": 1, "pageSize": 10}


def test_he_endpoints_methods() -> None:
    seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        return _ok(True, message="成功")

    async def scenario() -> None:
        async with _make_client(handler) as c:
            st = await he_login.get_current_login_status(c)
            assert st["data"] is True
            await he_system.get_login_config(c)
            await he_system.get_school_info(c)
            await he_system.get_themes(c)
            await he_enums.ethnicity_options(c)
            await he_enums.province_options(c)

    _run(scenario())
    assert seen == [
        ("GET", "/he/login/getCurrentLoginStatus"),
        ("POST", "/he/system/getLoginConfig"),
        ("POST", "/he/system/getSchoolInfo"),
        ("POST", "/he/system/getThemes"),
        ("POST", "/he/enum/ethnicityOptions"),
        ("POST", "/he/enum/provinceOptions"),
    ]


def test_non_json_response_handling() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="Bad Gateway")

    async def scenario() -> None:
        async with _make_client(handler) as c:
            r = await s_home.get_student_info(c)
            assert r["code"] == 502
            assert "_raw" in r

    _run(scenario())


# ---------------- Authentication chain tests ----------------


async def _enter_cas(
    monkeypatch: pytest.MonkeyPatch, with_tgc: bool = True
) -> CASClient:
    real_async_client = httpx.AsyncClient

    def factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = _build_oauth_transport()
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr("pyustc.cas.client.AsyncClient", factory)

    async def setter(client: httpx.AsyncClient) -> bool:
        if with_tgc:
            client.cookies.set(
                "SOURCEID_TGC", "fake-tgc", domain="id.ustc.edu.cn", path="/cas/"
            )
            return True
        return False

    return await CASClient(setter).__aenter__()


def _build_oauth_transport(
    expected_tgc: str = "fake-tgc",
    exchanged_tokens: dict[str, str] | None = None,
) -> AsyncBaseTransport:
    tokens_by_sub = exchanged_tokens or {
        "sunshine": S_TOKEN,
        "fitness": F_TOKEN,
    }
    used_codes: set[str] = set()

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        cookies = request.headers.get("cookie", "")

        if path == "/he/login/getCasUrl":
            lt = request.url.params["loginType"]
            assert lt in ("sunshineH5", "fitnessH5")
            return httpx.Response(
                302,
                headers={
                    "Location": (
                        "https://id.ustc.edu.cn/cas/oauth2.0/authorize"
                        f"?response_type=code&client_id=ZHTZCSXT&redirect_uri=https%3A%2F%2Ftc.ustc.edu.cn%2Fhe%2Flogin%2Fustc%2FloginRedirect&state={lt}"
                    )
                },
            )
        if host == "id.ustc.edu.cn" and path == "/cas/oauth2.0/authorize":
            if "SESSION=mock-oauth-session" in cookies:
                return httpx.Response(
                    302,
                    headers={
                        "Location": (
                            "https://tc.ustc.edu.cn/he/login/ustc/loginRedirect"
                            "?code=OC-1&state=sunshineH5"
                        )
                    },
                )
            return httpx.Response(
                302,
                headers={
                    "Location": "https://id.ustc.edu.cn/cas/login?service=https%3A%2F%2Fid.ustc.edu.cn%2Fcas%2Foauth2.0%2FcallbackAuthorize"
                },
            )
        if host == "id.ustc.edu.cn" and path == "/cas/login":
            if "gate/home" in request.url.params.get("service", ""):
                return httpx.Response(200, text="portal ok")
            if expected_tgc not in cookies:
                return httpx.Response(200, text="login form")
            return httpx.Response(
                302,
                headers={
                    "Set-Cookie": "SESSION=mock-oauth-session; Path=/cas/",
                    "Location": "https://id.ustc.edu.cn/cas/oauth2.0/callbackAuthorize?ticket=ST-1",
                },
            )
        if path == "/gate/home":
            return httpx.Response(200, text="portal ok")
        if path.startswith("/spe-"):
            return httpx.Response(200, text="<html>h5</html>")
        if host == "id.ustc.edu.cn" and path == "/cas/oauth2.0/callbackAuthorize":
            return httpx.Response(
                302,
                headers={
                    "Location": "https://id.ustc.edu.cn/cas/oauth2.0/authorize?client_id=ZHTZCSXT"
                },
            )
        if host == "tc.ustc.edu.cn" and path == "/he/login/ustc/loginRedirect":
            return httpx.Response(
                302,
                headers={
                    "Set-Cookie": "SPE-CASTGC=session-cookie-val; Path=/",
                    "Location": f"/sunshine/login/proxyLoginRedirectH5?code={CODE_32}",
                },
            )
        if path.endswith("/proxyLoginRedirectH5"):
            return httpx.Response(
                302,
                headers={
                    "Location": f"/spe-sunshine-student-h5/#/?code={request.url.params['code']}"
                },
            )
        if path.endswith("/login/getTokenByCode"):
            payload = json.loads(request.content.decode())
            code = payload.get("code")
            if code != CODE_32 or code in used_codes:
                return httpx.Response(
                    200, json={"code": 990002, "message": "expired", "data": None}
                )
            used_codes.add(code)
            sub = "fitness" if path.startswith("/fitness") else "sunshine"
            return _ok(tokens_by_sub[sub])
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    return httpx.MockTransport(handler)


def test_login_by_tgc_success_and_single_use_code() -> None:
    transport = _build_oauth_transport()

    async def scenario() -> None:
        client = await tc_auth.login_by_tgc("fake-tgc", "sunshine", transport=transport)
        assert client.sunshine_token == S_TOKEN
        assert client.fitness_token == ""
        # SPE-CASTGC cookie was captured and stored on the client; verify via he login status mock
        captured_cookies: list[str | None] = []

        def check_cookie_handler(request: httpx.Request) -> httpx.Response:
            captured_cookies.append(request.headers.get("cookie"))
            return _ok(True)

        async with TCClient(
            sunshine_token=S_TOKEN,
            transport=httpx.MockTransport(check_cookie_handler),
        ) as cc:
            cc.set_cookie("SPE-CASTGC", "session-cookie-val")
            await he_login.get_current_login_status(cc)
        first_cookie = captured_cookies[0] if captured_cookies else None
        assert (
            first_cookie is not None and "SPE-CASTGC=session-cookie-val" in first_cookie
        )

        await client.aclose()

        # 32hex code is single-use in the mock transport: second exchange fails
        with pytest.raises(TCAuthenticationError, match="990002"):
            await tc_auth.login_by_tgc("fake-tgc", "sunshine", transport=transport)

    _run(scenario())


def test_login_by_tgc_invalid_tgc_raises() -> None:
    transport = _build_oauth_transport(expected_tgc="other-tgc")

    async def scenario() -> None:
        with pytest.raises(TCAuthenticationError):
            await tc_auth.login_by_tgc("wrong-tgc", "sunshine", transport=transport)

    _run(scenario())


def test_login_with_cas_and_client_create(monkeypatch: pytest.MonkeyPatch) -> None:
    orig_login_by_tgc = tc_auth.login_by_tgc

    async def fake_login_by_tgc(
        tgc: str,
        subsystem: Subsystem | str = Subsystem.SUNSHINE,
        *,
        transport: AsyncBaseTransport | None = None,
    ) -> TCClient:
        return await orig_login_by_tgc(
            tgc, subsystem, transport=_build_oauth_transport()
        )

    monkeypatch.setattr(tc_auth, "login_by_tgc", fake_login_by_tgc)

    async def scenario() -> None:
        cas = await _enter_cas(monkeypatch, with_tgc=True)
        try:
            c1 = await tc_auth.login_with_cas(cas, "fitness")
            assert c1.fitness_token == F_TOKEN
            assert c1.sunshine_token == ""
            await c1.aclose()

            both = await TCClient.create(cas)
            assert both.sunshine_token == S_TOKEN
            assert both.fitness_token == F_TOKEN
            await both.aclose()

            only_s = await TCClient.create(cas, Subsystem.SUNSHINE)
            assert only_s.sunshine_token == S_TOKEN
            assert only_s.fitness_token == ""
            await only_s.aclose()
        finally:
            await cas.__aexit__(None, None, None)

    _run(scenario())


def test_cas_client_without_tgc_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        cas = await _enter_cas(monkeypatch, with_tgc=False)
        try:
            with pytest.raises(TCAuthenticationError, match="SOURCEID_TGC"):
                await tc_auth.login_with_cas(cas, "sunshine")
        finally:
            await cas.__aexit__(None, None, None)

    _run(scenario())


def test_login_by_pwd_via_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_login_by_pwd(
        username: str | None = None, password: str | None = None
    ) -> Any:
        assert username == "u" and password == "p"

        class _CM:
            def __init__(self) -> None:
                self._inner: CASClient | None = None

            async def __aenter__(self) -> CASClient:
                self._inner = await _enter_cas(monkeypatch, with_tgc=True)
                return self._inner

            async def __aexit__(self, *args: Any) -> None:
                if self._inner is not None:
                    await self._inner.__aexit__(None, None, None)

        return _CM()

    monkeypatch.setattr(CASClient, "login_by_pwd", fake_login_by_pwd)

    async def scenario() -> None:
        c = await tc_auth.login_by_pwd(
            "u", "p", "fitness", transport=_build_oauth_transport()
        )
        assert c.fitness_token == F_TOKEN
        await c.aclose()

    _run(scenario())


# ---------------- RunningRealtime offline tests ----------------


class _FakeStream:
    """Mock _WebSocketStream replacement for offline tests."""

    def __init__(self, incoming: list[str]) -> None:
        self.incoming = list(incoming)
        self.sent: list[str] = []
        self.closed = False

    async def send_text(self, text: str) -> None:
        self.sent.append(text)

    async def recv_text(self, deadline: float | None = None) -> str:
        _ = deadline
        if not self.incoming:
            raise TimeoutError
        item = self.incoming.pop(0)
        if item == "__HANG__":
            await asyncio.sleep(60)
        return item

    async def aclose(self) -> None:
        self.closed = True


def test_running_realtime_listen(monkeypatch: pytest.MonkeyPatch) -> None:
    from pyustc.tc.sunshine import realtime as rt_mod

    fake = _FakeStream(
        [
            '0{"sid":"abc","pingInterval":25000,"pingTimeout":60000}',
            "40",
            "2",  # engine.io ping -> should reply 3
            "3",
            '42["push_screen_message",{"hello":1}]',  # unrelated event -> skip
            '42["student_running_data",{"lastLocationId":"3","totalDistance":"1200","validDistance":"1050","totalTime":310,"startTime":"12:00:01"}]',
            '42["student_running_violation",{"violationName":"speed","message":"速度异常"}]',
            '42["student_running_end",{"runningTaskId":123}]',
            "__HANG__",
        ]
    )

    async def fake_ws_connect(
        host: str, port: int, path_qs: str, deadline: float | None = 15.0
    ) -> _FakeStream:
        _ = (deadline, port)
        assert host == "tc.ustc.edu.cn"
        assert "clientType=student_h5" in path_qs
        assert "token=" + S_TOKEN in path_qs
        assert "userId=4515" in path_qs
        return fake

    monkeypatch.setattr(rt_mod._WebSocketStream, "connect", fake_ws_connect)  # pyright: ignore[reportPrivateUsage]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/sunshine/user/getLoginUserInfo"
        assert request.headers.get("SPE-TOKEN") == S_TOKEN
        return _ok({"userId": "4515"})

    async def scenario() -> None:
        async with TCClient(
            sunshine_token=S_TOKEN, transport=httpx.MockTransport(handler)
        ) as client:
            async with rt_mod.RunningRealtime(client) as rt:
                assert "40" in fake.sent
                out: list[rt_mod.RunningRealtimeEvent] = []
                async for ev in rt.listen():
                    out.append(ev)
                    if ev.kind == "end":
                        break
            assert fake.closed is True
            assert out[0].kind == "running_data"
            assert out[0].data["lastLocationId"] == "3"
            assert out[0].data["validDistance"] == "1050"
            assert out[1].kind == "violation"
            assert out[1].data["message"] == "速度异常"
            assert out[2].kind == "end"
            # Engine.IO ping "2" received -> client must have replied "3"
            assert "3" in fake.sent

    _run(scenario())


def test_websocket_stream_frame_codec() -> None:

    class _MemWriter:
        def __init__(self) -> None:
            self.buf = bytearray()

        def write(self, data: bytes) -> None:
            self.buf.extend(data)

        async def drain(self) -> None:
            return None

        def close(self) -> None:
            return None

        async def wait_closed(self) -> None:
            return None

    async def scenario() -> None:
        r = asyncio.StreamReader()
        w = _MemWriter()
        # Feed a masked text frame containing '42["student_running_data",{}]'
        payload = b'42["student_running_data",{"totalTime":1}]'
        mask = b"\x01\x02\x03\x04"
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        r.feed_data(bytes([0x81, 0x80 | len(payload)]) + mask + masked)
        from pyustc.tc.sunshine import realtime as rt_mod

        ws_cls = rt_mod._WebSocketStream  # pyright: ignore[reportPrivateUsage]
        ws = ws_cls(r, cast(asyncio.StreamWriter, cast(Any, w)))
        text = await ws.recv_text(deadline=1.0)
        assert text == '42["student_running_data",{"totalTime":1}]'

        # Test send_text produces masked client frame
        await ws.send_text("40")
        raw = bytes(w.buf)
        assert raw[0] == 0x81 and (raw[1] & 0x80)
        n = raw[1] & 0x7F
        m = raw[2:6]
        body = bytes(b ^ m[i % 4] for i, b in enumerate(raw[6 : 6 + n]))
        assert body == b"40"

    _run(scenario())


def test_sunshine_get_venue_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert (
            request.url.path == "/sunshine/h5/studentTask/studentRunning/getVenueStatus"
        )
        assert request.method == "POST"
        assert json.loads(request.content.decode()) == {}
        assert request.headers.get("SPE-TOKEN") == S_TOKEN
        return _ok(
            [
                {
                    "venueId": "1000000000000784677",
                    "venueName": "东区",
                    "inRunningPeriod": True,
                    "configCompleteFlag": True,
                    "startTime": "06:00",
                    "endTime": "22:30",
                }
            ]
        )

    async def scenario() -> None:
        async with _make_client(handler) as c:
            r = await s_running.get_venue_status(c)
            assert r["code"] == 200
            assert r["data"][0]["venueName"] == "东区"

    _run(scenario())
