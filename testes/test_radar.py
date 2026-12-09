"""Testes do radar de notícias. Correr com: python3 -m unittest discover -s testes -v

Não fazem pedidos à internet: os feeds e as respostas do GDELT são simulados.
"""

import datetime
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from defusedxml import EntitiesForbidden  # noqa: E402

import radar  # noqa: E402

LISBOA = radar.FUSO

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:feedburner="http://rssnamespace.org/feedburner/ext/1.0">
<channel><title>Exemplo</title>
<item><title>Governo aprova plano para comunidades de energia</title>
 <link>https://feedproxy.example/abc</link>
 <feedburner:origLink>https://www.publico.pt/2026/12/07/economia/noticia/comunidades-energia?utm_source=rss</feedburner:origLink>
 <description>&lt;p&gt;Medida para a &lt;b&gt;transi&#231;&#227;o energ&#233;tica&lt;/b&gt;&lt;/p&gt;</description>
 <pubDate>Mon, 07 Dec 2026 20:53:36 +0000</pubDate></item>
<item><title>Resultados do campeonato</title><link>https://www.publico.pt/desporto/1</link>
 <description>Futebol</description><pubDate>Mon, 07 Dec 2026 21:00:00 +0000</pubDate></item>
<item><title>Emiss&#227;o de d&#237;vida corre bem</title><link>https://eco.sapo.pt/2026/12/07/x/</link>
 <description>Mercados</description><pubDate>Mon, 07 Dec 2026 10:00:00 +0000</pubDate></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom</title>
<entry><title>Nova estrat\xc3\xa9gia para a biodiversidade</title>
 <link rel="alternate" href="https://www.consilium.europa.eu/pt/press/1"/>
 <summary>Conselho aprova</summary><updated>2026-12-06T09:30:00Z</updated></entry>
</feed>"""


class Base(unittest.TestCase):
    def setUp(self):
        radar.ERROS.clear()
        self.addCleanup(radar.ERROS.clear)
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta)
        self.cwd = os.getcwd()
        os.chdir(self.pasta)
        self.addCleanup(os.chdir, self.cwd)
        shutil.copy(os.path.join(RAIZ, "temas.csv"), "temas.csv")
        shutil.copy(os.path.join(RAIZ, "fontes.csv"), "fontes.csv")


class TestTemas(Base):
    def test_ficheiros_do_repositorio_validos(self):
        temas = radar.ler_temas()
        self.assertEqual(temas[0][0], radar.TEMA_MENCOES)
        self.assertGreaterEqual(len(temas), 5)
        self.assertEqual(radar.ERROS, [])
        fontes = radar.ler_csv("fontes.csv")
        self.assertTrue(fontes)
        self.assertTrue(all(f["endereco"].startswith("https://") for f in fontes))

    def test_palavras_inteiras_sem_acentos_nem_maiusculas(self):
        temas = radar.ler_temas()
        self.assertEqual(radar.classificar(temas, "Fundação MESTRE CASAIS apresenta livro"), radar.TEMA_MENCOES)
        self.assertEqual(radar.classificar(temas, "Plano para a transicao energetica"), "Clima e energia")
        self.assertEqual(radar.classificar(temas, "Empresas e ESG"), "Sustentabilidade e ESG")
        self.assertIsNone(radar.classificar(temas, "Mesgdeltas e outras palavras"))  # "ESG" só como palavra
        self.assertIsNone(radar.classificar(temas, "Resultados do campeonato"))

    def test_palavras_comuns_so_no_titulo(self):
        temas = radar.ler_temas()
        # caso real da primeira recolha: artigo de opinião sobre economia
        self.assertIsNone(radar.classificar(temas, "Bruxelas cada vez mais socialista: sem ricos não há prosperidade",
                                            "As pensões não são sustentáveis?"))
        self.assertEqual(radar.classificar(temas, "Empresas mais sustentáveis"), "Sustentabilidade e ESG")
        self.assertEqual(radar.classificar(temas, "Plano do Governo", "Aposta na economia circular"),
                         "Sustentabilidade e ESG")
        self.assertEqual(radar.classificar(temas, "Bruxelas aprova apoios às empresas pelos custos do carbono"),
                         "Clima e energia")
        self.assertIsNone(radar.classificar(temas, "Clima de tensão no Parlamento", "Um ecossistema de startups"))

    def test_titulo_e_resumo_em_separado(self):
        temas = radar.ler_temas()
        self.assertIsNone(radar.classificar(temas, "Nova lei para a economia", "Circular do Ministério"))

    def test_tema_especifico_antes_do_geral(self):
        temas = radar.ler_temas()
        self.assertEqual(radar.classificar(temas, "Construção sustentável ganha peso"), "Cidades e construção")
        self.assertEqual(radar.classificar(temas, "Floresta sustentável"), "Natureza e biodiversidade")

    def test_ficheiro_sem_a_coluna_so_no_titulo(self):
        with open("temas.csv", "w", encoding="utf-8") as f:
            f.write("tema;palavras\nMenções à FMC;Mestre Casais\nClima;descarbonização\n")
        temas = radar.ler_temas()
        self.assertEqual(radar.classificar(temas, "Plano", "Metas de descarbonização"), "Clima")
        self.assertEqual(radar.ERROS, [])

    def test_tema_mal_escrito(self):
        with open("temas.csv", "a", encoding="utf-8") as f:
            f.write("Tema sem palavras;\n")
        radar.ler_temas()
        self.assertIn("linha", radar.ERROS[0])


class TestFeeds(Base):
    def test_rss_com_feedburner(self):
        noticias = radar.ler_feed(RSS)
        self.assertEqual(len(noticias), 3)
        primeira = noticias[0]
        self.assertTrue(primeira["ligacao"].startswith("https://www.publico.pt/"))
        self.assertEqual(primeira["resumo"], "Medida para a transição energética")
        self.assertEqual(primeira["momento"], datetime.datetime(2026, 12, 7, 20, 53, 36, tzinfo=LISBOA))

    def test_atom(self):
        (noticia,) = radar.ler_feed(ATOM)
        self.assertEqual(noticia["ligacao"], "https://www.consilium.europa.eu/pt/press/1")
        self.assertEqual(noticia["momento"].hour, 9)

    def test_xml_perigoso_e_recusado(self):
        bomba = b"""<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><rss><channel>
                    <item><title>&b;</title><link>x</link></item></channel></rss>"""
        with self.assertRaises(EntitiesForbidden):
            radar.ler_feed(bomba)


class TestGdelt(Base):
    def _erro(self, estado):
        resposta = mock.Mock(status_code=estado)
        return radar.requests.HTTPError(f"{estado} Client Error", response=resposta)

    def test_tenta_de_novo_quando_ha_pedidos_a_mais(self):
        ok = mock.Mock(json=lambda: {"articles": [{"title": "Fundação Mestre Casais", "url": "https://x/1",
                                                   "seendate": "20261208T060000Z", "domain": "x"}]})
        with mock.patch.object(radar, "descarregar", side_effect=[self._erro(429), ok]), \
                mock.patch.object(radar.time, "sleep") as dormir:
            self.assertEqual(len(radar.mencoes_gdelt()), 1)
        dormir.assert_called_once_with(radar.ESPERAS_GDELT[0])

    def test_429_persistente_nao_e_falha(self):
        with mock.patch.object(radar, "descarregar", side_effect=lambda url, **_: (_ for _ in ()).throw(
                self._erro(429)) if url == radar.URL_GDELT else mock.Mock(content=RSS)), \
                mock.patch.object(radar.time, "sleep"):
            radar.recolher(datetime.datetime(2026, 12, 8, 7, 30, tzinfo=LISBOA))
        self.assertEqual(radar.ERROS, [])

    def test_outros_erros_contam_como_falha(self):
        with mock.patch.object(radar, "descarregar", side_effect=self._erro(500)), \
                self.assertRaises(radar.requests.HTTPError):
            radar.mencoes_gdelt()


class TestRegisto(Base):
    def test_ligacoes_iguais_sem_rastreio(self):
        self.assertEqual(radar.chave_ligacao("https://WWW.Publico.pt/a/?utm_source=x&id=2"),
                         radar.chave_ligacao("https://www.publico.pt/a?id=2"))

    def test_juntar_sem_repetidos(self):
        agora = datetime.datetime(2026, 12, 8, 7, 30, tzinfo=LISBOA)
        n1 = {"titulo": "A", "ligacao": "https://x/1?utm_source=a", "tema": "T", "fonte": "Público",
              "momento": agora}
        n2 = {"titulo": "A", "ligacao": "https://x/1", "tema": "T", "fonte": "Público", "momento": agora}
        n3 = {"titulo": "  a ", "ligacao": "https://x/outra", "tema": "T", "fonte": "Público", "momento": None}
        registo, novas = radar.juntar([], [n1, n2, n3], agora)
        self.assertEqual(len(novas), 1)
        registo, novas = radar.juntar(registo, [n2], agora)
        self.assertEqual(novas, [])

    def test_recolha_completa_simulada(self):
        with open("fontes.csv", "a", encoding="utf-8") as f:
            f.write("Fonte em baixo;https://exemplo.invalid/feed\n")
        respostas = {
            "https://feeds.feedburner.com/PublicoRSS": RSS,
            "https://eco.sapo.pt/feed/": ATOM,
        }

        class Resposta:
            def __init__(self, conteudo=b"", dados=None):
                self.content, self.dados, self.text = conteudo, dados, ""

            def json(self):
                return self.dados

        def descarregar(url, **_):
            if url == radar.URL_GDELT:
                return Resposta(dados={"articles": [{"title": "Fundação Mestre Casais lança ensaio",
                                                     "url": "https://www.correiodominho.pt/n/1",
                                                     "seendate": "20261208T060000Z",
                                                     "domain": "correiodominho.pt"}]})
            if url in respostas:
                return Resposta(respostas[url])
            raise RuntimeError("HTTP 503")

        agora = datetime.datetime(2026, 12, 8, 7, 30, tzinfo=LISBOA)
        with mock.patch.object(radar, "descarregar", side_effect=descarregar):
            novas = radar.recolher(agora)
        temas = sorted(n["tema"] for n in novas)
        self.assertEqual(temas, ["Clima e energia", "Menções à FMC", "Natureza e biodiversidade"])
        self.assertTrue(os.path.exists("mencoes.md"))
        with open("mencoes.md", encoding="utf-8") as f:
            self.assertIn("correiodominho.pt", f.read())
        self.assertEqual(len(radar.ERROS), 1)
        self.assertIn("Fonte em baixo", radar.ERROS[0])
        with mock.patch.object(radar, "descarregar", side_effect=descarregar):
            self.assertEqual(radar.recolher(agora), [])  # segunda vez: nada de novo


class TestResumoSemanal(Base):
    def test_semana_de_segunda_a_domingo(self):
        registo = [
            {"data": "2026-11-30", "hora": "10:00", "tema": "Clima e energia", "fonte": "ECO",
             "titulo": "Primeira [da semana]", "ligacao": "https://eco.sapo.pt/a_(b)"},
            {"data": "2026-12-06", "hora": "18:00", "tema": "Clima e energia", "fonte": "Público",
             "titulo": "Última da semana", "ligacao": "https://publico.pt/c"},
            {"data": "2026-12-07", "hora": "09:00", "tema": "Clima e energia", "fonte": "ECO",
             "titulo": "Já é da semana seguinte", "ligacao": "https://eco.sapo.pt/d"},
        ]
        titulo, texto = radar.resumo_semanal(registo, radar.ler_temas(), datetime.date(2026, 12, 7))
        self.assertEqual(titulo, "Radar de notícias: semana de 30/11 a 06/12/2026")
        self.assertIn("## Clima e energia (2)", texto)
        self.assertLess(texto.index("Última da semana"), texto.index("Primeira (da semana)"))
        self.assertIn("(https://eco.sapo.pt/a_%28b%29)", texto)
        self.assertNotIn("semana seguinte", texto)
        self.assertIn(f"## {radar.TEMA_MENCOES} (0)", texto)

    def test_so_a_segunda_feira(self):
        self.assertIsNone(radar.semanal(hoje=datetime.date(2026, 12, 8)))
        self.assertIsNotNone(radar.semanal(hoje=datetime.date(2026, 12, 8), forcar=True))
        self.assertTrue(os.path.exists("semanal.md"))

    def test_limite_por_tema(self):
        registo = [{"data": "2026-12-01", "hora": f"{h:02d}:00", "tema": "Território", "fonte": "ECO",
                    "titulo": f"Notícia {h}", "ligacao": f"https://eco.sapo.pt/{h}"} for h in range(20)]
        _, texto = radar.resumo_semanal(registo, radar.ler_temas(), datetime.date(2026, 12, 7))
        self.assertEqual(texto.count("](https://eco.sapo.pt/"), radar.MAX_POR_TEMA)
        self.assertIn("e mais 5", texto)


if __name__ == "__main__":
    unittest.main()
