"""Rascunho de tarefas com um modelo local (llama.cpp) e leitura de imagens (Tesseract).

Nada sai do computador. O modelo só fica na memória enquanto a janela está aberta.
"""
MODEL = "Qwen3.5-2B-Q4_K_M.gguf"  # licença Apache 2.0
MODEL_URL = "https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/main/" + MODEL
MODEL_SHA256 = "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223"
MODEL_SIZE = 1280835840

import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import secrets  # noqa: E402
import shutil  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402
from pathlib import Path  # noqa: E402

from .core import default_path  # noqa: E402

MAX_TEXT = 1500
MIN_FREE_MB = 2300
SYSTEM = """Você transforma um pedido em uma tarefa para uma pessoa com TDAH. Responda em português do Brasil.
- titulo: curto, começa com verbo. Mantenha o prazo se a pessoa disser um.
- prioridade: A se tem prazo próximo ou consequência séria, B se é importante sem pressa, C se é menor.
- passos: de 3 a 5 ações físicas e concretas, em ordem, com até 8 palavras cada. O primeiro leva menos de 2 minutos.
Use só o que a pessoa disse. Não invente datas, nomes nem detalhes."""
EXAMPLES = (
    ("preciso entregar o trabalho de história segunda",
     {"titulo": "Fazer o trabalho de história até segunda", "prioridade": "A",
      "passos": ["Abrir o enunciado do trabalho", "Escrever 3 ideias em tópicos",
                 "Pesquisar uma ideia por vez", "Escrever um parágrafo por ideia",
                 "Revisar e entregar"]}),
    ("tem uma pilha de louça na pia e não aguento olhar",
     {"titulo": "Lavar a louça da pia", "prioridade": "B",
      "passos": ["Encher a esponja de sabão", "Lavar só os copos",
                 "Lavar os pratos e talheres", "Lavar as panelas"]}),
    ("tenho que renovar a carteirinha da biblioteca, sem pressa",
     {"titulo": "Renovar a carteirinha da biblioteca", "prioridade": "C",
      "passos": ["Achar a carteirinha", "Ver no site como renovar",
                 "Separar o que pedirem", "Fazer a renovação"]}))
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["titulo", "prioridade", "passos"],
    "properties": {
        "titulo": {"type": "string", "maxLength": 80},
        "prioridade": {"enum": ["A", "B", "C"]},
        "passos": {"type": "array", "minItems": 3, "maxItems": 5,
                   "items": {"type": "string", "maxLength": 80}}}}
MARK = "@@PEDIDO@@"


class AIError(Exception):
    """Mensagem pronta para mostrar à pessoa."""


def model_path():
    return default_path().parent / "modelos" / MODEL


def missing_tools():
    needed = (("llama-server", "llama.cpp"), ("tesseract", "tesseract-ocr tesseract-ocr-por"))
    return [package for command, package in needed if not shutil.which(command)]


def has_model():
    path = model_path()
    return path.exists() and path.stat().st_size == MODEL_SIZE


def download(progress, cancelled):
    """Baixa e confere o modelo. Só o arquivo íntegro recebe o nome final."""
    path = model_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(path.parent).free < MODEL_SIZE * 1.2:
        raise AIError("Falta espaço em disco. São necessários uns 1,6 GB livres.")
    part, digest, done = path.with_suffix(".part"), hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=30) as source, part.open("wb") as out:
            while chunk := source.read(1 << 20):
                if cancelled():
                    return False
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(done / MODEL_SIZE)
        if digest.hexdigest() != MODEL_SHA256:
            raise AIError("O arquivo baixado não confere. Tente de novo mais tarde.")
        part.replace(path)
        return True
    except OSError as error:
        raise AIError("O download falhou. Confira a internet e tente de novo.") from error
    finally:
        part.unlink(missing_ok=True)


def read_image(png_path):
    try:
        result = subprocess.run(["tesseract", str(png_path), "-", "-l", "por"],
                                capture_output=True, text=True, timeout=60,
                                # com vários núcleos ele disputa com a IA e fica 10x mais lento
                                env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AIError("Não consegui ler a imagem.") from error
    lines = [" ".join(line.split()) for line in result.stdout.splitlines()]
    text = "\n".join(line for line in lines if any(c.isalnum() for c in line))
    if result.returncode or not text:
        raise AIError("Não achei texto na imagem. Letra de mão costuma não funcionar.")
    return text[:MAX_TEXT]


def clean(answer):
    """Confere o formato e tira passos vazios ou repetidos."""
    try:
        data = json.loads(answer)
        title = " ".join(data["titulo"].split())
        steps = list({s.casefold(): s for s in
                      (" ".join(p.split()) for p in data["passos"]) if s}.values())
        if not title or not steps or data["prioridade"] not in ("A", "B", "C"):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise AIError("A sugestão veio confusa. Tente escrever de outro jeito.") from error
    return {"title": title, "priority": data["prioridade"], "steps": steps}


def free_mb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) // 1024
    return MIN_FREE_MB


class Assistant:
    def __init__(self):
        """Criar na thread principal: o servidor morre junto com ela (pdeathsig)."""
        if free_mb() < MIN_FREE_MB:
            raise AIError("Pouca memória livre. Feche alguns programas e tente de novo.")
        self.cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "stepdoro"
        self.cache.mkdir(parents=True, exist_ok=True)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.key, self.lock, self.prefix = secrets.token_hex(16), threading.Lock(), None
        cores = os.cpu_count() or 2
        guard = ["setpriv", "--pdeathsig", "KILL"] if shutil.which("setpriv") else []
        self.process = subprocess.Popen(
            [*guard, "llama-server", "-m", str(model_path()), "--host", "127.0.0.1",
             "--port", str(self.port), "-c", "2048", "-t", str(max(1, cores // 2)),
             "-tb", str(cores), "-np", "1", "--no-webui", "--offline", "--reasoning", "off",
             "--slot-save-path", f"{self.cache}/"],
            env={**os.environ, "LLAMA_API_KEY": self.key},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def call(self, path, body=None, timeout=120):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    def warm_up(self):
        """Espera o modelo e deixa a instrução fixa já processada (cache em disco)."""
        with self.lock:
            if self.prefix:
                return
            limit = time.monotonic() + 60
            while True:
                try:
                    self.call("/health", timeout=2)
                    break
                except OSError as error:
                    if self.process.poll() is not None or time.monotonic() > limit:
                        raise AIError("A IA não conseguiu iniciar.") from error
                    time.sleep(0.2)
            try:
                prefix = self.template(MARK).split(MARK)[0]
                version = subprocess.run(["llama-server", "--version"], capture_output=True).stderr
                name = hashlib.sha256(prefix.encode() + MODEL_SHA256.encode() + version)
                self.saved = f"instrucao-{name.hexdigest()[:16]}.bin"
                if not (self.cache / self.saved).exists():
                    for old in self.cache.glob("instrucao-*.bin"):
                        old.unlink()
                    self.call("/completion", {"prompt": prefix, "n_predict": 0})
                    self.call("/slots/0?action=save", {"filename": self.saved})
                self.prefix = prefix
            except OSError as error:
                raise AIError("A IA parou de responder.") from error

    def template(self, text):
        messages = [{"role": "system", "content": SYSTEM}]
        for ask, reply in EXAMPLES:
            messages += [{"role": "user", "content": ask},
                         {"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)}]
        messages.append({"role": "user", "content": text})
        return self.call("/apply-template", {"messages": messages})["prompt"]

    def suggest(self, text):
        self.warm_up()
        with self.lock:
            try:
                try:
                    self.call("/slots/0?action=restore", {"filename": self.saved})
                except urllib.error.HTTPError:  # cache estragado: refaz na próxima vez
                    (self.cache / self.saved).unlink(missing_ok=True)
                answer = self.call("/completion", {
                    "prompt": self.template(text.strip()[:MAX_TEXT]), "n_predict": 220,
                    "temperature": 0.2, "cache_prompt": True, "json_schema": SCHEMA})
            except OSError as error:
                raise AIError("A IA parou de responder.") from error
        return clean(answer["content"])

    def stop(self):
        if self.process.poll() is None:
            # SIGTERM esperaria o processamento atual acabar; não há nada a salvar aqui
            self.process.kill()
            threading.Thread(target=self.process.wait, daemon=True).start()


def png_from_file(source):
    """Converte para PNG em pé e de tamanho razoável (fotos de celular)."""
    from gi.repository import GdkPixbuf
    image = GdkPixbuf.Pixbuf.new_from_file(source).apply_embedded_orientation()
    largest = max(image.get_width(), image.get_height())
    if largest > 3000:
        image = image.scale_simple(image.get_width() * 3000 // largest,
                                   image.get_height() * 3000 // largest,
                                   GdkPixbuf.InterpType.BILINEAR)
    handle, path = tempfile.mkstemp(suffix=".png")
    os.close(handle)
    image.savev(path, "png", [], [])
    return path
