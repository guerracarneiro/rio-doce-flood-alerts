# Metodologia — treinamento, validação e teste (campanha padronizada atual)

**Leitura conjunta:** este documento apresenta a linha do tempo comum. As escolhas efetivas de arquitetura, atributos, hiperparâmetros e exceções por variante estão nas fichas `metodologia/02A–02D` e no arquivo CATALOGO_MODELOS_VARIANTES.csv. A evidência é o código e o contrato da campanha atual, os pares F7 e a auditoria F8; nenhum resultado numérico de D5D/D6/D7/v0 foi transportado.

## 1. Dados e particionamento temporal

- **Série:** nível diário do Rio Doce (tratamento D2B) e chuva por estação (D2A). Leitura por prefixo de bytes, sem ler datas posteriores ao corte de cada etapa.
  - Snapshot de desenvolvimento `b7f3bbd2e60e`: 8.401 dias de 2000–2022. A janela **entregue** à LSTM MAX foi 30 dias, à LSTM MIN 364 dias agregados em 52 semanas mais âncora de 365 dias, ao TimesFM principal 730 dias; esses comprimentos não devem ser confundidos com a cobertura histórica da fonte.
- **Desenvolvimento:** 2017–2022.
  - Validação em folds temporais (anos hidrológicos), Optuna e confirmações nas fases F2–F6.
  - Ridge (R0–R6), TimesFM (D075/D076) e baselines (B0).
  - Tudo congelado no fim de 2022 (T1).
- **Teste externo retrospectivo:** 2023–2026 (F7, FWF-D080).
  - Pré-registro antes da primeira leitura de 2023+.
  - Previsões seladas antes dos desfechos.
  - O período já tinha sido examinado antes (D052–D069), por isso **não é teste cego**.
- **Modos:**
  - **P1 (principal):** reajuste anual causal com o mesmo procedimento.
  - **P0 (secundário):** sistema congelado em 2022.

## 2. Alvos e modelos

- **MAX:** M(D0,h) = máximo de D0+1 a D0+h, h = 1, 3, 7, 15; informação até D0−1.
  - Modelos: LSTM F4F2 (A_clim; sementes 11/22/33), Ridge R-NP e R-U, TimesFM 2.5 (U, P34-XReg), TimesFM 3.0 (U, P34-passado), persistência e climatologia.
- **MIN sazonal:** S(Y) = mínimo de 01/08 a 30/11; 7 emissões (agosto a dezembro do ano anterior, janeiro e fevereiro).
  - Modelos: LSTM F5F2, Ridge, TimesFM, persistência sazonal, climatologia e âncora + anomalia.

## 3. Avaliação (F7)

- **MAX:** objetivo = média igual entre anos hidrológicos de [média igual entre h do RMSE na estação chuvosa]. LSTM com métrica por semente e depois média.
- **MIN:** média das 7 emissões do RMSE entre anos-alvo.
  - Os sete pares de um mesmo ano MIN compartilham o mesmo rótulo sazonal; não são sete unidades independentes. Na MAX, os milhares de pares diários se sobrepõem temporalmente; os quatro anos fixos sustentam apenas a leitura condicional registrada.
- **Estatística MAX:**
  - bootstrap pareado em blocos móveis de calendário, não circulares, 30 d (15/60 d de sensibilidade);
  - 10.000 réplicas, anos fixos, mesmo sorteio para todos os modelos;
  - IC 95% percentil (principal) e básico;
  - p recentrado;
  - Holm na família de 6 contrastes, condicionado ao suporte S1–S3.
- **MIN:** descritiva (3 anos).

## 4. F8 (FWF-D081)

- **Auditoria independente:**
  - código próprio, sem importar a F7 e por outro caminho de cálculo;
  - rótulos e pareamento reconstruídos das saídas seladas;
  - tolerâncias pré-registradas;
  - diagnósticos rotulados.
- **Cotas críticas:** MAX > 4,0/4,5/5,0 m e MIN < 1,45 m, além do contexto de 1,00 m. Análise descritiva, sem inferência.
- **MIN_2026_PROVISORIA:** observação parcial; leitura complementar do nível por prefixo até 02/11/2026.
- **Nenhum treino, inferência ou ajuste.**
