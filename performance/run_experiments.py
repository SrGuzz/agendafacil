"""Executa os experimentos A (10 usuários) e B (30 usuários) do Desafio 3.

Para cada experimento, em condições equivalentes:
  1. recria o banco de desempenho com a mesma massa de dados (seed fixa);
  2. sobe uma instância nova da API (uvicorn, 1 worker, sem --reload);
  3. roda o Locust em modo headless por 1 minuto, com todos os usuários
     iniciados de uma vez (spawn rate = nº de usuários);
  4. encerra a API e extrai média, p95, RPS e taxa de erros do CSV do Locust.

Uso (na raiz do projeto, com o ambiente virtual ativo):
    python performance/run_experiments.py            # A e B, 1 minuto cada
    python performance/run_experiments.py --duration 15s --out ensaio-desempenho
                                                     # ensaio rápido, em outra pasta
    python performance/run_experiments.py --complementar   # experimento C (4 workers)
"""
import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "evidencias" / "desempenho"
DB_PATH = ROOT / "performance" / "perf.db"
PORT = 8001
HOST = f"http://127.0.0.1:{PORT}"
EXPERIMENTS = [("A", 10), ("B", 30)]

sys.path.insert(0, str(ROOT / "performance"))
from seed_perf import build  # noqa: E402


def wait_until_up(timeout: float = 30) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{HOST}/health", timeout=1) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("API não respondeu a tempo")


def run_experiment(name: str, users: int, duration: str, workers: int = 1) -> dict:
    seeded = build(DB_PATH)
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{DB_PATH}"}
    server_log = open(OUT_DIR / f"exp-{name}-servidor.log", "w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory",
         "--host", "127.0.0.1", "--port", str(PORT), "--workers", str(workers),
         "--no-access-log", "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=server_log, stderr=subprocess.STDOUT,
    )
    try:
        wait_until_up()
        prefix = OUT_DIR / f"exp-{name}"
        cmd = [sys.executable, "-m", "locust", "-f", str(ROOT / "performance" / "locustfile.py"),
               "--headless", "-u", str(users), "-r", str(users), "-t", duration,
               "--host", HOST, "--csv", str(prefix), "--csv-full-history",
               "--html", str(prefix) + ".html", "--only-summary", "--stop-timeout", "5"]
        print(f"\n=== Experimento {name}: {users} usuários por {duration} ({workers} worker(s)) ===")
        started = datetime.now()
        with open(str(prefix) + "-locust.log", "w", encoding="utf-8") as log:
            log.write("$ " + " ".join(cmd[1:]) + "\n\n")
            log.flush()
            subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        finished = datetime.now()
    finally:
        server.terminate()
        server.wait(timeout=15)
        server_log.close()

    with open(str(prefix) + "_stats.csv", encoding="utf-8") as f:
        row = next(r for r in csv.DictReader(f) if r["Name"] == "Aggregated")
    total = int(row["Request Count"])
    failures = int(row["Failure Count"])
    return {
        "experimento": name,
        "usuarios": users,
        "workers_uvicorn": workers,
        "duracao": duration,
        "inicio": started.isoformat(timespec="seconds"),
        "fim": finished.isoformat(timespec="seconds"),
        "agendamentos_na_base": seeded,
        "requisicoes": total,
        "falhas": failures,
        "tempo_medio_ms": round(float(row["Average Response Time"]), 2),
        "mediana_ms": float(row["Median Response Time"]),
        "p95_ms": float(row["95%"]),
        "p99_ms": float(row["99%"]),
        "max_ms": round(float(row["Max Response Time"]), 2),
        "rps": round(float(row["Requests/s"]), 2),
        "taxa_erros_pct": round(100 * failures / total, 3) if total else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", default="1m")
    parser.add_argument("--out", default=None,
                        help="pasta de saída (padrão: evidencias/desempenho). Use outra "
                             "pasta em ensaios, para não sobrescrever as evidências oficiais")
    parser.add_argument("--complementar", action="store_true",
                        help="roda só o experimento C (30 usuários, 4 workers) para "
                             "validar a melhoria proposta; não altera A e B")
    args = parser.parse_args()
    global OUT_DIR
    if args.out:
        OUT_DIR = Path(args.out).resolve()
    elif args.duration != "1m" and not args.complementar:
        parser.error("ensaios com --duration diferente de 1m precisam de --out <pasta>, "
                     "para não sobrescrever as evidências oficiais em evidencias/desempenho")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.complementar:
        result = run_experiment("C", 30, args.duration, workers=4)
        (OUT_DIR / "resultados-complementar.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    results = []
    for i, (name, users) in enumerate(EXPERIMENTS):
        if i:
            time.sleep(5)  # pequena pausa para a máquina estabilizar
        results.append(run_experiment(name, users, args.duration))
        print(json.dumps(results[-1], ensure_ascii=False, indent=2))

    environment = {
        "data": datetime.now().isoformat(timespec="seconds"),
        "sistema": platform.platform(),
        "processador": platform.processor(),
        "nucleos_logicos": os.cpu_count(),
        "python": platform.python_version(),
        "endpoint": "GET /appointments/availability?service_id={1..5}&date=2030-01-15",
        "servidor": "uvicorn, 1 worker, SQLite em arquivo",
        "gerador_de_carga": "Locust na mesma máquina, sem tempo de espera entre requisições",
    }
    (OUT_DIR / "resultados.json").write_text(
        json.dumps({"ambiente": environment, "experimentos": results}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    a, b = results
    def delta(key):
        return f"{(b[key] - a[key]) / a[key] * 100:+.1f}%" if a[key] else "n/a"
    lines = [
        "# Resultados dos experimentos de desempenho", "",
        f"Executado em {environment['data']} | {environment['sistema']} | "
        f"{environment['nucleos_logicos']} núcleos lógicos | Python {environment['python']}", "",
        f"Endpoint: `{environment['endpoint']}`", "",
        "| Métrica | Experimento A (10 usuários) | Experimento B (30 usuários) | Variação B vs A |",
        "|---|---:|---:|---:|",
        f"| Requisições totais | {a['requisicoes']} | {b['requisicoes']} | {delta('requisicoes')} |",
        f"| Tempo médio de resposta (ms) | {a['tempo_medio_ms']} | {b['tempo_medio_ms']} | {delta('tempo_medio_ms')} |",
        f"| Mediana (ms) | {a['mediana_ms']} | {b['mediana_ms']} | {delta('mediana_ms')} |",
        f"| **p95 (ms)** | {a['p95_ms']} | {b['p95_ms']} | {delta('p95_ms')} |",
        f"| p99 (ms) | {a['p99_ms']} | {b['p99_ms']} | {delta('p99_ms')} |",
        f"| Máximo (ms) | {a['max_ms']} | {b['max_ms']} | {delta('max_ms')} |",
        f"| **Requisições por segundo (RPS)** | {a['rps']} | {b['rps']} | {delta('rps')} |",
        f"| **Taxa de erros (%)** | {a['taxa_erros_pct']} | {b['taxa_erros_pct']} | - |",
        "",
    ]
    (OUT_DIR / "resultados.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
