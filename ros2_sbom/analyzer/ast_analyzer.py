# ============================================================
# AST 기반 Python 분석기 (은아 B — 탐지 정확도 향상)
# static_evidence_extractor.py 의 _scan_python_files 를 대체
# rule 호환: kind="keyword_match" + detail "category=..." 유지
#            kind="decode_exec" 는 finding_rules.yaml 에 이미 존재
# ============================================================
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from ros2_sbom.models.finding import EvidenceItem


# ------------------------------------------------------------
# 위험 호출 → (category, full_name) 매핑
# rule 은 category(network/subprocess/obfuscation)만 보므로
# full dotted name 을 category 로 환원한다.
# ------------------------------------------------------------
DANGEROUS_CALLS: dict[str, str] = {
    # network
    "socket.socket": "network",
    "socket.create_connection": "network",
    "requests.get": "network",
    "requests.post": "network",
    "requests.request": "network",
    "urllib.request.urlopen": "network",
    "urllib.request.Request": "network",
    "http.client.HTTPConnection": "network",
    "http.client.HTTPSConnection": "network",
    "paramiko.SSHClient": "network",
    "httpx.get": "network",
    "httpx.post": "network",
    "httpx.Client": "network",
    "aiohttp.ClientSession": "network",
    # subprocess
    "subprocess.Popen": "subprocess",
    "subprocess.run": "subprocess",
    "subprocess.call": "subprocess",
    "subprocess.check_call": "subprocess",
    "subprocess.check_output": "subprocess",
    "os.system": "subprocess",
    "os.popen": "subprocess",
    "os.execv": "subprocess",
    "os.execve": "subprocess",
    "os.spawnl": "subprocess",
    "pty.spawn": "subprocess",
    # filesystem — 지속성 확보(persistence) 및 권한 조작 패턴
    "os.chmod": "filesystem",
    "os.chown": "filesystem",
    "os.rename": "filesystem",
    "os.remove": "filesystem",
    "os.symlink": "filesystem",
    "shutil.copy": "filesystem",
    "shutil.copyfile": "filesystem",
    "shutil.move": "filesystem",
    "pathlib.Path.write_text": "filesystem",
    "pathlib.Path.write_bytes": "filesystem",
}

# 모듈 접두사로 category 를 추정 (부분 매칭 폴백)
MODULE_CATEGORY_PREFIX: dict[str, str] = {
    "socket": "network",
    "requests": "network",
    "urllib": "network",
    "http.client": "network",
    "paramiko": "network",
    "httpx": "network",
    "aiohttp": "network",
    "subprocess": "subprocess",
    "os.system": "subprocess",
    "os.popen": "subprocess",
    "pty": "subprocess",
}

# 디코딩 계열 (단독으로는 위험 아님, exec/eval 로 흐를 때만 승격)
DECODE_FUNCS = {
    "base64.b64decode",
    "base64.b64encode",
    "base64.b16decode",
    "base64.b32decode",
    "base64.a85decode",
    "codecs.decode",
    "bytes.fromhex",
    "zlib.decompress",
}
EXEC_FUNCS = {"exec", "eval", "compile"}

# subprocess 계열 호출의 문자열 인자에서 탐지할 네트워크 도구.
# os.system("curl http://...") 처럼 호출명만으로는 드러나지 않는 경로를 잡는다.
NETWORK_CMD_MARKERS = (
    "curl", "wget", "nc ", "netcat", "ssh ", "scp ",
    "ftp ", "telnet", "http://", "https://",
)

MAX_EVIDENCE_PER_FILE = 25
MAX_FILE_BYTES = 2_000_000


def _dotted_name(node: ast.AST) -> str | None:
    """ast.Attribute / ast.Name 체인을 dotted 문자열로 환원."""
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    else:
        return None
    return ".".join(reversed(parts))


class _ImportResolver(ast.NodeVisitor):
    """import 별칭을 실제 모듈 경로로 매핑. 재할당(shadowing)은 제거."""

    def __init__(self) -> None:
        # alias 이름 -> 실제 dotted 경로
        self.alias_map: dict[str, str] = {}
        # 재할당되어 신뢰 불가한 이름
        self.shadowed: set[str] = set()

    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            local = a.asname or a.name.split(".")[0]
            target = a.name
            self.alias_map[local] = target
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        for a in node.names:
            local = a.asname or a.name
            target = f"{module}.{a.name}" if module else a.name
            self.alias_map[local] = target
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        # import 로 들어온 이름이 재할당되면 신뢰 불가 (shadowing 방어)
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in self.alias_map:
                self.shadowed.add(target.id)
        self.generic_visit(node)


class _CallAnalyzer(ast.NodeVisitor):
    def __init__(self, alias_map: dict[str, str], shadowed: set[str], filepath: str):
        self.alias_map = alias_map
        self.shadowed = shadowed
        self.filepath = filepath
        self.evidence: list[EvidenceItem] = []
        # decode 결과가 담긴 변수 이름 -> lineno (데이터 흐름 추적)
        self.tainted_vars: dict[str, int] = {}

    # -- alias 를 적용해 호출의 정규 dotted name 반환 --
    def _resolve(self, call_func: ast.AST) -> str | None:
        raw = _dotted_name(call_func)
        if raw is None:
            return None
        head, _, tail = raw.partition(".")
        if head in self.shadowed:
            return None  # 재할당된 이름은 신뢰하지 않음
        if head in self.alias_map:
            base = self.alias_map[head]
            return f"{base}.{tail}" if tail else base
        return raw

    def _category_for(self, full: str) -> str | None:
        if full in DANGEROUS_CALLS:
            return DANGEROUS_CALLS[full]
        for prefix, cat in MODULE_CATEGORY_PREFIX.items():
            if full == prefix or full.startswith(prefix + "."):
                return cat
        return None

    def _lineno(self, node: ast.AST) -> int:
        return getattr(node, "lineno", 1)

    def _add(self, kind: str, detail: str, confidence: float, node: ast.AST) -> None:
        if len(self.evidence) >= MAX_EVIDENCE_PER_FILE:
            return
        self.evidence.append(EvidenceItem(
            kind=kind,
            source=f"{self.filepath}:{self._lineno(node)}",
            detail=detail,
            confidence=confidence,
        ))

    def visit_Call(self, node: ast.Call) -> None:
        full = self._resolve(node.func)
        if full:
            # 1) 위험 호출 (network / subprocess)
            category = self._category_for(full)
            if category:
                conf = 0.8
                # shell=True 가중
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        conf = 0.9
                self._add(
                    "keyword_match",
                    f"category={category} call={full}",
                    conf,
                    node,
                )

            # 1-b) subprocess 인자 문자열에 네트워크 도구가 있으면 추가 증거
            if category == "subprocess":
                self._check_command_args(node, full)

            # 2) decode → exec 데이터 흐름
            if full in EXEC_FUNCS or full.split(".")[-1] in EXEC_FUNCS:
                self._check_decode_exec(node, full)

            # 3) decode 결과를 변수에 담는 경우는 Assign 에서 추적됨
        self.generic_visit(node)

    def _check_command_args(self, node: ast.Call, full: str) -> None:
        """subprocess 호출의 문자열 인자에서 네트워크 도구 사용을 탐지."""
        parts: list[str] = []
        for arg in node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                parts.append(arg.value)
            elif isinstance(arg, (ast.List, ast.Tuple)):
                for elt in arg.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        parts.append(elt.value)
            elif isinstance(arg, ast.JoinedStr):  # f-string
                for v in arg.values:
                    if isinstance(v, ast.Constant) and isinstance(v.value, str):
                        parts.append(v.value)
        if not parts:
            return
        blob = " ".join(parts).lower()
        for marker in NETWORK_CMD_MARKERS:
            if marker in blob:
                self._add(
                    "keyword_match",
                    f"category=network call={full} cmd_marker={marker.strip()}",
                    0.75,
                    node,
                )
                return

    def _is_decode_call(self, node: ast.AST) -> bool:
        if not isinstance(node, ast.Call):
            return False
        name = self._resolve(node.func)
        if name is None:
            return False
        return name in DECODE_FUNCS or name.split(".")[-1] in {
            "b64decode", "b16decode", "b32decode", "a85decode",
            "decompress", "fromhex", "decode",
        }

    def _check_decode_exec(self, exec_node: ast.Call, exec_name: str) -> None:
        """exec/eval 인자가 decode 호출이거나 tainted 변수면 승격."""
        if not exec_node.args:
            return
        arg = exec_node.args[0]
        # 직접: exec(base64.b64decode(blob))
        if self._is_decode_call(arg):
            self._add(
                "decode_exec",
                f"decoded data passed directly to {exec_name}",
                0.9,
                exec_node,
            )
            return
        # 간접: payload = decode(); exec(payload)
        if isinstance(arg, ast.Name) and arg.id in self.tainted_vars:
            self._add(
                "decode_exec",
                f"decoded variable '{arg.id}' passed to {exec_name}",
                0.9,
                exec_node,
            )

    def visit_Assign(self, node: ast.Assign) -> None:
        # payload = base64.b64decode(...)  → payload 를 tainted 로
        if self._is_decode_call(node.value):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    self.tainted_vars[t.id] = self._lineno(node)
        # decoded = payload  (tainted 전파)
        elif isinstance(node.value, ast.Name) and node.value.id in self.tainted_vars:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    self.tainted_vars[t.id] = self.tainted_vars[node.value.id]
        self.generic_visit(node)


def scan_python_files_ast(pkg: dict[str, Any], resolve_path) -> list[EvidenceItem]:
    """
    runtime_surface.python_files 를 AST 로 분석.
    resolve_path: 기존 _resolve_surface_path 함수를 주입받아 경로 해석.
    """
    evidence: list[EvidenceItem] = []
    python_files: list[str] = pkg.get("runtime_surface", {}).get("python_files", [])

    for filepath in python_files:
        path = resolve_path(pkg, filepath)
        if path is None or not path.exists() or path.suffix == ".so":
            continue
        try:
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                evidence.append(EvidenceItem(
                    kind="oversized_source",
                    source=f"{filepath}:1",
                    detail=(
                        f"python source exceeds scan limit "
                        f"({size} bytes > {MAX_FILE_BYTES})"
                    ),
                    confidence=0.6,
                ))
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        try:
            tree = ast.parse(text)
        except SyntaxError:
            # 파싱 실패 = 난독화 가능성 (약한 신호)
            evidence.append(EvidenceItem(
                kind="scan_error",
                source=f"{filepath}:1",
                detail="python AST parse failed (possible obfuscation or syntax issue)",
                confidence=0.5,
            ))
            continue

        resolver = _ImportResolver()
        resolver.visit(tree)

        analyzer = _CallAnalyzer(resolver.alias_map, resolver.shadowed, str(filepath))
        analyzer.visit(tree)
        evidence.extend(analyzer.evidence)

    return evidence