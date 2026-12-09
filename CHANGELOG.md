# Histórico de alterações

Registo das alterações relevantes ao projeto, da mais recente para a mais antiga. As recolhas diárias automáticas não constam aqui (ver o histórico de commits).

## 2026-12-09: primeira versão

- Recolha diária das notícias do Público, do ECO e do Conselho da UE (feeds RSS), por temas (`temas.csv`).
- Menções à FMC em toda a imprensa em português, através da API pública do GDELT, com aviso numa Issue no dia em que aparecem.
- Resumo semanal, à segunda-feira, numa Issue, com as notícias da semana anterior por tema.
- Registo de todas as notícias em `dados/noticias.csv`.
- Testes automáticos, verificação do código (ruff), aviso de falha em Issue e Dependabot só como aviso.
- Repositório público, com `LICENSE` (todos os direitos reservados) e um job que mantém o agendamento ativo.
