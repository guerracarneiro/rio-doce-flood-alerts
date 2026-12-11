# Ficha metodológica — LSTM (MAX e MIN sazonal)

**Identidade e status.** Os contratos efetivos são FWF-D070/D071, a seleção de desenvolvimento FWF-D072/D073 e o congelamento FWF-D074 (`workflow/config/ec2_lstm_v1_f6.yaml`). O código de atributos, amostras, arquitetura, perda, treino e treino final está em `src/framework_unificado/ec2_lstm_v1/{atributos,amostras,modelos,perdas,treino,treino_final}.py`. F7 é FWF-D080, F8 é FWF-D081. A saída externa individual é `dados_individuais/F7_PREVISOES_PAREADAS_{MAX,MIN}_{P0,P1}.csv`; os recibos/Manifests e os SHA originais estão nas raízes privadas F6/F7, fora deste pacote. As runs externas de inferência são `a1806b2a59c54b1fa7b7c66722de9348` (P1) e `fdef32a8d54e41759d8da84a36cff0ab` (P0); são runs de estágio, não uma run por modelo.

## O que foi previsto e por quê

| Braço | Tarefa / saída em metros | Papel | Onde foi testado |
|---|---|---|---|
| `LSTM_F4F2_A_CLIM` | Máximo futuro M(D0,h), h1/3/7/15 | Principal; chuva futura climatológica causal | F4C, F6, F7 P0/P1 |
| `LSTM_F4F2_A` | Mesmo máximo, mesmos pesos; futuro sem cenário climatológico | Secundário de regime de informação | F4C, F7 P0/P1 |
| `F4F1` | Mesmo máximo, saída direta monótona | Alternativa selecionada na F4C; **sem F6/F7** | Desenvolvimento 2017–2022 |
| `LSTM_F5F2` | S(Y), mínimo de 01/08 a 30/11, sete emissões | Principal exploratório MIN | F5C, F6, F7 P0/P1 |
| `F5F1` | Mesmo alvo, hiperparâmetros próximos aos da F5F2 | Alternativa; **sem F6/F7** | Desenvolvimento 2017–2022 |
| `G5_anom` e `G5_abs` | Mesmo alvo; anomalia causal vs valor absoluto | Controles de desenvolvimento; **sem F7** | R3/G5 |

M(D0,h) é o máximo dos níveis de **D0+1 até D0+h**; não é o nível do último dia. A entrada termina em D0−1. S(Y) é um único rótulo por ano, repetido nas sete emissões E08–E12 do ano anterior e E01/E02 do ano-alvo. A data do mínimo não é saída modelada. As duas tarefas exigem aplicações diferentes; a MIN diária curta não foi coberta pela LSTM finalista.

## Dados, preparo e temporalidade

O snapshot de desenvolvimento `b7f3bbd2e60e` cobre 2000–2022 (8.401 dias) e combina nível diário D2B com precipitação D2A P34: E04/E05/E06 desde 2000, E09 acrescida em 2005, com indicador da rede. Na avaliação F7, cada corte usa apenas prefixos admissíveis; o rótulo observado exige janela futura completa. Nível `nivel_x` admite LOCF causal por até três dias; não há preenchimento com dado futuro. Chuva faltante recebe proxy ajustado só no treino, acompanhado de máscaras e cobertura; acumulados longos exigem cobertura ≥0,9. Temperatura e radiação não estavam disponíveis na D2A e **não** integram os finalistas. O nível, a chuva, suas políticas, escalas e hashes foram gravados com os ajustes; a disponibilidade externa, datum e *as-of* ainda são limitações.

### MAX F4F2: engenharia, tensor e arquitetura

O histórico tem shape `[n,30,18]` com conjunto **R0**, nesta ordem: `nivel_x`, `chuva_x`, `nivel_observado_x`, `chuva_disponivel_x`, `fracao_estacoes_x`, `sazonal_sen`, `sazonal_cos`, `nivel_media_7d`, `nivel_media_15d`, `chuva_soma_3d`, `chuva_soma_7d`, `chuva_soma_15d`, `chuva_api_k0_9`, `chuva_estimada_x`, `chuva_cobertura_3d`, `chuva_cobertura_7d`, `chuva_cobertura_15d`, `chuva_cobertura_30d`. Há forçante `[n,16,3]` de D0 a D0+15; seu regime A/A_clim muda a **entrada**, não a arquitetura nem os pesos. Em treino, o regime B com chuva futura observada era exclusivamente retrospectivo; não entra na emissão F7. O modelo tem codificador LSTM de 64 unidades, decodificador LSTM de 64 unidades, dropout 0,02498 e L2 3,58e−5. Quatro saídas de máximos usam incrementos `softplus` após a primeira, impondo monotonicidade h1≤h3≤h7≤h15. A perda é Huber ponderada em níveis altos (quantil 0,90 do treino, peso 3), Adam com lr 0,000665 e clipnorm global 1, lote 32. A escolha prioriza o máximo físico da janela; a ponderação dá mais peso a níveis altos, conforme o contrato, sem garantir captura de toda cheia.

**F4F1:** contexto de 30 dias, conjunto `R0_mais_longas` (R0 + médias de nível 30/90/180 d + chuva longa reescalada 30/90/180 d e API longa), saída direta monótona, 64 unidades × uma camada, dropout ~0,025, L2 ~7,9e−5, lr ~7,3e−4, lote 32 e Huber. A F4T usou 24 trials TPE em 2018/2020/2022 (semente 11) e escolheu trials 6 (F4F1) e 23 (F4F2); a F4C confirmou ambos nos seis folds 2017–2022 × três sementes. F4F2 teve RMSE 0,656 m e F4F1 0,686 m no desenvolvimento; a decisão D074 congelou só F4F2. Não há previsão F7 de F4F1.

### MIN F5F2: engenharia, tensor e arquitetura

F5F2 usa 52 blocos semanais × **17 atributos**. Cada bloco é a média de sete dias, de uma janela **efetiva de 364 dias**; a âncora `A(e)` usa separadamente 365 dias até e−1, cobertura mínima 0,9. O conjunto `nivel_chuva_longa_estiagem` contém nível atual e observado, médias 7/15/30/90/180 d, sazonalidade seno/cosseno, indicador de rede P4, chuva acumulada reescalada 30/90/180 d, API longa, cobertura 30 d e dias desde chuva ≥5 e ≥10 mm. A entrada estática `[n,8]` contém one-hot das sete emissões e antecedência até 01/08 normalizada por 365. O alvo de treino é `S(Y)−A(e)` padronizado; o valor previsto volta a metros somando a âncora. Uma LSTM de 32 unidades, uma camada, dropout 0,304, L2 0,008395, Adam lr 0,002047, lote 8 e perda assimétrica que penaliza superestimação (fator 2, delta 1 no alvo padronizado) foram selecionados. A arquitetura não prevê a data do mínimo.

**F5F1:** mesmo conjunto, contexto e forma de saída, com L2 ~6,6e−4 e lr ~2,5e−3; F5T trial 26 contra trial 15 da F5F2. Confirmação F5C: RMSE 0,316 m (F5F1), 0,307 m (F5F2), 0,348 m (`G5_anom`) e 0,335 m (âncora + anomalia), todos em desenvolvimento 2017–2022. F5F1 não recebeu congelamento F6 nem teste F7. `G5_anom` (15 atributos, 16 unidades, Huber, contexto nominal 365 que entrega 364 dias) e `G5_abs` testaram a transformação do alvo; o braço absoluto manteve viés alto. A ablação F5B acrescentou estiagem ao conjunto longo; a F5T fez **32 trials** TPE nos folds 2018/2020/2022 e confirmação F5C em seis folds × três sementes. A escolha F5F2 foi exploratória e sensível ao ano; não foi reescolhida pela F7.

### Controles preliminares documentados, sem saída externa F7

| Braço/controle | Como foi empregado | Limite de rastreio nesta entrega |
|---|---|---|
| `R0_ref` | MAX, arquitetura `e2_congelada`, P4, R0, contexto 30, quatro épocas fixas; reprodução histórica | F2/F3, não finalista nem inferência F7 |
| `R0_ES` | Mesma referência MAX P4/R0 com Early Stopping | Diagnóstico de efeito da parada, sem braço F7 |
| `R0_ES_P34` | Mesma referência MAX com rede P34 | Diagnóstico da chuva/histórico desde 2000, sem braço F7 |
| `G3_P34_ES_comB` / `G3_P34_ES_semB` | MAX, `e2_congelada` P34/R0/contexto 30/Huber; compara presença de B retrospectivo **só no treino** | Regra de regime precedeu a F4T; não são os checkpoints externos F7 |
| `G5_abs` / `G5_anom` | MIN, LSTM sazonal de 16 unidades, dropout 0,2, L2 0,001, lr 0,001, lote 16, Huber, P34, 15 atributos e 52 blocos semanais efetivos | Controle da transformação absoluto versus âncora+anomalia; não confundir com F5F2 |
| `S_compacta` | Piloto MIN do contrato base, contexto nominal 365/52 semanas, 16 unidades, dropout 0,2 e Huber | Viabilidade de desenvolvimento, sem promoção F7 |
| `S_transferencia` | Codificador MAX + Ridge **planejado** no contrato base | `PLANEJADO_F3_NAO_IMPLEMENTADO`; nenhum resultado ou run deve ser atribuído |

Estes nomes provêm de `workflow/config/ec2_lstm_v1.yaml` e do overlay D071, com histórico de execução resumido em `EC2_LSTM_V1_RELATORIO_RODADA3.md`. O catálogo distingue `S_transferencia` como controle não executado e agrupa os três pilotos R0 em uma linha para manter a planilha legível; nenhuma dessas linhas é comparador externo.

## Treinamento, validação, congelamento e teste

O ajuste usa Keras com embaralhamento desligado, operações determinísticas, sementes **11/22/33** e monitor em metros na validação interna cronológica. O Early Stopping é implementado manualmente em `treino.ajustar`: teto de 120 épocas, paciência 10, melhora mínima 0,001 m, pesos do melhor monitor guardados, restaurados, salvos em `.keras` e recarregados com prova de identidade. A política efetiva é **i (parada direta)**; o teto não significa treino fixo de 120 épocas. Na MIN, melhores épocas E*=1–2 foram observadas em parte dos grupos e são sinal de fragilidade amostral, não prova de ótimo global.

No MAX, para o ano hidrológico Y, corte `01/10/(Y−1)` e corte interno um ano antes; o treino interno exige rótulo h15 anterior ao corte interno, e a validação usa o ano hidrológico anterior ao corte. Na MIN há dois checkpoints por semente: g0 (E08–E12) e g1 (E01/E02); cada grupo tem corte e anos com rótulo maduro distintos. Um rótulo histórico só entra se `30/11 + 30 d < data de referência`, estritamente. F6 T1 usa cortes de 2022/2023 indicados no YAML e não lê 2023 como desfecho; F7 P0 usa esses checkpoints congelados. F7 P1 reexecutou **o mesmo procedimento** por corte anual admissível, sem novo tuning. Em F7, MAX 2023–2026 tem quatro anos hidrológicos (2023 parcial), 5.476 pares por semente/modelo e 2.548 pares chuvosos; MIN 2023–2025 tem 21 emissões, mas só **três anos independentes**. Métricas são por semente e depois média; não há ensemble de previsões.

**Rastreio e limites.** Conferir `workflow/config/ec2_lstm_v1_f6.yaml`, `docs/ciencia/EC2_LSTM_V1_RELATORIO_RODADA3.md`, `EC2_LSTM_V1_F5_REABERTURA_RELATORIO.md`, `EC2_LSTM_V1_F6_RELATORIO.md`, `EC2_F7_RELATORIO_CIENTIFICO.md`, Manifests privados F6/F7 e hashes do inventário. A diferença numérica de replay GPU ao mudar composição de lote chegou a ~4e−4 m; usar o lote canônico do recibo, não declarar bit a bit independente de lote. F7 é retrospectivo e `exploratory`; 2026 MIN não tem previsão congelada. FR03, datum, *as-of* e divulgação D042 seguem pendentes.
