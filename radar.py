#!/usr/bin/env python3
"""
Radar de notícias da FMC.

Executar no terminal:
    python3 radar.py recolher     recolhe as notícias novas e guarda-as em dados/noticias.csv
    python3 radar.py semanal      prepara o resumo da semana anterior (só à segunda-feira,
                                  ou sempre, com --forcar)

O que faz:
    1. Lê os feeds RSS das fontes de fontes.csv (Público e ECO) e
       guarda as notícias cujo título ou resumo tenha alguma das palavras de um tema
       de temas.csv. Cada notícia fica no primeiro tema que corresponder.
    2. Procura menções à FMC em toda a imprensa em português, através da API
       pública do GDELT (gdeltproject.org).
    3. Se houver menções novas, prepara um aviso (mencoes.md), que o workflow
       publica numa Issue.
    4. À segunda-feira, prepara o resumo da semana anterior (semanal.md), por tema.

Os problemas ficam em erros.txt; o workflow do GitHub lê esse ficheiro, marca a
execução como falhada e abre uma Issue de aviso. Uma fonte que falhe não impede
as outras.
"""

import csv
import datetime
import email.utils
import html
import os
import re
import sys
import time
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import requests
from defusedxml import ElementTree

FUSO = ZoneInfo("Europe/Lisbon")
FICHEIRO_TEMAS = "temas.csv"
FICHEIRO_FONTES = "fontes.csv"
FICHEIRO_NOTICIAS = os.path.join("dados", "noticias.csv")
FICHEIRO_ERROS = "erros.txt"
COLUNAS = ["data", "hora", "tema", "fonte", "titulo", "ligacao"]

TEMA_MENCOES = "Menções à FMC"
PESQUISA_GDELT = '"Mestre Casais"'
URL_GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
URL_REPOSITORIO = "https://github.com/fmestrecasais/Radar"

CABECALHOS = {"User-Agent": "FMC-Radar/1.0 (+https://github.com/fmestrecasais)"}
LIMITE_BYTES = 5_000_000      # um feed maior do que isto é ignorado
MAX_POR_TEMA = 15             # notícias por tema no resumo semanal
ATOM = "{http://www.w3.org/2005/Atom}"
FEEDBURNER = "{http://rssnamespace.org/feedburner/ext/1.0}"

ERROS = []


def registar_erro(mensagem):
    print(f"  [erro] {mensagem}")
    if mensagem not in ERROS:
        ERROS.append(mensagem)


def escrever_erros():
    if ERROS:
        with open(FICHEIRO_ERROS, "w", encoding="utf-8") as f:
            f.write("\n".join(ERROS) + "\n")


# ── Configuração ─────────────────────────────────────────────────────────────

def ler_csv(caminho):
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def normalizar(texto):
    """Minúsculas, sem acentos e com os espaços simplificados (para comparar palavras)."""
    sem_acentos = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acentos.lower().split())


def _lista_de_palavras(texto):
    return [p.strip() for p in (texto or "").split("|") if p.strip()]


def _padrao(palavras):
    """Expressão regular com as palavras, cada uma inteira; None se não houver palavras."""
    if not palavras:
        return None
    alternativas = "|".join(re.escape(normalizar(p)) for p in palavras)
    return re.compile(rf"(?<!\w)(?:{alternativas})(?!\w)")


def ler_temas(caminho=FICHEIRO_TEMAS):
    """
    [(tema, padrão do título e do resumo, padrão só do título)] pela ordem do
    ficheiro. As palavras de "palavras" contam no título e no resumo; as de
    "palavras_so_no_titulo" (palavras comuns) só no título.
    """
    temas = []
    for numero, linha in enumerate(ler_csv(caminho), start=2):
        tema = (linha.get("tema") or "").strip()
        palavras = _lista_de_palavras(linha.get("palavras"))
        so_no_titulo = _lista_de_palavras(linha.get("palavras_so_no_titulo"))
        if not tema or not (palavras or so_no_titulo):
            registar_erro(f"temas.csv: a linha {numero} não tem tema ou palavras e foi ignorada.")
            continue
        temas.append((tema, _padrao(palavras), _padrao(so_no_titulo)))
    return temas


def classificar(temas, titulo, resumo=""):
    """
    Primeiro tema com uma das palavras no título ou no resumo, ou uma das
    palavras "só no título" no título; None se nenhum. O título e o resumo
    são vistos em separado, para uma expressão não juntar o fim de um ao
    início do outro.
    """
    titulo, resumo = normalizar(titulo or ""), normalizar(resumo or "")
    for tema, padrao, padrao_titulo in temas:
        if padrao and (padrao.search(titulo) or padrao.search(resumo)):
            return tema
        if padrao_titulo and padrao_titulo.search(titulo):
            return tema
    return None


# ── Leitura das fontes ───────────────────────────────────────────────────────

def _texto(elemento):
    return (elemento.text or "").strip() if elemento is not None else ""


def limpar_html(texto):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", texto or "")).split())


def _momento(texto):
    """Data de um feed (RSS ou Atom) -> data e hora em Lisboa; None se não for possível."""
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        momento = email.utils.parsedate_to_datetime(texto)  # RSS: "Mon, 07 Dec 2026 20:53:36 +0000"
    except (TypeError, ValueError):
        try:
            momento = datetime.datetime.fromisoformat(texto.replace("Z", "+00:00"))  # Atom
        except ValueError:
            return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=datetime.UTC)
    return momento.astimezone(FUSO)


def ler_feed(conteudo):
    """Notícias de um feed RSS 2.0 ou Atom: [{titulo, ligacao, resumo, momento}]."""
    raiz = ElementTree.fromstring(conteudo)
    noticias = []
    for item in raiz.iter("item"):
        ligacao = _texto(item.find(f"{FEEDBURNER}origLink")) or _texto(item.find("link"))
        noticias.append({"titulo": limpar_html(_texto(item.find("title"))), "ligacao": ligacao,
                         "resumo": limpar_html(_texto(item.find("description"))),
                         "momento": _momento(_texto(item.find("pubDate")))})
    for entrada in raiz.iter(f"{ATOM}entry"):
        link = entrada.find(f"{ATOM}link[@rel='alternate']")
        if link is None:
            link = entrada.find(f"{ATOM}link")
        noticias.append({"titulo": limpar_html(_texto(entrada.find(f"{ATOM}title"))),
                         "ligacao": link.get("href", "") if link is not None else "",
                         "resumo": limpar_html(_texto(entrada.find(f"{ATOM}summary"))),
                         "momento": _momento(_texto(entrada.find(f"{ATOM}published"))
                                             or _texto(entrada.find(f"{ATOM}updated")))})
    return [n for n in noticias if n["titulo"] and n["ligacao"]]


def descarregar(url, **params):
    resposta = requests.get(url, params=params or None, headers=CABECALHOS, timeout=30)
    resposta.raise_for_status()
    if len(resposta.content) > LIMITE_BYTES:
        raise RuntimeError(f"resposta com mais de {LIMITE_BYTES // 1_000_000} MB")
    return resposta


class GdeltOcupado(Exception):
    """O GDELT recusou o pedido por excesso de pedidos (erro 429)."""


ESPERAS_GDELT = (10, 30)  # segundos entre tentativas quando o GDELT responde 429


def mencoes_gdelt(dias=3):
    """
    Menções à FMC na imprensa em português (API pública do GDELT).

    O GDELT limita os pedidos por endereço, e os servidores do GitHub são
    partilhados, por isso o erro 429 (pedidos a mais) é frequente. Tenta mais
    duas vezes e, se continuar, levanta GdeltOcupado.
    """
    for espera in (*ESPERAS_GDELT, None):
        try:
            resposta = descarregar(URL_GDELT, query=f"{PESQUISA_GDELT} sourcelang:portuguese", mode="artlist",
                                   format="json", maxrecords="100", timespan=f"{dias}d", sort="datedesc")
            break
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 429:
                raise
            if espera is None:
                raise GdeltOcupado("o GDELT recusou o pedido por excesso de pedidos (429)") from e
            time.sleep(espera)
    try:
        artigos = resposta.json().get("articles", [])
    except ValueError as e:  # o GDELT responde em texto quando a pesquisa é inválida
        raise RuntimeError(f"resposta inesperada do GDELT: {resposta.text[:150]}") from e
    noticias = []
    for artigo in artigos:
        try:
            momento = datetime.datetime.strptime(artigo["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
        except (KeyError, ValueError):
            momento = None
        noticias.append({"titulo": " ".join(str(artigo.get("title", "")).split()), "ligacao": artigo.get("url", ""),
                         "resumo": "", "fonte": artigo.get("domain", "GDELT"),
                         "momento": momento.astimezone(FUSO) if momento else None})
    return [n for n in noticias if n["titulo"] and n["ligacao"]]


# ── Registo (dados/noticias.csv) ─────────────────────────────────────────────

PARAMETROS_DE_RASTREIO = re.compile(r"^(utm_|fbclid$|gclid$|mc_)")


def chave_ligacao(url):
    """Ligação sem parâmetros de rastreio, para reconhecer a mesma notícia."""
    partes = urlsplit(url.strip())
    consulta = [(k, v) for k, v in parse_qsl(partes.query) if not PARAMETROS_DE_RASTREIO.match(k)]
    return urlunsplit((partes.scheme.lower(), partes.netloc.lower(), partes.path.rstrip("/"), urlencode(consulta), ""))


def ler_registo():
    return ler_csv(FICHEIRO_NOTICIAS)


def escrever_registo(linhas):
    linhas = sorted(linhas, key=lambda n: (n["data"], n["hora"], n["tema"], n["titulo"]))
    os.makedirs(os.path.dirname(FICHEIRO_NOTICIAS), exist_ok=True)
    with open(FICHEIRO_NOTICIAS, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows({k: linha.get(k, "") for k in COLUNAS} for linha in linhas)


def juntar(registo, novas_noticias, agora):
    """Acrescenta ao registo as notícias que ainda não lá estão. Devolve (registo, novas)."""
    vistas = {chave_ligacao(n["ligacao"]) for n in registo}
    titulos = {(n["fonte"], normalizar(n["titulo"])) for n in registo}
    novas = []
    for n in novas_noticias:
        chave, titulo = chave_ligacao(n["ligacao"]), (n["fonte"], normalizar(n["titulo"]))
        if chave in vistas or titulo in titulos:
            continue
        vistas.add(chave)
        titulos.add(titulo)
        momento = n.get("momento") or agora
        novas.append({"data": f"{momento:%Y-%m-%d}", "hora": f"{momento:%H:%M}", "tema": n["tema"],
                      "fonte": n["fonte"], "titulo": n["titulo"], "ligacao": n["ligacao"].strip()})
    return registo + novas, novas


# ── Resumos em Markdown ──────────────────────────────────────────────────────

def _linha(n):
    """Uma notícia em Markdown: título com ligação, fonte e data."""
    data = datetime.date.fromisoformat(n["data"])
    titulo = n["titulo"].replace("[", "(").replace("]", ")")
    ligacao = n["ligacao"].replace("(", "%28").replace(")", "%29").replace(" ", "%20")
    return f"- [{titulo}]({ligacao}) · {n['fonte']} · {data:%d/%m}"


def aviso_de_mencoes(novas, hoje):
    """(título, texto) do aviso de menções novas à FMC, ou None se não houver."""
    mencoes = [n for n in novas if n["tema"] == TEMA_MENCOES]
    if not mencoes:
        return None
    titulo = f"Menções à FMC: {hoje:%d/%m/%Y}"
    texto = "Novas menções à Fundação Mestre Casais encontradas na imprensa:\n\n" + "\n".join(map(_linha, mencoes))
    return titulo, texto + "\n"


def resumo_semanal(registo, temas, hoje):
    """(título, texto) com as notícias da semana anterior (segunda a domingo), por tema."""
    fim = hoje - datetime.timedelta(days=hoje.weekday() + 1)     # domingo passado
    inicio = fim - datetime.timedelta(days=6)                    # segunda-feira anterior
    da_semana = [n for n in registo if inicio.isoformat() <= n["data"] <= fim.isoformat()]
    titulo = f"Radar de notícias: semana de {inicio:%d/%m} a {fim:%d/%m/%Y}"
    partes = [f"Notícias de **{inicio:%d/%m} a {fim:%d/%m/%Y}** que correspondem aos temas do radar "
              f"({len(da_semana)} no total). Os temas e as palavras estão em `temas.csv`."]
    for tema, *_ in temas:
        do_tema = sorted((n for n in da_semana if n["tema"] == tema), key=lambda n: (n["data"], n["hora"]),
                         reverse=True)
        partes += ["", f"## {tema} ({len(do_tema)})", ""]
        if not do_tema:
            partes.append("Nada esta semana.")
            continue
        partes += [_linha(n) for n in do_tema[:MAX_POR_TEMA]]
        if len(do_tema) > MAX_POR_TEMA:
            partes.append(f"- e mais {len(do_tema) - MAX_POR_TEMA}, no ficheiro "
                          f"[dados/noticias.csv]({URL_REPOSITORIO}/blob/main/dados/noticias.csv).")
    return titulo, "\n".join(partes) + "\n"


def escrever(caminho_titulo, caminho_texto, titulo_e_texto):
    titulo, texto = titulo_e_texto
    with open(caminho_titulo, "w", encoding="utf-8") as f:
        f.write(titulo + "\n")
    with open(caminho_texto, "w", encoding="utf-8") as f:
        f.write(texto)


# ── Execução ─────────────────────────────────────────────────────────────────

def recolher(agora=None):
    agora = agora or datetime.datetime.now(FUSO)
    temas = ler_temas()
    fontes = ler_csv(FICHEIRO_FONTES)
    encontradas, falhas = [], 0
    for fonte in fontes:
        nome, url = (fonte.get("fonte") or "").strip(), (fonte.get("endereco") or "").strip()
        if not nome or not url.startswith("https://"):
            registar_erro(f"fontes.csv: a fonte '{nome or '?'}' precisa de um endereço https://.")
            continue
        try:
            noticias = ler_feed(descarregar(url).content)
        except Exception as e:
            falhas += 1
            registar_erro(f"{nome}: não foi possível ler o feed ({str(e).splitlines()[0][:200]}).")
            continue
        for n in noticias:
            tema = classificar(temas, n["titulo"], n["resumo"])
            if tema:
                encontradas.append({**n, "tema": tema, "fonte": nome})
        print(f"{nome}: {len(noticias)} notícias no feed.")
    try:
        mencoes = mencoes_gdelt()
        encontradas += [{**n, "tema": TEMA_MENCOES} for n in mencoes]
        print(f"GDELT: {len(mencoes)} menções nos últimos dias.")
    except GdeltOcupado as e:
        # não é falha: cada pesquisa cobre os últimos 3 dias, e a recolha seguinte apanha o que faltou
        falhas += 1
        print(f"[aviso] GDELT (menções à FMC): {e}. Fica para a recolha seguinte.")
    except Exception as e:
        falhas += 1
        registar_erro(f"GDELT (menções à FMC): {str(e).splitlines()[0][:200]}")
    if falhas == len(fontes) + 1:  # todos os feeds e o GDELT
        registar_erro("Nenhuma fonte respondeu: confirmar a ligação à internet e os endereços de fontes.csv.")

    registo, novas = juntar(ler_registo(), encontradas, agora)
    escrever_registo(registo)
    print(f"Notícias novas: {len(novas)} (registo: {len(registo)}).")
    aviso = aviso_de_mencoes(novas, agora.date())
    if aviso:
        escrever("mencoes-titulo.txt", "mencoes.md", aviso)
        print(f"Menções novas à FMC: {sum(n['tema'] == TEMA_MENCOES for n in novas)}.")
    return novas


def semanal(forcar=False, hoje=None):
    hoje = hoje or datetime.datetime.now(FUSO).date()
    if hoje.weekday() != 0 and not forcar:
        print("Hoje não é segunda-feira: sem resumo semanal.")
        return None
    resumo = resumo_semanal(ler_registo(), ler_temas(), hoje)
    escrever("semanal-titulo.txt", "semanal.md", resumo)
    print(resumo[0])
    return resumo


def main(argumentos):
    if not argumentos or argumentos[0] not in ("recolher", "semanal"):
        print(__doc__)
        return 2
    if argumentos[0] == "recolher":
        recolher()
    else:
        semanal(forcar="--forcar" in argumentos)
    return 0


if __name__ == "__main__":
    try:
        codigo = main(sys.argv[1:])
    except Exception as e:
        registar_erro(f"Erro inesperado: {e}")
        raise
    finally:
        escrever_erros()
    sys.exit(codigo)
