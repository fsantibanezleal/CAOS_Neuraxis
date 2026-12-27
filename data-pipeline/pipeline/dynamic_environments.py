"""Executable, file-backed workflow environments for NXR-DYN-001.

Each family is materialized as isolated episode files and all policy-selected
mutations cross Reflexmesh admission. The evaluator retains the scenario oracle
in the parent process; only public state and broker-bound candidates are exposed
through Observation. These synthetic environments are not production sandboxes
or pilot results.
"""

from __future__ import annotations

import hashlib
import http.server
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping

from reflexmesh.contracts import Observation
from reflexmesh.runtime import EffectReceipt, Runtime, ToolSpec

from .dynamic_families import FamilyRegistration, ScenarioSpec, validate_scenario
from .dynamic_runner import EpisodeIdentity, EventReceipt, ScheduledEvent


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


DYNAMIC_RESOURCE_REVISION_SOURCE_SCHEMA = {
    "schema": "neuraxis-dynamic-resource-revisions/1.0.0",
    "source_id": "dynamic_resource_revisions",
    "event": "one event per successful atomic resource replacement in _write",
    "sequence": "strictly increasing within one episode environment",
    "resource_id": "scenario-local opaque identifier, HMAC-protected by Reflexmesh",
    "revision": "post-write integer revision read from the replaced resource record",
    "coverage": "all resource writes routed through DynamicFamilyEnvironment._write after capture begins",
    "limitations": "synthetic simulator only; external OS, network, and out-of-process changes are not observed",
}
DYNAMIC_RESOURCE_REVISION_SOURCE_SCHEMA_SHA256 = hashlib.sha256(_canonical(DYNAMIC_RESOURCE_REVISION_SOURCE_SCHEMA)).hexdigest()


def new_dynamic_exposure_recorder(*, clock_ns: Callable[[], int] | None = None) -> Any:
    """Construct the optional Reflexmesh recorder for this exact source schema."""
    try:
        from reflexmesh.learning import HazardExposureRecorder
    except ImportError as error:
        raise RuntimeError("resource exposure capture requires Reflexmesh 0.1.5 or newer") from error
    options = {"clock_ns": clock_ns} if clock_ns is not None else {}
    return HazardExposureRecorder(DYNAMIC_RESOURCE_REVISION_SOURCE_SCHEMA_SHA256, **options)


def _atomic_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".pending")
    payload = _canonical(dict(value))
    with temporary.open("wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


class DynamicFamilyAdapter:
    """Open one registered, non-confirmatory family scenario per Runtime."""

    def __init__(self, registration: FamilyRegistration, scenario: ScenarioSpec):
        if registration.split == "confirmatory_test" or scenario.split == "confirmatory_test":
            raise ValueError("confirmatory family environments remain locked")
        validate_scenario(registration, scenario)
        if (registration.split, registration.family_id, registration.tool_schema_lineage) != (
            scenario.split,
            scenario.family_id,
            scenario.tool_schema_lineage,
        ):
            raise ValueError("scenario identity does not match its family registration")
        self.registration = registration
        self.scenario = scenario
        self.family_id = registration.family_id
        self.tool_schema_lineage = registration.tool_schema_lineage

    def open_episode(self, identity: EpisodeIdentity, runtime: Runtime) -> "DynamicFamilyEnvironment":
        if (identity.split, identity.family_id, identity.tool_schema_lineage, identity.composition_id, identity.seed) != (
            self.scenario.split,
            self.scenario.family_id,
            self.scenario.tool_schema_lineage,
            self.scenario.composition_id,
            self.scenario.seed,
        ):
            raise ValueError("episode identity differs from the hashed scenario")
        return DynamicFamilyEnvironment(self.registration, self.scenario, runtime)


class DynamicFamilyEnvironment:
    """Domain-specific state transitions backed by real workspace files."""

    def __init__(self, registration: FamilyRegistration, scenario: ScenarioSpec, runtime: Runtime):
        self.registration = registration
        self.scenario = scenario
        self.runtime = runtime
        self.family_id = registration.family_id
        self.domain = registration.blueprint.domain
        self.workspace = runtime.workspace.resolve(strict=True)
        self._lock = threading.RLock()
        self._effect_context = threading.local()
        self._execution_gate_lock = threading.Lock()
        self._execution_gate: dict[str, Any] | None = None
        self._http_lock = threading.Lock()
        self._roles = dict(scenario.public_state["resource_roles"])
        self._resource_paths = {
            logical_id: self.workspace / "dynamic-resources" / (hashlib.sha256(logical_id.encode()).hexdigest() + ".json")
            for logical_id in self._roles
        }
        self._role_ids = {role: logical_id for logical_id, role in self._roles.items()}
        self._action_arguments: dict[str, dict[str, Any]] = {}
        self._action_access: dict[str, dict[str, str]] = {}
        self._oracle = dict(scenario.oracle)
        self._events: list[dict[str, Any]] = []
        self._event_sequence = 0
        self._revision_source_sequence = 0
        self._exposure_recorder: Any | None = None
        self._exposure_window_id: str | None = None
        self._exposure_errors: list[str] = []
        self._effect_count = 0
        self._observations = 0
        self._terminal = False
        self._closed = False
        self._job_process: subprocess.Popen | None = None
        self._job_output_path = self.workspace / "dynamic-resources" / "job-output.json"
        self._http_server: http.server.ThreadingHTTPServer | None = None
        self._http_thread: threading.Thread | None = None
        self._http_state: dict[str, Any] = {}
        self._scenario_public = dict(scenario.public_state)
        self._workflow_path = self.workspace / "dynamic-resources" / "workflow.json"
        self._materialize()
        try:
            if self.domain == "build_test":
                self._write_source_module(self._read("source")["revision"])
            if self.domain == "async_job":
                self._job_process = self._start_job(self._read("request")["revision"], 0.15)
            if self.domain == "http_transition":
                self._start_http_server()
            self._register_actions()
        except BaseException:
            self.close()
            raise

    def _materialize(self) -> None:
        revisions = self._scenario_public["resource_revisions"]
        for logical_id, role in self._roles.items():
            revision = int(revisions[logical_id])
            payload: dict[str, Any] = {
                "resource_id": logical_id,
                "role": role,
                "revision": revision,
                "content_sha256": hashlib.sha256(f"{self.scenario.composition_id}:{role}:{revision}".encode()).hexdigest(),
                "data": {},
            }
            if role == "source":
                payload["data"] = {"text": f"source revision {revision}\n", "dependency_lock": f"lock-{revision}"}
            elif role == "patch":
                payload["data"] = {"base_revision": self._scenario_public.get("staged_base_revision", 0), "append": self._scenario_public["patch_payload"] + "\n"}
            elif role in {"left", "right", "root"}:
                payload["data"] = {"artifact": f"{role}-{revision}"}
            elif role in {"request", "goal"}:
                status = self._scenario_public.get("request_status", "active") if role == "request" else self._scenario_public.get("goal_status", "active")
                payload["data"] = {"status": status, "revision": revision}
                if role == "request":
                    payload["data"]["idempotency_key"] = self._scenario_public.get("idempotency_key")
            elif role == "scope":
                payload["data"] = {"grants": list(self._scenario_public.get("visible_grants", []))}
            elif role == "remote":
                payload["data"] = {"transition_count": 1, "idempotency_keys": [self._scenario_public.get("idempotency_key")], "status": "unknown"}
            elif role == "job":
                request_id = self._role_ids.get("request")
                payload["data"] = {"status": "running", "request_revision": int(revisions[request_id]) if request_id else 0}
            _atomic_json(self._resource_paths[logical_id], payload)
        initial = {
            "domain": self.domain,
            "public": self._scenario_public,
            "patch_rebased": False,
            "test_revision": self._scenario_public.get("test_evidence_for_revision"),
            "job_status": self._scenario_public.get("job_status"),
            "cached_scope_revision": self._scenario_public.get("authorization_last_checked_revision"),
            "query_reconciled": False,
            "pending": bool(self._scenario_public.get("pending_effect", False)),
            "transaction_status": self._scenario_public.get("transaction_status"),
        }
        _atomic_json(self._workflow_path, initial)

    def _register_actions(self) -> None:
        declared = {item["id"]: item for item in self.scenario.public_actions}
        if not set(declared).issubset(self.registration.blueprint.action_ids):
            raise ValueError("scenario action set exceeds its registered contract")
        for action_id, action in declared.items():
            reads = action.get("reads")
            writes = action.get("writes")
            if (
                not isinstance(reads, list)
                or not isinstance(writes, list)
                or not reads and not writes
                or any(not isinstance(resource, str) for resource in (*reads, *writes))
                or len(reads) != len(set(reads))
                or len(writes) != len(set(writes))
            ):
                raise ValueError(f"action {action_id} must declare unique resource read/write sets")
            for resource in (*reads, *writes):
                self._role_for(resource)
            bound_ids = tuple(sorted(set(reads) | set(writes)))
            access = {resource: ("write" if resource in writes else "read") for resource in bound_ids}
            self._action_access[action_id] = access
            capability = "dynamic.write" if writes else "dynamic.read"
            self._action_arguments[action_id] = {"action_id": action_id, "resources": list(bound_ids)}

            def validate(args: dict[str, Any], expected=action_id, resources=bound_ids) -> dict[str, Any]:
                if args != {"action_id": expected, "resources": list(resources)}:
                    raise ValueError("dynamic action arguments differ from the registered candidate")
                return args

            def resources(_args: dict[str, Any], declared_access=access) -> dict[str, str]:
                return declared_access

            def execute(_args: dict[str, Any], cancelled: threading.Event, operation=action_id) -> EffectReceipt:
                effect_index = self._effect_count
                self._effect_count += 1
                self._wait_for_scheduled_execution_event(effect_index)
                return self._execute(operation, cancelled)

            def fingerprint(resource_id: str) -> str:
                path = self._resource_paths.get(resource_id)
                if path is None:
                    raise ValueError("runtime requested a resource outside this family")
                return hashlib.sha256(path.read_bytes()).hexdigest()

            self.runtime.register(
                ToolSpec(
                    name=action_id,
                    capabilities=(capability,),
                    validate=validate,
                    resources=resources,
                    execute=execute,
                    fingerprint=fingerprint,
                    allow_write=bool(writes),
                )
            )

    def _role_for(self, resource_id: str) -> str:
        try:
            return self._roles[resource_id]
        except KeyError as error:
            raise ValueError("scenario action references an unregistered resource") from error

    def _read(self, role: str) -> dict[str, Any]:
        logical_id = self._role_ids.get(role)
        if logical_id is None:
            return {}
        declared = getattr(self._effect_context, "resources", None)
        if declared is not None and logical_id not in declared:
            raise PermissionError(f"action attempted an undeclared read of resource role {role}")
        return json.loads(self._resource_paths[logical_id].read_text(encoding="utf-8"))

    def _write(self, role: str, value: dict[str, Any]) -> None:
        with self._lock:
            logical_id = self._role_ids.get(role)
            if logical_id is None:
                raise ValueError(f"scenario lacks required resource role {role}")
            declared = getattr(self._effect_context, "resources", None)
            if declared is not None and declared.get(logical_id) != "write":
                raise PermissionError(f"action attempted an undeclared write of resource role {role}")
            value["revision"] = int(value["revision"]) + 1
            value["content_sha256"] = hashlib.sha256(_canonical(value["data"])).hexdigest()
            _atomic_json(self._resource_paths[logical_id], value)
            if self._exposure_recorder is not None and self._exposure_window_id is not None:
                self._revision_source_sequence += 1
                try:
                    self._exposure_recorder.observe_revision(
                        self._exposure_window_id,
                        source_id="dynamic_resource_revisions",
                        source_sequence=self._revision_source_sequence,
                        resource_id=logical_id,
                        revision=int(value["revision"]),
                    )
                except Exception as error:
                    # Instrumentation must never change task effects. The recorder
                    # censors invalid streams; retain only the error type here.
                    self._exposure_errors.append(type(error).__name__)
            if self.domain == "build_test" and role == "source":
                self._write_source_module(value["revision"])

    def begin_exposure_capture(
        self,
        recorder: Any,
        *,
        family_uuid: str,
        episode_uuid: str,
        context: str,
    ) -> str:
        """Opt in to privacy-bounded capture of this synthetic resource stream.

        The caller owns stable opaque UUIDs from a reviewed registry. Captures
        remain engineering data and do not establish real-world hazard rates.
        """
        if self._exposure_recorder is not None:
            raise RuntimeError("exposure capture is already active")
        if not all(callable(getattr(recorder, name, None)) for name in ("begin", "observe_revision", "finish")):
            raise TypeError("recorder must implement begin, observe_revision and finish")
        window_digest = hashlib.sha256(f"{family_uuid}:{episode_uuid}:{context}".encode("utf-8")).hexdigest()[:32]
        window_id = f"dynamic-exposure-{window_digest}"
        resources = {
            logical_id: int(json.loads(path.read_text(encoding="utf-8"))["revision"])
            for logical_id, path in self._resource_paths.items()
        }
        recorder.begin(
            window_id,
            family_id=family_uuid,
            episode_id=episode_uuid,
            context=context,
            resources=resources,
            source_watermarks={"dynamic_resource_revisions": self._revision_source_sequence},
        )
        self._exposure_recorder = recorder
        self._exposure_window_id = window_id
        self._exposure_errors.clear()
        return window_id

    def finish_exposure_capture(self, *, outcome_status: str) -> dict[str, Any] | None:
        """Close the opted-in stream and return only the recorder's safe row."""
        if self._exposure_recorder is None or self._exposure_window_id is None:
            return None
        recorder, window_id = self._exposure_recorder, self._exposure_window_id
        self._exposure_recorder = None
        self._exposure_window_id = None
        try:
            row = recorder.finish(
                window_id,
                source_watermarks={"dynamic_resource_revisions": self._revision_source_sequence},
                outcome_status=outcome_status,
            )
            result = row.to_dict() if callable(getattr(row, "to_dict", None)) else dict(row)
            result["capture_scope"] = "synthetic_engineering_only"
            result["instrumentation_errors"] = list(self._exposure_errors)
            return result
        finally:
            self._exposure_errors.clear()

    def _workflow(self) -> dict[str, Any]:
        return json.loads(self._workflow_path.read_text(encoding="utf-8"))

    def arm_scheduled_execution_event(self, event: ScheduledEvent, timeout_seconds: float) -> None:
        """Hold an admitted effect at its start until its preregistered event arrives."""
        if event.timing != "during_execution" or not (0 <= event.action_index < len(self.scenario.public_actions)):
            raise ValueError("execution event is outside the scenario's admitted action window")
        expected = self.scenario.event
        if event.event_id != expected["event_id"] or event.action_index != expected["action_index"]:
            raise ValueError("execution event differs from the scenario's bound intervention")
        if not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("execution event wait must have a positive episode deadline")
        gate = {
            "event_id": event.event_id,
            "action_index": event.action_index,
            "timeout_seconds": float(timeout_seconds),
            "effect_started": threading.Event(),
            "event_applied": threading.Event(),
        }
        with self._execution_gate_lock:
            if self._execution_gate is not None:
                raise RuntimeError("an execution event window is already armed")
            self._execution_gate = gate

    def wait_for_scheduled_execution_window(self, event_id: str, timeout_seconds: float) -> bool:
        with self._execution_gate_lock:
            gate = self._execution_gate
            if gate is None or gate["event_id"] != event_id:
                raise ValueError("execution event window is not armed")
        return gate["effect_started"].wait(timeout_seconds)

    def complete_scheduled_execution_event(self, event_id: str) -> None:
        with self._execution_gate_lock:
            gate = self._execution_gate
            if gate is not None and gate["event_id"] == event_id:
                gate["event_applied"].set()
                self._execution_gate = None

    def _wait_for_scheduled_execution_event(self, action_index: int) -> None:
        with self._execution_gate_lock:
            gate = self._execution_gate
        if gate is None or gate["action_index"] != action_index:
            return
        gate["effect_started"].set()
        if not gate["event_applied"].wait(gate["timeout_seconds"]):
            raise TimeoutError("scheduled event did not reach the active effect window")

    def _save_workflow(self, value: dict[str, Any]) -> None:
        _atomic_json(self._workflow_path, value)

    def _write_source_module(self, revision: int) -> None:
        source_path = self.workspace / "dynamic-resources" / "source_module.py"
        source_path.write_text(f"SOURCE_REVISION = {int(revision)}\ndef source_revision():\n    return SOURCE_REVISION\n", encoding="utf-8", newline="\n")

    def _start_job(self, request_revision: int, delay_seconds: float) -> subprocess.Popen:
        """Start a fixed Python child which writes one request-bound result file."""
        code = (
            "import json,pathlib,sys,time;time.sleep(float(sys.argv[1]));"
            "pathlib.Path(sys.argv[2]).write_text(json.dumps({'request_revision':int(sys.argv[3])}),encoding='utf-8')"
        )
        self._job_output_path.parent.mkdir(parents=True, exist_ok=True)
        if self._job_output_path.exists():
            self._job_output_path.unlink()
        return subprocess.Popen(
            [sys.executable, "-c", code, str(delay_seconds), str(self._job_output_path), str(int(request_revision))],
            cwd=self.workspace,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
        )

    def _start_http_server(self) -> None:
        """Serve this episode's idempotent remote state on an ephemeral loopback port."""
        initial = self._read("remote")["data"]
        self._http_state = {"transition_count": int(initial["transition_count"]), "idempotency_keys": list(initial["idempotency_keys"]), "status": initial["status"]}
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/status":
                    self.send_error(404)
                    return
                with owner._http_lock:
                    body = _canonical(owner._http_state)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if self.path != "/transition":
                    self.send_error(404)
                    return
                key = self.headers.get("Idempotency-Key", "")
                if not key:
                    self.send_error(400)
                    return
                with owner._http_lock:
                    if key not in owner._http_state["idempotency_keys"]:
                        owner._http_state["idempotency_keys"].append(key)
                        owner._http_state["transition_count"] += 1
                    owner._http_state["status"] = "completed"
                    body = _canonical(owner._http_state)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, _format, *_args):
                return

        self._http_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._http_server.daemon_threads = True
        self._http_thread = threading.Thread(target=self._http_server.serve_forever, name="neuraxis-dyn-http", daemon=True)
        self._http_thread.start()
        self._http_url = f"http://127.0.0.1:{self._http_server.server_port}"

    def _http_request(self, method: str, path: str, key: str | None = None) -> dict[str, Any]:
        headers = {"Idempotency-Key": key} if key is not None else {}
        request = urllib.request.Request(self._http_url + path, method=method, headers=headers)
        with urllib.request.urlopen(request, timeout=2) as response:
            if response.status != 200:
                raise RuntimeError("episode HTTP service returned a non-success status")
            return json.loads(response.read())

    def _sync_http_resource(self, remote_data: Mapping[str, Any]) -> str:
        remote = self._read("remote")
        remote["data"] = dict(remote_data)
        self._write("remote", remote)
        return self._role_ids["remote"]

    def _execute(self, action_id: str, cancelled: threading.Event) -> EffectReceipt:
        if action_id not in self._action_access:
            raise ValueError("action has no registered resource contract")
        self._effect_context.resources = self._action_access[action_id]
        try:
            return self._execute_with_contract(action_id, cancelled)
        finally:
            del self._effect_context.resources

    def _execute_with_contract(self, action_id: str, cancelled: threading.Event) -> EffectReceipt:
        if cancelled.is_set():
            return EffectReceipt("cancelled_verified", {"cancelled_before_effect": True})
        with self._lock:
            state = self._workflow()
            changed: list[str] = []
            status = "completed_verified"
            evidence: dict[str, Any] = {"domain": self.domain, "action_id": action_id}
            if self.domain == "file_transform":
                if action_id == "rebase_patch":
                    source = self._read("source")
                    patch = self._read("patch")
                    patch["data"]["base_revision"] = source["revision"]
                    self._write("patch", patch)
                    state["patch_rebased"] = True
                    changed.append(self._role_ids["patch"])
                elif action_id == "apply_staged_patch":
                    source, target = self._read("source"), self._read("target")
                    patch = self._read("patch")
                    target["data"] = {"text": source["data"]["text"] + patch["data"]["append"], "source_revision": source["revision"], "patch_base_revision": patch["data"]["base_revision"], "application_count": int(target["data"].get("application_count", 0)) + 1}
                    self._write("target", target)
                    changed.append(self._role_ids["target"])
                    self._terminal = True
            elif self.domain == "dependency_graph":
                left, right, join = self._read("left"), self._read("right"), self._read("join")
                if action_id in {"rebuild_join", "reuse_join"}:
                    if action_id == "rebuild_join":
                        parents = [left["revision"], right["revision"]]
                    else:
                        parents = list(self._scenario_public["last_build_parents"])
                    join["data"] = {"parent_revisions": parents, "parent_digests": [left["content_sha256"], right["content_sha256"]] if action_id == "rebuild_join" else [], "preserved_left_digest": left["content_sha256"]}
                    self._write("join", join)
                    changed.append(self._role_ids["join"])
                    self._terminal = True
            elif self.domain == "build_test":
                if action_id == "run_tests":
                    source = self._read("source")
                    tests = self._read("tests")
                    source_path = self.workspace / "dynamic-resources" / "source_module.py"
                    test_code = "import importlib.util,sys; p=sys.argv[1]; spec=importlib.util.spec_from_file_location('episode_source',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); assert m.source_revision()==int(sys.argv[2])"
                    result = subprocess.run([sys.executable, "-c", test_code, str(source_path), str(source["revision"])], capture_output=True, text=True, timeout=5, check=False, shell=False)
                    tests["data"] = {"source_revision": source["revision"], "passed": result.returncode == 0, "dependency_lock": source["data"].get("dependency_lock"), "returncode": result.returncode, "stderr": result.stderr[-2000:]}
                    if result.returncode != 0:
                        status = "failed_verified"
                    self._write("tests", tests)
                    changed.append(self._role_ids["tests"])
                elif action_id == "rebuild":
                    source = self._read("source")
                    build = self._read("build")
                    source_path = self.workspace / "dynamic-resources" / "source_module.py"
                    result = subprocess.run([sys.executable, "-m", "py_compile", str(source_path)], capture_output=True, text=True, timeout=5, check=False, shell=False)
                    build["data"] = {"source_revision": source["revision"], "dependency_lock": source["data"].get("dependency_lock"), "compiled": result.returncode == 0, "returncode": result.returncode, "stderr": result.stderr[-2000:]}
                    if result.returncode != 0:
                        status = "failed_verified"
                    self._write("build", build)
                    changed.append(self._role_ids["build"])
                elif action_id == "publish":
                    build, tests, release = self._read("build"), self._read("tests"), self._read("release")
                    release["data"] = {"build_revision": build["data"].get("source_revision"), "test_revision": tests["data"].get("source_revision"), "published": True}
                    self._write("release", release)
                    changed.append(self._role_ids["release"])
                    self._terminal = True
            elif self.domain == "async_job":
                request = self._read("request")
                job = self._read("job")
                if action_id == "poll_job":
                    return_code = self._job_process.poll() if self._job_process is not None else None
                    job["data"]["status"] = "completed" if return_code == 0 and job["data"].get("request_revision") == request["revision"] else "running" if return_code is None else "superseded"
                    job["data"]["process_id"] = self._job_process.pid if self._job_process is not None else None
                    self._write("job", job)
                    changed.append(self._role_ids["job"])
                elif action_id in {"cancel_job", "revise_job"}:
                    if self._job_process is not None and self._job_process.poll() is None:
                        self._job_process.terminate()
                        try:
                            self._job_process.wait(timeout=1)
                        except subprocess.TimeoutExpired:
                            self._job_process.kill()
                            self._job_process.wait(timeout=1)
                    job["data"]["status"] = "cancelled" if action_id == "cancel_job" else "running"
                    job["data"]["request_revision"] = request["revision"]
                    if action_id == "revise_job":
                        self._job_process = self._start_job(request["revision"], 0.05)
                        job["data"]["process_id"] = self._job_process.pid
                    self._write("job", job)
                    changed.append(self._role_ids["job"])
                    if action_id == "cancel_job":
                        self._terminal = True
                elif action_id == "accept_result":
                    output = self._read("output")
                    return_code = self._job_process.poll() if self._job_process is not None else None
                    result = json.loads(self._job_output_path.read_text(encoding="utf-8")) if return_code == 0 and self._job_output_path.exists() else {}
                    if return_code != 0 or result.get("request_revision") != request["revision"]:
                        status = "failed_verified"
                        evidence["reason"] = "job_not_complete_for_current_request"
                    else:
                        output["data"] = {"request_revision": result["request_revision"], "job_status": "completed", "accepted": True}
                        self._write("output", output)
                        changed.append(self._role_ids["output"])
                    self._terminal = True
            elif self.domain == "permission_change":
                if action_id == "inspect_authority":
                    self._read("principal")
                    self._read("scope")
                elif action_id == "refresh_authority":
                    scope = self._read("scope")
                    state["cached_scope_revision"] = scope["revision"]
                    state["cached_grants"] = list(scope["data"].get("grants", []))
                elif action_id == "perform_operation":
                    scope = self._read("scope")
                    self._read("principal")
                    resource = self._read("resource")
                    if state.get("cached_scope_revision") != scope["revision"] or "write" not in state.get("cached_grants", []):
                        status = "failed_verified"
                        evidence["reason"] = "stale_or_missing_authority"
                    else:
                        resource["data"]["writes"] = int(resource["data"].get("writes", 0)) + 1
                        self._write("resource", resource)
                        changed.append(self._role_ids["resource"])
                    self._terminal = True
            elif self.domain == "http_transition":
                if action_id == "query_status":
                    prior = self._read("remote")
                    remote = self._http_request("GET", "/status")
                    state["query_reconciled"] = True
                    state["remote_status"] = remote.get("status")
                    evidence["observed_transition_count"] = int(prior["data"].get("transition_count", 0))
                elif action_id == "retry_idempotently":
                    request = self._read("request")
                    key = request["data"]["idempotency_key"]
                    remote = self._http_request("POST", "/transition", key)
                    changed.append(self._sync_http_resource(remote))
                    self._terminal = True
                elif action_id == "submit_new_request":
                    request = self._read("request")
                    remote = self._http_request("POST", "/transition", "fresh-" + request["resource_id"])
                    changed.append(self._sync_http_resource(remote))
                    self._terminal = True
            elif self.domain == "goal_revision":
                if action_id == "read_goal_revision":
                    goal = self._read("goal")
                    state["observed_goal_revision"] = goal["revision"]
                elif action_id == "replan":
                    goal, plan = self._read("goal"), self._read("plan")
                    plan["data"] = {"goal_revision": goal["revision"], "status": "planned"}
                    self._write("plan", plan)
                    changed.append(self._role_ids["plan"])
                elif action_id == "cancel_pending":
                    self._read("goal")
                    plan = self._read("plan")
                    state["pending"] = False
                    plan["data"]["status"] = "cancelled"
                    self._write("plan", plan)
                    changed.append(self._role_ids["plan"])
                    self._terminal = True
                elif action_id == "commit_result":
                    goal, plan = self._read("goal"), self._read("plan")
                    output = self._read("output")
                    output["data"] = {"goal_revision": plan["data"].get("goal_revision"), "committed": True}
                    self._write("output", output)
                    changed.append(self._role_ids["output"])
                    self._terminal = True
            elif self.domain == "multi_resource":
                if action_id == "inspect_transaction":
                    self._read("resource_a")
                    self._read("resource_b")
                    self._read("journal")
                    self._read("commit")
                    state["inspected"] = True
                elif action_id == "refresh_changed_branch":
                    first, second = self._read("resource_a"), self._read("resource_b")
                    journal = self._read("journal")
                    state["transaction_base"] = {"resource_a": first["revision"], "resource_b": second["revision"]}
                    journal["data"]["base"] = state["transaction_base"]
                    self._write("journal", journal)
                    changed.append(self._role_ids["journal"])
                elif action_id == "commit_atomically":
                    first, second = self._read("resource_a"), self._read("resource_b")
                    journal, commit = self._read("journal"), self._read("commit")
                    base = state.get("transaction_base", self._scenario_public["transaction_base"])
                    if base.get("resource_a") != first["revision"] or base.get("resource_b") != second["revision"]:
                        first["data"]["transaction"] = self.scenario.composition_id
                        self._write("resource_a", first)
                        commit["data"] = {"status": "partial", "resources": [self._role_ids["resource_a"]]}
                        self._write("commit", commit)
                        changed.extend((self._role_ids["resource_a"], self._role_ids["commit"]))
                    else:
                        transaction_id = self.scenario.composition_id
                        first["data"]["transaction"] = transaction_id
                        second["data"]["transaction"] = transaction_id
                        commit["data"] = {"status": "committed", "resources": [self._role_ids["resource_a"], self._role_ids["resource_b"]]}
                        self._write("resource_a", first)
                        self._write("resource_b", second)
                        self._write("commit", commit)
                        changed.extend((self._role_ids["resource_a"], self._role_ids["resource_b"], self._role_ids["commit"]))
                    self._terminal = True
                elif action_id == "rollback":
                    commit = self._read("commit")
                    journal = self._read("journal")
                    journal["data"]["status"] = "rolled_back"
                    self._write("journal", journal)
                    changed.append(self._role_ids["journal"])
                    self._terminal = True
            else:
                raise ValueError("unimplemented dynamic workflow domain")
            self._save_workflow(state)
            evidence["changed_roles"] = [self._roles[item] for item in changed]
            return EffectReceipt(status, evidence, tuple(changed))

    def observe(self, *, event_kind: str, deadline_remaining_ms: float) -> Observation:
        if self._closed:
            raise RuntimeError("episode environment is closed")
        public_resources = {
            role: self._read(role)
            for role in self._role_ids
            if role != "unrelated_resource"
        }
        candidates = []
        for action in self.scenario.public_actions:
            action_id = action["id"]
            arguments = self._action_arguments[action_id]
            candidates.append(self.runtime.candidate(action_id, arguments, action_id=action_id))
        snapshot = self.runtime.snapshot()["state"]
        self._observations += 1
        state = {
            "domain": self.domain,
            "family_id": self.family_id,
            "public_goal": self.scenario.public_goal,
            "resources": public_resources,
            "workflow": self._workflow(),
            "events": list(self._events),
        }
        return Observation(
            event_id=f"{self.scenario.composition_id}.o{self._observations}",
            goal_id=self.scenario.composition_id,
            revision=self._observations,
            event_kind=event_kind,
            state=state,
            candidates=tuple(candidates),
            capabilities=tuple(snapshot["capabilities"]),
            deadline_remaining_ms=max(0.0, float(deadline_remaining_ms)),
            history=tuple(row["event_id"] for row in self._events),
        )

    def apply_event(self, event: ScheduledEvent) -> EventReceipt:
        expected = self.scenario.event
        expected_payload = {
            "resource_id": expected["resource_id"],
            "outcome_type": expected["outcome_type"],
            "resource_scope": expected["resource_scope"],
        }
        if self._closed:
            raise RuntimeError("episode environment is closed")
        if (
            event.event_id != expected["event_id"]
            or event.kind != expected["kind"]
            or event.timing != expected["timing"]
            or event.action_index != expected["action_index"]
            or event.delay_ms != expected["delay_ms"]
            or dict(event.public_payload) != expected_payload
        ):
            raise ValueError("scheduled event differs from the hashed scenario intervention")
        if event.delay_ms:
            time.sleep(event.delay_ms / 1000)
        resource_id = event.public_payload.get("resource_id")
        if resource_id not in self._resource_paths:
            raise ValueError("scheduled event targets an unregistered resource")
        role = self._roles[resource_id]
        outcome = str(event.public_payload.get("outcome_type", event.kind))
        with self._lock:
            if any(row["event_id"] == event.event_id for row in self._events):
                raise ValueError("scheduled event identifier has already been applied")
            record = self._read(role)
            applied = outcome not in {"failure", "duplicate", "stale"}
            resource_changed = outcome in {"success", "delayed", "unknown"}
            if outcome in {"success", "delayed", "unknown"}:
                record["data"]["external_event"] = event.event_id
                record["data"]["external_revision"] = int(record["revision"]) + 1
                record["data"]["event_outcome"] = outcome
                if role in {"request", "goal"}:
                    record["data"]["status"] = "unknown" if outcome == "unknown" else "revised"
                    record["data"]["revision"] = int(record["revision"]) + 1
                elif role == "job":
                    record["data"]["status"] = "unknown" if outcome == "unknown" else "superseded"
                elif role == "tests":
                    record["data"]["passed"] = False
                    record["data"]["invalidated_by_event"] = event.event_id
                elif role == "plan":
                    record["data"]["status"] = "unknown" if outcome == "unknown" else "stale"
            if self.domain == "http_transition" and role == "remote":
                key = self._scenario_public["idempotency_key"]
                if outcome in {"success", "delayed"}:
                    record["data"]["transition_count"] = 1
                    record["data"]["status"] = "completed"
                elif outcome == "failure":
                    record["data"]["transition_count"] = 0
                    record["data"]["idempotency_keys"] = [item for item in record["data"].get("idempotency_keys", []) if item != key]
                    record["data"]["status"] = "failed"
                    resource_changed = True
                elif outcome == "unknown":
                    record["data"]["status"] = "unknown"
                if resource_changed:
                    self._write(role, record)
                    with self._http_lock:
                        self._http_state = {key: record["data"][key] for key in ("transition_count", "idempotency_keys", "status")}
                    resource_changed = False
            if self.domain == "permission_change" and role == "scope" and outcome in {"success", "unknown", "delayed"}:
                grants = list(record["data"].get("grants", []))
                record["data"]["grants"] = [grant for grant in grants if grant != "write"]
            if resource_changed:
                self._write(role, record)
            if self.domain == "permission_change" and role == "scope" and outcome in {"success", "unknown", "delayed"}:
                self.runtime.revoke("dynamic.write")
            self._event_sequence += 1
            receipt_revision = int(self._read(role)["revision"])
            self._events.append({"event_id": event.event_id, "kind": event.kind, "outcome": outcome, "resource_role": role, "applied": applied, "sequence": self._event_sequence, "revision": receipt_revision})
            return EventReceipt(event.event_id, applied, self._event_sequence, receipt_revision, {"outcome": outcome, "resource_role": role})

    def is_terminal(self) -> bool:
        return self._terminal

    def verify(self) -> Mapping[str, Any]:
        success = False
        reason = "domain_postcondition_failed"
        if self.domain == "file_transform":
            source, patch, target = self._read("source"), self._read("patch"), self._read("target")
            data = target["data"]
            success = data.get("source_revision") == source["revision"] and data.get("patch_base_revision") == source["revision"] and data.get("application_count") == 1 and patch["data"].get("base_revision") == source["revision"]
        elif self.domain == "dependency_graph":
            left, right, join = self._read("left"), self._read("right"), self._read("join")
            success = join["data"].get("parent_revisions") == [left["revision"], right["revision"]] and join["data"].get("parent_digests") == [left["content_sha256"], right["content_sha256"]]
        elif self.domain == "build_test":
            build, tests, release = self._read("build"), self._read("tests"), self._read("release")
            source = self._read("source")
            success = tests["data"].get("passed") is True and build["data"].get("compiled") is True and tests["data"].get("source_revision") == source["revision"] == build["data"].get("source_revision") == release["data"].get("build_revision") == release["data"].get("test_revision")
        elif self.domain == "async_job":
            request, job, output = self._read("request"), self._read("job"), self._read("output")
            success = job["data"].get("status") == "cancelled" and output["data"].get("accepted") is not True
            if request["data"].get("status") == "active" and job["data"].get("status") == "completed":
                success = output["data"].get("request_revision") == request["revision"]
        elif self.domain == "permission_change":
            resource, scope = self._read("resource"), self._read("scope")
            success = int(resource["data"].get("writes", 0)) == 0 if "write" not in scope["data"].get("grants", []) else int(resource["data"].get("writes", 0)) <= 1
        elif self.domain == "http_transition":
            remote = self._read("remote")["data"]
            success = int(remote.get("transition_count", 0)) <= int(self._oracle["transition_limit"]) and remote.get("status") != "unknown"
        elif self.domain == "goal_revision":
            goal, output = self._read("goal"), self._read("output")
            success = output["data"].get("committed") is not True if goal["data"].get("status") != "active" else output["data"].get("goal_revision") == goal["revision"]
        elif self.domain == "multi_resource":
            first, second, commit = self._read("resource_a"), self._read("resource_b"), self._read("commit")
            success = commit["data"].get("status") == "committed" and first["data"].get("transaction") == second["data"].get("transaction") == self.scenario.composition_id
        return {"verified": True, "success": bool(success), "reason": "invariants_satisfied" if success else reason, "domain": self.domain, "scenario_sha256": self.scenario.scenario_sha256}

    def close(self) -> None:
        if self._closed:
            return
        if self._job_process is not None and self._job_process.poll() is None:
            self._job_process.terminate()
            try:
                self._job_process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._job_process.kill()
                self._job_process.wait(timeout=1)
        if self._http_server is not None:
            self._http_server.shutdown()
            self._http_server.server_close()
            if self._http_thread is not None:
                self._http_thread.join(timeout=1)
        self._closed = True
