# Ficha metodológica — Ridge (MAX e MIN sazonal)

**Identidade.** Contrato FWF-D077 (`workflow/config/ec2_ridge_v1.yaml`), seleção R4 privada `R4/R4_SELECAO.json` (SHA no inventário), estimadores R6 em NPZ/JSON, comparação informacional FWF-D078 e externo FWF-D080. Código: `src/framework_unificado/ec2_ridge_v1/{atributos,amostras,nucleo,experimento,final}.py`, `src/framework_unificado/ec2_f7_v1/ridge.py`. Os pares externos estão nos CSVs `F7_PREVISOES_PAREADAS_{MAX,MIN}_{P0,P1}.csv`. Run de inferência F7 P1: `a1806b2a59c54b1fa7b7c66722de9348`; P0: `fdef32a8d54e41759d8da84a36cff0ab`. As identidades individuais R6 constam dos Manifests privados da campanha; não se deve confundir run de estágio F7 com run individual de ajuste.

## O que cada braço fez

| Tarefa | Braço | Atributos efetivos / seleção R4 | Saída e status |
|---|---|---|---|
| MAX | `RIDGE_R_U` | 22; `U_CURTO`; α=316,227766 | Quatro deltas do máximo, P0/P1 externo secundário |
| MAX | `RIDGE_R_NP` | 36; `U_CURTO` + P34; α=100 | Mesmo alvo, principal F7 |
| MAX | `R-NP-clim` | R-NP + quatro acumulados climatológicos h1/3/7/15 | FWF-D078, **somente desenvolvimento**. Sem estimador T1, F7 `NAO_EXECUTADO` |
| MIN | `RIDGE_R_U` | 22; `U_LONGO`; α=1000 | Anomalia sazonal, g0/g1, P0/P1 externo |
| MIN | `RIDGE_R_NP` | 31; `U_LONGO` + P34; α=1000 | Mesmo alvo, principal F7 |

O alvo MAX é `M(D0,h)−N_x(D0−1)`, h1/3/7/15, e a inversão soma `N_x(D0−1)`. O `cummax` fixo garante máximos previstos não decrescentes em h. O alvo MIN é `S(Y)−A(e)`, com `S(Y)=min N(01/08..30/11)` e âncora `A(e)` média dos 365 dias anteriores à emissão; a inversão soma a âncora. Não há previsão da data do mínimo. São regressões lineares regularizadas, treinadas separadamente para g0 E08–E12 e g1 E01/E02 na MIN, com as sete emissões dos anos de treino admissíveis.

## Dados e engenharia real

O snapshot dev-only `b7f3bbd2e60e` tem **8.401 dias** de 2000 a 2022. P34 usa E04/E05/E06 desde 2000 e acrescenta E09 em 2005; `rede_p4_x` sinaliza o degrau, sem correção retrospectiva. Atributos no dia t usam somente observações até t; a origem D0 lê t=D0−1. `nivel_x` usa LOCF causal até três dias. Nível ausente torna a linha inelegível; chuva ausente recebe proxy neutro causal e cobertura, e as colunas de chuva podem ser imputadas com média **do treino**. Cada coluna é padronizada pela média e desvio padrão `ddof=0` do treino; desvio nulo vira 1. Não se usa `bfill`.

**MAX U_CURTO (22 colunas):** `nivel_x`, `nivel_observado_x`; lags de nível 3/7/15/30 d; diferenças 1/7/30 d; médias móveis 3/7/15/30 d; máximos e mínimos móveis 7/15/30 d; tendência 7−30 d; sazonalidade seno/cosseno. **MAX P34 acrescenta 14 colunas:** chuva do dia, somas 3/7/15/30/90/180 d (longas reescaladas por cobertura), API curta e longa, coberturas 7/30 d, dias sem chuva ≥5/≥10 mm e indicador de rede. Assim, R-NP usa 36 colunas. Não recebe chuva futura. `R-NP-clim`, somente no desenvolvimento, adicionou acumulados de climatologia futura **causal** provenientes da mesma política A_clim da LSTM; o efeito contém também o refit Ridge, não isola só a chuva.

**MIN U_LONGO (22 colunas):** âncora 365 d, nível atual, média/mínimo 30 d, diferença 30 d, médias 90/182 d, mínimos 90/182/364 d, máximos 90/364 d, tendências 30−90 e 90−365 d, sete one-hot de emissão e antecedência em anos. **P34 acrescenta nove colunas**: somas 30/90/182/364 d, API longa, cobertura 30 d, dias sem chuva ≥5/≥10 mm e indicador de rede. O número de anos independentes, não a multiplicação por sete emissões, limita a interpretação MIN.

## Algoritmo, otimização, treino e validação

O solver é SVD de forma fechada em `float64`, com intercepto não penalizado; equivalência a `sklearn.linear_model.Ridge(solver="svd", fit_intercept=True)` foi testada. Ridge minimiza erro quadrático com penalização L2 dos coeficientes; α maior reduz variância de ajuste e pode introduzir viés. **Não há Early Stopping, épocas ou sementes de rede.** A grade pré-definida tem 17 α de 10^-4 a 10^4 em passos de 0,5 no expoente; não foi estendida após olhar resultados. R4 registrou **918 ajustes**; triagem em 2018/2020/2022, família de nível e α de R-U primeiro, α de R-NP depois, empate a ≤0,001 m favorecendo menos atributos. R5 confirmou seis anos 2017–2022; R6 congelou seis estimadores T1 comuns (MAX U/NP e MIN U/NP × g0/g1). A seleção não usou 2023–2026.

No MAX de cada fold, fit usa origens D0 até `corte_interno−16`, com janela observada de 15 dias; validação interna `[corte_interno, corte−16]`; avaliação `[corte,30/09/Y]`. O corte é 01/10/(Y−1) e o interno é 01/10/(Y−2). No MIN, rótulo tratado de treino exige maturação `30/11 + 30 d < emissão/corte`, e a validação interna reserva os últimos três anos admissíveis com lacuna. A saída externa usa rótulo **observado completo**. A climatologia de chuva é ajustada apenas até o corte aplicável. F7 P0 usa R6 sem novo fit; F7 P1 refaz T1-COMUM por corte anual, **com α e colunas congelados**, sem retuning. A população pareada externa MAX tem 5.476 chaves por modelo (2.548 chuvosas); MIN, 21 emissões de 2023–2025 (três anos independentes). A comparação primária MAX dá peso igual a cada ano/h; MIN calcula RMSE por emissão entre anos e média das sete emissões.

**Justificativa e limites.** R-U quantifica o valor do nível sozinho; R-NP testa chuva histórica causal. α e famílias foram escolhidos no desenvolvimento por critério comum, com confirmação; R-NP-clim diagnosticou paridade de informação e não foi promovido ao externo porque não havia estimador T1, conforme incidente C-F7-04. O treino MIN com α=1000 atenua sobreajuste de α baixo, mas a estabilidade por ano é inconclusiva. Rótulos MIN 2026 não estão completos e não existem previsões congeladas correspondentes. Teste externo retrospectivo exploratório; datum, *as-of*, FR03 e D042 pendentes. Fonte adicional: `docs/ciencia/EC2_RIDGE_*` e Manifests privados R0–R6/F7, cujos SHA constam do inventário desta auditoria.
