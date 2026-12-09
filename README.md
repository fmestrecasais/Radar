# 📰 FMC Radar: notícias para a curadoria

![Radar de notícias](https://github.com/fmestrecasais/Radar/actions/workflows/radar.yml/badge.svg)
![Testes](https://github.com/fmestrecasais/Radar/actions/workflows/testes.yml/badge.svg)

Radar de notícias da Fundação Mestre Casais: recolhe ao longo do dia as notícias de sustentabilidade, clima, cidades, território e natureza das fontes habituais da curadoria com feed RSS (Público e ECO) e procura menções à FMC em toda a imprensa em português.

- **Menções à FMC:** no dia em que aparecem, chega uma Issue com as ligações (as seguintes, no mesmo dia, entram como comentário).
- **Resumo semanal:** à segunda-feira, chega uma Issue com as notícias da semana anterior, por tema.
- **Registo:** todas as notícias encontradas ficam em [`dados/noticias.csv`](dados/noticias.csv), que serve também de registo de imprensa.

As Issues chegam por email a quem acompanha o repositório (botão **Watch**). O repositório é público: as Issues e o registo podem ser vistos por qualquer pessoa, e não há aqui dados pessoais nem credenciais. O histórico de alterações está em [`CHANGELOG.md`](CHANGELOG.md).

## Tarefas frequentes

| Quero... | Onde |
|---|---|
| Ver as notícias da semana | A Issue "Radar de notícias: semana de ..." (etiqueta `resumo-semanal`) |
| Procurar uma notícia antiga ou uma menção à FMC | [`dados/noticias.csv`](dados/noticias.csv) (o GitHub mostra-o como tabela, com pesquisa) |
| Mudar os temas ou as palavras | Editar [`temas.csv`](temas.csv) no GitHub (ver [Temas](#temas)) |
| Acrescentar ou retirar uma fonte | Editar [`fontes.csv`](fontes.csv) no GitHub (ver [Fontes](#fontes)) |
| Recolher já, sem esperar pelo dia seguinte | [Executar à mão](#executar-à-mão) |
| Perceber um aviso de falha | [Quando algo falha](#quando-algo-falha) |

---

## Como funciona

```
 de duas em duas horas, das 06:15 às 22:15 UTC (GitHub Actions)
          │
          ▼
 lê os feeds RSS das fontes (fontes.csv) e guarda as notícias
 cujo título ou resumo tenha palavras de um tema (temas.csv)
          │
          ▼
 procura menções à FMC na imprensa em português (GDELT)
          │
          ▼
 acrescenta as notícias novas a dados/noticias.csv e guarda (commit)
          │
          ▼
 se houver menções novas à FMC: Issue com as ligações
 à segunda-feira: Issue com o resumo da semana anterior
          │
          ▼
 se alguma fonte falhou na recolha das 06:15, a execução fica
 a vermelho e abre-se uma Issue de aviso
```

Tudo corre na nuvem, sem custos, com Python e [GitHub Actions](https://github.com/features/actions).

## Estrutura do repositório

| Ficheiro | Para quê |
|---|---|
| `radar.py` | Recolhe as notícias e prepara os avisos e o resumo semanal |
| `temas.csv` | Temas e palavras de cada tema |
| `fontes.csv` | Fontes (feeds RSS) |
| `dados/noticias.csv` | Registo de todas as notícias encontradas |
| `requirements.txt` | Dependências Python, com versões limitadas |
| `requirements-dev.txt`, `ruff.toml` | Ferramenta e regras de verificação do código (só para os testes) |
| `testes/` | Testes automáticos (ver "Testes e verificação") |
| `.github/workflows/radar.yml` | Agendamento das recolhas, avisos e resumo semanal |
| `.github/workflows/testes.yml` | Testes em cada Pull Request |
| `.github/dependabot.yml` | Avisos mensais de versões novas (etiqueta "não fazer merge") |
| `.github/pull_request_template.md` | Lista de verificação de cada Pull Request |
| `CHANGELOG.md` | Histórico das alterações ao projeto |
| `LICENSE` | Direitos (ver "Direitos") |

## Temas

Cada linha de [`temas.csv`](temas.csv) tem o nome do tema e duas listas de palavras, separadas por `|`:

```
tema;palavras;palavras_so_no_titulo
Clima e energia;alterações climáticas|descarbonização|...;climática|carbono|...
```

- **`palavras`** contam no título e no resumo da notícia. São expressões claras, como "economia circular" ou "qualidade do ar".
- **`palavras_so_no_titulo`** são palavras comuns, que só contam no título. No resumo traziam notícias a mais: na primeira recolha, a frase "As pensões não são sustentáveis?" levou um artigo de opinião sobre economia para "Sustentabilidade e ESG".
- As palavras contam **inteiras**, sem contar maiúsculas nem acentos. Por exemplo, `ESG` não apanha "esgoto".
- Cada notícia fica no **primeiro** tema que corresponder, pela ordem do ficheiro. O primeiro é sempre "Menções à FMC" e o mais geral, "Sustentabilidade e ESG", fica no fim, para que "construção sustentável" fique em "Cidades e construção".
- Para afinar: se um tema traz notícias a mais, passa a palavra para `palavras_so_no_titulo` ou troca-a por expressões ("qualidade do ar" em vez de "ar"); se falham notícias, acrescenta palavras.
- Não uses `;` dentro das palavras. A última coluna pode ficar vazia.

## Fontes

Cada linha de [`fontes.csv`](fontes.csv) tem o nome da fonte e o endereço do feed RSS (tem de começar por `https://`).

| Fonte | O que traz |
|---|---|
| Público | Todas as notícias do feed "Últimas" |
| ECO | Todas as notícias do feed geral |
| GDELT | Só as menções à FMC, em toda a imprensa em português ([gdeltproject.org](https://www.gdeltproject.org), sem registo nem chave) |

Os feeds só mostram as últimas notícias (o do Público, as últimas 10; o do ECO, cerca de 20), por isso o radar recolhe de duas em duas horas: uma recolha por dia perdia a maior parte.

O Governo (portugal.gov.pt) e a Comissão Europeia não disponibilizam feeds RSS, só avisos por email, e o Conselho da UE recusa os pedidos automáticos vindos dos servidores do GitHub (erro 403). Por isso, não estão no radar. Para acrescentar outra fonte com RSS (por exemplo, um jornal regional), junta uma linha a `fontes.csv`.

## Avisos e resumo

| Issue | Quando | Etiqueta |
|---|---|---|
| "Menções à FMC: DD/MM/AAAA" | No dia em que aparecem menções novas (as seguintes, no mesmo dia, entram como comentário) | `mencao-fmc` |
| "Radar de notícias: semana de ..." | À segunda-feira (a da semana anterior é fechada) | `resumo-semanal` |
| "Falha na atualização automática" | Quando alguma fonte falha na recolha das 06:15 UTC (fecha-se sozinha quando volta a funcionar) | `falha-automatica` |

No resumo semanal, cada tema mostra até 15 notícias, das mais recentes para as mais antigas; as restantes ficam no registo.

## Executar à mão

No separador **Actions** → **Radar de notícias** → **Run workflow**. A opção **resumo** cria também o resumo da semana anterior, mesmo que não seja segunda-feira.

## Quando algo falha

O radar **guarda sempre** o que conseguiu recolher, e uma fonte que falhe não impede as outras. Na recolha principal (06:15 UTC) e nas execuções à mão, a execução fica a vermelho e abre-se (ou é comentada) a Issue "Falha na atualização automática", com o motivo. Nas recolhas extra, o problema fica só no registo da execução, para não haver avisos de duas em duas horas.

| Mensagem | Causa provável | O que fazer |
|---|---|---|
| `<fonte>: não foi possível ler o feed` | O site esteve em baixo ou mudou o endereço do feed | Normalmente resolve-se no dia seguinte. Se persistir, confirmar o endereço em `fontes.csv` |
| `GDELT (menções à FMC): ...` | O serviço do GDELT esteve indisponível | Resolve-se sozinho: as menções dos últimos 3 dias são procuradas de novo em cada recolha |

O GDELT limita os pedidos por endereço e os servidores do GitHub são partilhados, por isso às vezes responde "pedidos a mais" (erro 429). O radar tenta mais duas vezes e, se continuar, deixa um aviso no registo da execução, sem abrir a Issue de falha: a recolha seguinte procura de novo os últimos 3 dias.
| `temas.csv: a linha N ...` ou `fontes.csv: ...` | Uma linha mal escrita | Corrigir essa linha (campos separados por `;`) |
| `Nenhuma fonte respondeu` | Problema de rede no GitHub | Executar à mão mais tarde |

## Dados

O registo [`dados/noticias.csv`](dados/noticias.csv) tem uma linha por notícia: data e hora (de Lisboa), tema, fonte, título e ligação. Uma notícia que aparece em mais do que uma fonte ou com parâmetros de rastreio na ligação (`utm_...`) só conta uma vez. O ficheiro só cresce; se um dia ficar grande demais, podem apagar-se as linhas mais antigas.

## Testes e verificação

Em cada Pull Request (e em cada alteração feita à mão no `main`), o workflow **Testes** verifica o código com o [ruff](https://docs.astral.sh/ruff/) e corre os testes de `testes/`. Os testes não fazem pedidos à internet: os feeds e as respostas do GDELT são simulados. Confirmam, entre outras coisas, que `temas.csv` e `fontes.csv` são válidos, a leitura de feeds RSS e Atom, a classificação por temas, que não há notícias repetidas e o resumo semanal.

Para correr localmente:

```
pip install -r requirements.txt -r requirements-dev.txt
ruff check .
python3 -m unittest discover -s testes -v
```

## Segurança

- **Sem credenciais:** o radar só lê feeds públicos e a API pública do GDELT.
- **Feeds lidos com cuidado:** o XML é lido com o `defusedxml`, que recusa ficheiros construídos para esgotar a memória, e cada resposta tem um limite de 5 MB.
- **Permissões mínimas:** o workflow das recolhas só pode escrever no repositório (commit do registo) e criar Issues; o dos testes só pode ler.
- **Ações fixadas por commit:** cada ação do GitHub está fixada pelo identificador exato (SHA) da versão usada.
- **Repositório público:** o radar só corre por agendamento ou à mão, por quem tem acesso de escrita; os Pull Requests de fora da organização só correm os testes, sem permissão para escrever.
- **Proteção do `main`:** num repositório público, o GitHub permite bloquear o *force push* e a eliminação do `main` (Settings → Rules → Rulesets).

## Manutenção

- **Temas:** rever de vez em quando, a partir dos resumos semanais (palavras que trazem ruído ou que faltam).
- **Dependabot:** uma vez por mês, verifica se há versões novas das ações do GitHub ou uma versão maior nova de uma biblioteca. Quando há, abre um Pull Request com a etiqueta **não fazer merge**: o merge poria o `dependabot[bot]` na lista de contribuidores. Aplica-se a mesma alteração num commit próprio, num ramo à parte, com um Pull Request; o Dependabot fecha a sua proposta sozinho.
- **Fontes:** se um feed deixar de existir, a execução avisa; basta atualizar ou retirar a linha em `fontes.csv`.
- **Agendamento ativo:** num repositório público, o GitHub suspende os agendamentos ao fim de 60 dias sem atividade. Por isso, a recolha principal de cada dia pede ao GitHub para manter o workflow ativo. Se, mesmo assim, aparecer no separador **Actions** o aviso "This scheduled workflow is disabled", basta abrir o workflow **Radar de notícias** e carregar em **Enable workflow**.

## Limitações conhecidas

- **Só título e resumo.** O radar não lê o texto completo das notícias: uma notícia que só fale do tema a meio do texto pode escapar.
- **Público com acesso pago.** Algumas ligações do Público pedem assinatura para ler o artigo completo.
- **Menções.** O GDELT cobre a maior parte da imprensa portuguesa online, mas não toda; menções em papel, rádio ou televisão não aparecem.

## Créditos

Desenvolvido pela Fundação Mestre Casais, com apoio de ferramentas de IA.

## Direitos

© 2026 Fundação Mestre Casais. Todos os direitos reservados (ver [`LICENSE`](LICENSE)). Os títulos das notícias e as ligações pertencem aos órgãos de comunicação social que as publicaram.
