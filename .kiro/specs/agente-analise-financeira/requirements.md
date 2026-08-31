# Requirements Document

## Introduction

O Agente de Análise Financeira é um sistema de IA baseado em LangGraph que auxilia analistas financeiros internos na análise de dados de empresas, geração de relatórios estruturados, identificação de anomalias em métricas financeiras, consulta a APIs financeiras externas e sumarização de documentos financeiros via RAG. O sistema expõe uma interface via FastAPI, garante segurança e governança sobre as operações autônomas, registra observabilidade correlacionada, e é entregue com pipeline CI/CD automatizado.

---

## Glossary

- **Agente**: O sistema LangGraph que orquestra os nós de análise financeira.
- **Analista**: O usuário interno que interage com o Agente via API ou interface.
- **LangGraph_Runtime**: O motor de execução do grafo de estados tipados (LangGraph).
- **Tool**: Função executável pelo Agente para buscar ou processar dados externos.
- **FinancialAPI_Tool**: Ferramenta que realiza chamadas às APIs financeiras externas (Yahoo Finance, Alpha Vantage).
- **RAG_Engine**: Componente de Retrieval-Augmented Generation responsável por indexar e consultar documentos financeiros.
- **Vector_Store**: Armazenamento persistente de embeddings dos documentos financeiros.
- **Checkpointer**: Componente responsável por persistir o estado do grafo entre execuções.
- **Relatório**: Documento estruturado em JSON e/ou PDF gerado pelo Agente ao final de uma análise.
- **AnomalyDetector**: Nó do grafo responsável por identificar desvios significativos em métricas financeiras.
- **Observability_Layer**: Conjunto de logs estruturados e traces/métricas correlacionados gerados pelo sistema.
- **CI_CD_Pipeline**: Pipeline automatizado de lint, testes e build do projeto.
- **SafetyGuard**: Componente de validação que detecta prompt injection e inputs adversariais.
- **FastAPI_App**: Interface HTTP da aplicação, implementada com FastAPI.
- **Pydantic_Model**: Esquema de validação e serialização de dados de entrada e saída.
- **Prompt_Registry**: Repositório versionado dos prompts utilizados pelo Agente, com histórico de refinamentos.
- **Low_Code_Trigger**: Automação no-code/low-code (ex: webhook ou n8n) que dispara fluxos do Agente.

---

## Requirements

---

### Requirement 1: Fluxo Orquestrado com LangGraph

**User Story:** Como analista, quero que as análises financeiras sejam executadas por um grafo de estados bem definido, para que o fluxo seja previsível, rastreável e extensível.

#### Acceptance Criteria

1. THE LangGraph_Runtime SHALL representar o fluxo de análise como um grafo com estado tipado (TypedDict ou Pydantic), nós (nodes) e arestas (edges) explicitamente declarados e inspecionáveis via código.
2. WHEN o LangGraph_Runtime iniciar uma execução de análise, THE LangGraph_Runtime SHALL executar os nós na sequência: ingestão de input → validação → coleta de dados → análise → detecção de anomalias → geração de relatório, respeitando as dependências de dados entre nós.
3. WHEN o resultado da etapa de análise contiver um campo `risco` com valor `"elevado"`, THE LangGraph_Runtime SHALL ramificar o fluxo para o nó de alerta antes de prosseguir para o nó de geração de relatório.
4. WHEN ambas as fontes (FinancialAPI_Tool e RAG_Engine) forem necessárias para uma análise, THE LangGraph_Runtime SHALL disparar os nós de consulta à FinancialAPI_Tool e de busca no RAG_Engine em paralelo, aguardando a conclusão de ambos antes de prosseguir para o nó de análise.
5. WHEN o contador de iterações de replanejamento do Agente atingir 3, THE LangGraph_Runtime SHALL aguardar a conclusão dos nós em execução, encerrar o ciclo e retornar imediatamente um relatório parcial com campo `status` igual a `"incomplete"` contendo os dados coletados até o momento.
6. WHEN um nó do LangGraph_Runtime concluir sua execução, THE LangGraph_Runtime SHALL persistir o estado atualizado via Checkpointer antes de prosseguir para o próximo nó.
7. IF um nó do LangGraph_Runtime lançar uma exceção não tratada, THEN THE LangGraph_Runtime SHALL registrar o erro no Observability_Layer com o nome do nó e a mensagem de exceção, e encerrar a execução retornando um relatório parcial com `status` igual a `"failed"`.

---

### Requirement 2: Tool Financeira Integrada

**User Story:** Como analista, quero que o Agente consulte APIs financeiras externas, para que os relatórios reflitam dados reais e atualizados de mercado.

#### Acceptance Criteria

1. WHEN o Agente precisar de dados de mercado de uma empresa, THE FinancialAPI_Tool SHALL tentar consultar o Yahoo Finance; IF o Yahoo Finance não estiver disponível, THEN THE FinancialAPI_Tool SHALL consultar o Alpha Vantage e retornar os dados estruturados contendo ao menos: símbolo, preço de fechamento, volume, data de referência e fonte.
2. THE FinancialAPI_Tool SHALL validar os parâmetros de entrada usando Pydantic_Model antes de realizar a chamada externa, rejeitando a chamada se: (a) o símbolo do ativo for vazio ou contiver caracteres não alfanuméricos ou tiver mais de 10 caracteres; (b) a data de início for posterior à data de hoje; (c) a data de início for posterior à data de fim; ou (d) o intervalo entre data de início e data de fim for superior a 1825 dias (5 anos).
3. IF a API financeira externa retornar um código de erro HTTP 4xx ou 5xx, THEN THE FinancialAPI_Tool SHALL registrar o erro no Observability_Layer (incluindo fonte da API, classe do erro e indicação de retentabilidade) e retornar uma mensagem de erro estruturada ao Agente.
4. IF a chamada à API financeira não retornar resposta em 10 segundos, THEN THE FinancialAPI_Tool SHALL cancelar a requisição, registrar timeout no Observability_Layer e acionar o fallback de dados em cache; IF o cache estiver vazio ou desatualizado, THEN THE FinancialAPI_Tool SHALL retornar um erro estruturado ao Agente em vez de dados silenciosamente ausentes.
5. THE FinancialAPI_Tool SHALL substituir o valor completo de credenciais de API (chaves e tokens) por asteriscos em todos os registros do Observability_Layer, sem exposição parcial de valores.

---

### Requirement 3: Estratégia de Memória e RAG

**User Story:** Como analista, quero que o Agente consulte documentos financeiros previamente carregados, para obter contexto adicional relevante nas análises.

#### Acceptance Criteria

1. WHEN o RAG_Engine receber um comando de ingestão com um documento financeiro válido (PDF, TXT ou DOCX com tamanho máximo de 50 MB), THE RAG_Engine SHALL indexar o documento no Vector_Store e retornar confirmação de sucesso com o identificador do documento indexado.
2. WHEN o RAG_Engine receber um comando de ingestão com formato não suportado, arquivo corrompido ou tamanho superior a 50 MB, THE RAG_Engine SHALL rejeitar o documento e retornar uma mensagem de erro estruturada identificando o motivo da rejeição, sem modificar o Vector_Store.
3. WHEN o Agente processar uma consulta de análise e o Vector_Store contiver documentos com score de similaridade semântica ≥ 0,75 (escala 0–1) em relação à consulta, THE RAG_Engine SHALL recuperar entre 1 e 5 trechos mais relevantes e retorná-los ao contexto do Agente.
4. IF o Vector_Store estiver vazio ou nenhum trecho apresentar score de similaridade ≥ 0,75, THEN THE RAG_Engine SHALL prosseguir sem fornecer trechos recuperados, usando apenas o contexto original da consulta.
5. WHEN a aplicação for reiniciada, THE Vector_Store SHALL preservar os embeddings persistidos em disco de modo que documentos anteriormente indexados permaneçam consultáveis sem necessidade de re-ingestão.
6. THE Checkpointer SHALL persistir o estado completo do grafo em banco de dados local (SQLite ou equivalente), incluindo mensagens, valores de nós e metadados de execução, permitindo retomada de execuções interrompidas.
7. WHEN o estado de uma execução for recuperado do Checkpointer e a execução for retomada a partir do último nó persistido, THE LangGraph_Runtime SHALL produzir os mesmos outputs finais e não regredir nenhum dado de nó já processado, comparado a uma execução contínua equivalente.

---

### Requirement 4: Segurança, Governança e Limites de Autonomia

**User Story:** Como administrador do sistema, quero que o Agente opere dentro de limites seguros e resista a inputs maliciosos, para que a integridade das análises e das credenciais seja garantida.

#### Acceptance Criteria

1. WHEN o SafetyGuard receber um input do Analista, THE SafetyGuard SHALL inspecioná-lo antes de encaminhá-lo ao Agente e bloquear inputs que contenham ao menos uma das seguintes categorias de padrão: (a) instruções para ignorar regras do sistema; (b) comandos de sistema operacional; (c) tentativas de exfiltração de dados; (d) injeção de papel/persona alternativa.
2. IF THE SafetyGuard detectar um input adversarial, THEN THE FastAPI_App SHALL retornar HTTP 400 com corpo JSON contendo ao menos os campos `error_code`, `categoria_deteccao` e `mensagem`, e registrar o evento no Observability_Layer, sem encaminhar o input ao Agente.
3. THE Agente SHALL operar exclusivamente dentro das ferramentas declaradas no Tool Registry e não executar código arbitrário ou acessar recursos não autorizados.
4. WHEN o Agente tentar invocar uma ferramenta não declarada no Tool Registry, THE LangGraph_Runtime SHALL bloquear a invocação, registrar o evento no Observability_Layer com o nome da ferramenta solicitada e retornar erro estruturado ao Agente sem executar a ação.
5. WHEN a FastAPI_App receber uma requisição de análise com Bearer Token ausente ou inválido, THE FastAPI_App SHALL rejeitar a requisição com HTTP 401 sem processar o conteúdo do payload.
6. IF a FastAPI_App receber uma requisição com token expirado ou revogado, THEN a FastAPI_App SHALL retornar HTTP 401 com campo `error_code` igual a `"token_expired"` ou `"token_revoked"`, respectivamente.
7. THE Agente SHALL nunca incluir valores de credenciais, tokens ou chaves de API em campos de saída do Relatório; logs visíveis ao Analista devem conter apenas o nome da variável de ambiente referenciada, não o valor.

---

### Requirement 5: Observabilidade Correlacionada

**User Story:** Como operador, quero ter logs estruturados e traces correlacionados de cada execução do Agente, para diagnosticar falhas e auditar decisões.

#### Acceptance Criteria

1. THE Observability_Layer SHALL emitir um log estruturado em JSON para cada evento relevante do sistema (início de execução, chamada de tool, resultado de nó, erro, conclusão), contendo ao menos: timestamp ISO 8601, nível de severidade (`DEBUG`, `INFO`, `WARNING` ou `ERROR`), `trace_id`, nome do nó e mensagem descritiva do evento.
2. WHEN o LangGraph_Runtime iniciar a execução de um grafo ou invocar uma Tool, THE Observability_Layer SHALL emitir um span de trace contendo: `trace_id`, nome da operação, timestamp de início e timestamp de fim, correlacionado ao mesmo `trace_id` do log correspondente.
3. THE Observability_Layer SHALL garantir que o campo `trace_id` seja idêntico em todos os logs e spans gerados dentro de uma mesma execução do grafo, sendo único por execução.
4. WHEN um nó do grafo concluir sua execução, THE Observability_Layer SHALL atualizar a métrica de latência daquele nó (em milissegundos) e incrementar o contador de erros agrupado por nível `ERROR`, disponibilizando ambas as métricas no endpoint `/metrics` da FastAPI_App.
5. IF o Observability_Layer falhar ao emitir um log ou span, THEN a falha de observabilidade SHALL ser registrada internamente sem interromper a execução do grafo ou do nó em curso.

---

### Requirement 6: Tratamento de Falhas

**User Story:** Como analista, quero que o sistema lide com falhas de forma resiliente, para que erros pontuais não interrompam completamente as análises.

#### Acceptance Criteria

1. IF uma chamada à FinancialAPI_Tool falhar, THEN THE Agente SHALL realizar até 3 tentativas adicionais com backoff exponencial (intervalos de 1 s, 2 s e 4 s) antes de acionar o fallback. Este critério governa exclusivamente o comportamento de retry; o acionamento do fallback é regido pelo critério 6.2.
2. IF todas as tentativas de chamada à FinancialAPI_Tool falharem, THEN THE Agente SHALL acionar o fallback de dados em cache (com timestamp de atualização máximo de 24 horas) e prosseguir a análise com os dados disponíveis, definindo o campo `fonte_dados` do Relatório como `"cache"`.
3. IF o RAG_Engine não retornar resultados com score de similaridade ≥ 0,5, THEN THE Agente SHALL prosseguir a análise sem contexto de RAG e registrar no Observability_Layer um evento de nível `WARNING` contendo: `trace_id`, nome do nó, score máximo obtido e motivo do descarte.
4. IF o Checkpointer falhar ao persistir o estado de um nó, THEN THE LangGraph_Runtime SHALL registrar o erro no Observability_Layer com nível `ERROR` e continuar a execução dos nós restantes do fluxo sem interromper o processamento.
5. IF o tempo total de execução de uma análise ultrapassar 120 segundos, THEN THE FastAPI_App SHALL retornar HTTP 504 com corpo JSON contendo ao menos os campos `error_code`, `elapsed_seconds` e `mensagem`.

---

### Requirement 7: IA para QA

**User Story:** Como desenvolvedor, quero usar IA para revisar código e gerar testes, para que a qualidade do sistema seja verificável de forma automatizada.

#### Acceptance Criteria

1. THE CI_CD_Pipeline SHALL executar análise de code review automatizada usando um modelo de IA, produzindo um relatório estruturado com ao menos os campos: `arquivo`, `linha`, `categoria` (estilo, segurança ou complexidade), `severidade` e `descrição`.
2. WHEN a análise de code review do CI_CD_Pipeline produzir ao menos uma ocorrência com severidade `error`, THE CI_CD_Pipeline SHALL bloquear o merge e registrar o relatório de code review no log estruturado do pipeline; ocorrências com severidade `warning` não deverão bloquear o merge.
3. THE CI_CD_Pipeline SHALL gerar testes de integração cobrindo os endpoints da FastAPI_App e as chamadas da FinancialAPI_Tool, os quais serão versionados no repositório.
4. WHEN o CI_CD_Pipeline executar o build, THE CI_CD_Pipeline SHALL executar os testes de integração gerados e registrar o resultado de cada teste (identificador, resultado, causa em caso de falha e timestamp ISO 8601) no log estruturado do pipeline.
5. THE CI_CD_Pipeline SHALL conter ao menos um teste de aceitação (E2E) que cubra o fluxo principal (recebimento de consulta → execução do grafo → geração de Relatório) e que produza resultado verificável (HTTP 2xx + Relatório não vazio).
6. WHEN os testes de integração ou aceitação falharem no CI_CD_Pipeline por qualquer motivo, THE CI_CD_Pipeline SHALL bloquear o merge e registrar no log estruturado ao menos: identificador do teste, resultado, causa da falha e timestamp ISO 8601.

---

### Requirement 8: Pipeline CI/CD com Análise por IA

**User Story:** Como desenvolvedor, quero que o pipeline CI/CD execute lint, testes e build automaticamente e use IA para analisar os logs, para que anomalias e tendências de risco sejam detectadas proativamente.

#### Acceptance Criteria

1. THE CI_CD_Pipeline SHALL executar, em sequência, as etapas de lint, testes unitários, testes de integração e build a cada push para o repositório, abortando as etapas seguintes caso qualquer etapa anterior falhe.
2. WHEN o CI_CD_Pipeline concluir uma execução completa, THE CI_CD_Pipeline SHALL analisar os logs de execução com um modelo de IA e reportar anomalias detectadas (incluindo aumento ≥ 20% na taxa de falhas em relação às últimas 5 execuções ou degradação de performance); o relatório de anomalias SHALL ser publicado somente após a conclusão de todas as etapas do pipeline.
3. WHEN a taxa de falha de testes nas últimas 5 execuções do CI_CD_Pipeline crescer ≥ 10 pontos percentuais acima da média histórica dessas mesmas 5 execuções, THE CI_CD_Pipeline SHALL emitir um alerta de tendência de risco de regressão.
4. WHEN o CI_CD_Pipeline concluir uma execução completa, THE CI_CD_Pipeline SHALL publicar um relatório de qualidade em formato JSON contendo: número de testes executados, taxa de sucesso, anomalias detectadas e estimativa de risco de regressão.
5. IF o modelo de IA utilizado para análise de logs estiver indisponível, THEN THE CI_CD_Pipeline SHALL publicar o relatório de qualidade sem a seção de anomalias detectadas, registrando a indisponibilidade no log estruturado do pipeline, sem falhar a execução.

---

### Requirement 9: Automação Low-Code/No-Code

**User Story:** Como analista, quero acionar análises financeiras a partir de gatilhos externos (ex: formulário, agendador ou webhook), para que as análises possam ser executadas sem intervenção manual no código.

#### Acceptance Criteria

1. THE FastAPI_App SHALL expor um endpoint de webhook (`POST /webhook/analise`) que aceite um payload JSON contendo ao menos o identificador da empresa-alvo e o tipo de análise, e acione o fluxo do Agente somente quando o payload for válido.
2. WHEN o Low_Code_Trigger disparar uma requisição válida ao endpoint de webhook, THE FastAPI_App SHALL retornar um `job_id` único e `status` inicial igual a `"pending"` em JSON em até 2 segundos.
3. IF o payload recebido no endpoint de webhook estiver ausente, malformado ou incompleto, THEN THE FastAPI_App SHALL retornar HTTP 422 com descrição dos campos inválidos sem acionar o fluxo do Agente.
4. THE FastAPI_App SHALL expor um endpoint de status (`GET /webhook/analise/{job_id}`) que retorne o `status` atual da análise (`"pending"`, `"running"`, `"completed"` ou `"failed"`) e, nos estados terminais, inclua o resultado ou a descrição do erro.
5. IF o `job_id` informado no endpoint de status não existir, THEN THE FastAPI_App SHALL retornar HTTP 404 com mensagem de erro estruturada.
6. THE Observability_Layer SHALL registrar cada acionamento via Low_Code_Trigger com timestamp ISO 8601, endereço IP ou identificador do cliente autenticado e `job_id`, de modo que cada acionamento seja rastreável de forma independente nos logs.

---

### Requirement 10: Documentação de Prompts e Refinamento

**User Story:** Como desenvolvedor, quero um registro versionado dos prompts do Agente com histórico de refinamentos, para que o comportamento do modelo seja rastreável e reproduzível.

#### Acceptance Criteria

1. THE Prompt_Registry SHALL armazenar, para cada prompt do sistema, ao menos: identificador único, versão no formato `MAJOR.MINOR` (ex: `1.0`, `1.1`), conteúdo completo com no mínimo 10 caracteres, data de criação ISO 8601, identificador da versão anterior (quando aplicável) e justificativa da mudança em relação à versão anterior.
2. THE Agente SHALL referenciar prompts exclusivamente pelo identificador e versão registrados no Prompt_Registry; IF o identificador ou a versão referenciada não existir no Prompt_Registry, THEN o Agente SHALL lançar um erro de configuração na inicialização, sem executar análises.
3. THE Prompt_Registry SHALL manter ao menos duas versões documentadas de ao menos um prompt, com os campos `conteudo_anterior`, `conteudo_novo` e `motivacao_mudanca` preenchidos, demonstrando o ciclo de refinamento.
4. THE Prompt_Registry SHALL utilizar identificadores de versão no formato `MAJOR.MINOR`, onde `MAJOR` é incrementado em mudanças de comportamento significativas e `MINOR` em ajustes menores, garantindo ordenação cronológica verificável.

---

### Requirement 11: Cenários de Uso — Fluxo Principal e Cenário de Risco

**User Story:** Como analista, quero que o sistema suporte explicitamente dois cenários de uso documentados e testados, para que o comportamento em condições normais e adversas seja verificável.

#### Acceptance Criteria

1. IF os dados externos estiverem disponíveis e o Analista fornecer uma consulta contendo ao menos o identificador da empresa, THEN THE Agente SHALL executar o fluxo principal — coletar dados via FinancialAPI_Tool, enriquecer com RAG_Engine, detectar anomalias e gerar Relatório estruturado — retornando o Relatório sem lançar exceção não tratada.
2. WHEN a FinancialAPI_Tool falhar em todas as 3 tentativas de retry, THE Agente SHALL ativar o fallback, gerar um Relatório com o campo `fonte_dados` igual a `"cache"` ou `"indisponivel"` e concluir o fluxo sem lançar exceção não tratada.
3. THE FastAPI_App SHALL conter ao menos um caso de teste para o fluxo principal e ao menos um caso de teste para o cenário de fallback, cada um produzindo resultado pass/fail verificável de forma independente, sem intervenção manual.

---

### Requirement 12: Saída Estruturada

**User Story:** Como analista, quero receber relatórios em formato estruturado e validado, para que os resultados possam ser consumidos por outros sistemas ou apresentados de forma padronizada.

#### Acceptance Criteria

1. THE Agente SHALL produzir o Relatório final como um objeto validado por Pydantic_Model contendo obrigatoriamente os campos: `job_id`, `empresa`, `data_analise`, `metricas`, `anomalias`, `recomendacoes`, `status` e `fonte_dados`, todos não nulos.
2. THE FastAPI_App SHALL serializar o Relatório como JSON válido na resposta HTTP, com Content-Type `application/json`.
3. WHERE o Analista solicitar, THE FastAPI_App SHALL exportar o Relatório em formato PDF gerado a partir do JSON estruturado; IF a geração do PDF falhar, THEN THE FastAPI_App SHALL retornar HTTP 500 com mensagem de erro estruturada sem retornar PDF parcial.
4. THE Observability_Layer SHALL garantir que serializar o objeto Pydantic_Model para JSON e desserializar novamente produza um objeto com campos, tipos e valores idênticos ao original (propriedade de round-trip de serialização).

---

### Requirement 13: Interface FastAPI

**User Story:** Como analista, quero interagir com o Agente por meio de uma API HTTP documentada, para que a integração com outros sistemas e a execução de análises seja simples e padronizada.

#### Acceptance Criteria

1. THE FastAPI_App SHALL expor exatamente os seguintes endpoints: `POST /analise`, `GET /analise/{job_id}`, `POST /documentos/ingesta`, `GET /health`, `GET /metrics`, `POST /webhook/analise` e `GET /webhook/analise/{job_id}`.
2. THE FastAPI_App SHALL gerar automaticamente documentação interativa (Swagger UI) acessível em `/docs`, listando todos os endpoints com schemas de request e response incluindo nomes de campos, tipos de dados e indicação de obrigatoriedade.
3. IF THE FastAPI_App receber uma requisição com payload não conforme ao Pydantic_Model esperado, THEN THE FastAPI_App SHALL retornar HTTP 422 com corpo JSON contendo ao menos o nome do campo inválido e a descrição da violação para cada campo com erro.
4. THE FastAPI_App SHALL ser executável localmente com um único comando (`uvicorn` ou `docker compose up`) e estar acessível em `http://localhost:8000`.
5. WHEN THE FastAPI_App receber uma requisição `GET /health`, THE FastAPI_App SHALL retornar HTTP 200 com corpo JSON contendo o status operacional de cada dependência principal (LangGraph_Runtime, RAG_Engine, Checkpointer).
6. IF o `job_id` informado em `GET /analise/{job_id}` não existir, THEN THE FastAPI_App SHALL retornar HTTP 404 com corpo JSON contendo ao menos o campo `error_code` e uma mensagem descritiva.
