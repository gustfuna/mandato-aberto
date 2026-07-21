"""
Calcula a média de dias trabalhados dos deputados federais em um ano,
usando a API pública de Dados Abertos da Câmara dos Deputados.

Documentação oficial: https://dadosabertos.camara.leg.br/swagger/api.html

Uso:
    python media_dias_deputados.py              # usa o ano atual
    python media_dias_deputados.py 2024         # especifica o ano
    python media_dias_deputados.py 2024 10      # testa com 10 deputados
"""

import requests
import sys
import time
from datetime import datetime
from collections import defaultdict

BASE_URL = "https://dadosabertos.camara.leg.br/api/v2"
ANO      = int(sys.argv[1]) if len(sys.argv) > 1 else datetime.now().year
LIMITE   = int(sys.argv[2]) if len(sys.argv) > 2 else None  

PAUSA = 0.3  

HEADERS = {
    "User-Agent": "Mozilla/5.0 (pesquisa-dados-abertos-camara)",
    "Accept": "application/json",
}


def get(url, params=None, tentativas=3):
    """GET com retry automático em caso de falha."""
    for i in range(tentativas):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=20)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.RequestException as e:
            espera = 3 * (i + 1)
            if i < tentativas - 1:
                print(f"\n  ⚠ Erro ({e}). Aguardando {espera}s...")
                time.sleep(espera)
            else:
                print(f"\n  ✗ Falha definitiva: {e}")
                return None


def buscar_deputados():
    
    print("Buscando lista de deputados...")
    deputados = []
    pagina = 1
    while True:
        dados = get(f"{BASE_URL}/deputados", params={
            "ordem": "ASC", "ordenarPor": "nome",
            "itens": 100, "pagina": pagina,
        })
        if not dados or not dados.get("dados"):
            break
        deputados.extend(dados["dados"])
        links = {lnk["rel"]: lnk["href"] for lnk in dados.get("links", [])}
        if "next" not in links:
            break
        pagina += 1
    print(f"  -> {len(deputados)} deputados encontrados.\n")
    return deputados


def buscar_dias_com_atividade(dep_id, ano):

    dias = set()

    for endpoint, campo_data in [
        ("votacoes",  "dataHoraVoto"),
        ("discursos", "dataHoraInicio"),
    ]:
        pagina = 1
        while True:
            dados = get(f"{BASE_URL}/deputados/{dep_id}/{endpoint}", params={
                "dataInicio": f"{ano}-01-01",
                "dataFim":    f"{ano}-12-31",
                "itens": 100, "pagina": pagina,
            })
            if not dados or not dados.get("dados"):
                break
            for item in dados["dados"]:
                data = (item.get(campo_data) or "")[:10]
                if data:
                    dias.add(data)
            links = {lnk["rel"]: lnk["href"] for lnk in dados.get("links", [])}
            if "next" not in links:
                break
            pagina += 1
            time.sleep(PAUSA)

    return len(dias)


def main():
    print(f"\n{'='*58}")
    print(f"  Dias trabalhados — Deputados Federais — {ANO}")
    print(f"{'='*58}\n")

    deputados = buscar_deputados()
    if LIMITE:
        deputados = deputados[:LIMITE]
        print(f"Modo teste: processando apenas {LIMITE} deputado(s).\n")

    resultados = []
    total = len(deputados)

    for i, dep in enumerate(deputados, 1):
        nome    = dep.get("nome", "Desconhecido")
        dep_id  = dep.get("id")
        partido = dep.get("siglaPartido", "?")
        uf      = dep.get("siglaUf", "?")

        print(f"[{i:>3}/{total}] {nome:<45} ({partido}-{uf}) ...", end=" ", flush=True)
        dias = buscar_dias_com_atividade(dep_id, ANO)
        resultados.append({"id": dep_id, "nome": nome, "partido": partido, "uf": uf, "dias": dias})
        print(f"{dias:>3} dias")
        time.sleep(PAUSA)

    if not resultados:
        print("\nNenhum resultado obtido.")
        return

    # Estatísticas
    media  = sum(r["dias"] for r in resultados) / len(resultados)
    maximo = max(resultados, key=lambda x: x["dias"])
    minimo = min(resultados, key=lambda x: x["dias"])

    por_partido = defaultdict(list)
    por_uf      = defaultdict(list)
    for r in resultados:
        por_partido[r["partido"]].append(r["dias"])
        por_uf[r["uf"]].append(r["dias"])

    rank_partido = sorted({p: sum(v)/len(v) for p, v in por_partido.items()}.items(), key=lambda x: -x[1])
    rank_uf      = sorted({u: sum(v)/len(v) for u, v in por_uf.items()}.items(),      key=lambda x: -x[1])

    print(f"\n{'='*58}")
    print(f"  RESULTADO FINAL — {ANO}")
    print(f"{'='*58}")
    print(f"  Deputados analisados : {len(resultados)}")
    print(f"  Media geral          : {media:.1f} dias com atividade registrada")
    print(f"  Mais ativo           : {maximo['nome']} ({maximo['partido']}-{maximo['uf']}) — {maximo['dias']} dias")
    print(f"  Menos ativo          : {minimo['nome']} ({minimo['partido']}-{minimo['uf']}) — {minimo['dias']} dias")

    print(f"\n  Media por partido (top 10):")
    for partido, med in rank_partido[:10]:
        bar = "=" * int(med / 2)
        print(f"    {partido:<10} {med:5.1f} dias  {bar}")

    print(f"\n  Media por UF (top 10):")
    for uf, med in rank_uf[:10]:
        print(f"    {uf:<6} {med:5.1f} dias")

    # Salvar CSV
    arquivo = f"resultado_dias_{ANO}.csv"
    with open(arquivo, "w", encoding="utf-8") as f:
        f.write("id,nome,partido,uf,dias_com_atividade\n")
        for r in sorted(resultados, key=lambda x: -x["dias"]):
            f.write(f"{r['id']},{r['nome'].replace(',', ' ')},{r['partido']},{r['uf']},{r['dias']}\n")

    print(f"\n  CSV salvo em: {arquivo}")
    print(f"{'='*58}\n")


if __name__ == "__main__":
    main()