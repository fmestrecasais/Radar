# Histórico de alterações

Registo das alterações relevantes ao projeto, da mais recente para a mais antiga. As recolhas diárias automáticas não constam aqui (ver o histórico de commits).

## 2026-12-09: GDELT com pedidos a mais

- A primeira execução depois das recolhas de duas em duas horas falhou porque o GDELT respondeu "pedidos a mais" (erro 429), frequente nos servidores partilhados do GitHub. O radar tenta mais duas vezes (após 10 e 30 segundos) e, se continuar, deixa só um aviso: não abre a Issue de falha, porque a recolha seguinte procura de novo os últimos 3 dias.

## 2026-12-09: recolhas de duas em duas horas e temas mais precisos

- Os feeds só mostram as últimas notícias (o do Público, as últimas 10; o do ECO, cerca de 20). A primeira execução mostrou que uma recolha por dia perdia a maior parte, por isso o radar passa a recolher de duas em duas horas, das 06:15 às 22:15 UTC.
- Só a recolha das 06:15 UTC (e as execuções à mão) marca a execução como falhada e abre o aviso; nas recolhas extra, os problemas ficam só no registo da execução.
- Menções à FMC: uma Issue por dia; as menções encontradas mais tarde no mesmo dia entram como comentário.
- Retirado o feed do Conselho da UE, que recusa os pedidos automáticos vindos dos servidores do GitHub (erro 403).
- Temas mais precisos. Na primeira recolha, duas das três notícias estavam no tema errado por causa de palavras comuns no resumo (por exemplo, "As pensões não são sustentáveis?" num artigo de opinião sobre economia). Agora, `temas.csv` tem uma coluna `palavras_so_no_titulo` para essas palavras, algumas palavras ambíguas ("natureza", "mobilidade", "ruído", "solos", "rios") deram lugar a expressões, e o tema mais geral (Sustentabilidade e ESG) passou para o fim, para os temas específicos terem prioridade.

## 2026-12-09: primeira versão

- Recolha diária das notícias do Público, do ECO e do Conselho da UE (feeds RSS), por temas (`temas.csv`).
- Menções à FMC em toda a imprensa em português, através da API pública do GDELT, com aviso numa Issue no dia em que aparecem.
- Resumo semanal, à segunda-feira, numa Issue, com as notícias da semana anterior por tema.
- Registo de todas as notícias em `dados/noticias.csv`.
- Testes automáticos, verificação do código (ruff), aviso de falha em Issue e Dependabot só como aviso.
- Repositório público, com `LICENSE` (todos os direitos reservados) e um job que mantém o agendamento ativo.
