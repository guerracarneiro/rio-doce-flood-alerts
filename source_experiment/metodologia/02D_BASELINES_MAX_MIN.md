# Ficha metodológica — baselines e referência dinâmica

**Identidade.** FWF-D079 (`workflow/config/ec2_b0_v1.yaml`), código `src/framework_unificado/ec2_b0_v1/{baselines,avaliacao}.py`, integrado à F7 por `src/framework_unificado/ec2_f7_v1/baselines.py`. Fonte dev-only D2B/D2A `b7f3bbd2e60e` (8.401 dias de 2000–2022); F7 usa prefixos por corte e saídas seladas P0/P1. Run F7 de inferência P1 `a1806b2a…`, P0 `fdef32a8…`; os Manifests e SHA estão no inventário privado. **Nenhum desses braços usa rede neural, Optuna, Early Stopping ou seed de treinamento.**

| Braço F7 | Fórmula efetiva (em metros) | Insumo / maturação | Papel |
|---|---|---|---|
| `B_MAX_PERS` | `M̂(D0,h)=N_x(D0−1)` para h1/3/7/15 | Último nível elegível, LOCF causal ≤3 d | Referência ingênua MAX |
| `B_MAX_CLIM` | média de `M(D_i,h)` no treino admissível da célula mês(D0)×h | ≥3 anos na célula; fallback média global por h se ≥5 anos, senão inelegível | Climatologia pura do **alvo** MAX |
| `B_MIN_PERS` | `Ŝ(Y,e)=S_tratado(t')`, maior ano anterior com rótulo maduro | `30/11(t')+30 d < data(e)` estrito | Referência ingênua MIN |
| `B_MIN_CLIM` | média simples de `S_tratado(t')` de anos de treino interno do grupo | ≥5 anos admissíveis; um peso por ano | Climatologia pura do alvo MIN |
| `B_MIN_CLIM_MEDIANA_DESCRITIVA` | mediana dos mesmos anos | Mesmo suporte; apenas descritiva | Sensibilidade de centro |
| `B_MIN_REF_ANCORA_ANOMALIA` | `A(e)+média_treino[S_tratado−A]` | Âncora dinâmica de nível em 365 d, cobertura ≥0,9 | Referência para LSTM MIN; **não** é climatologia pura |

## Como os dados foram preparados

`N_x` é nível observado ou LOCF causal de até três dias; nenhuma interpolação futura. Para a MAX, a função de alvo observado usa **todos os dias de D0+1 a D0+h**, e a climatologia ajusta a média do máximo futuro somente com origens `D_i≤corte_interno−16` e janela completa. A amostra é comum aos quatro horizontes, o que preserva a monotonicidade esperada da climatologia. A persistência lê apenas D0−1; em uma origem **preventiva**, este nível está abaixo da cota por definição, logo não alerta antes do episódio. Isso não significa capacidade de detectar inícios zero por uma falha de implementação, e sim propriedade da regra.

Na MIN, rótulos de **treino** podem ser tratados com interpolação de lacunas internas de até três dias da própria janela, conforme contrato, mas a **avaliação** requer 122 dias observados completos de 01/08 a 30/11. g0 abrange E08–E12 do ano anterior; g1 E01/E02 do ano-alvo. O último ano maduro pode mudar entre grupos. A climatologia usa os anos de treino interno de cada grupo, excluindo anos de validação, de lacuna, imaturos e avaliados. A mediana é uma alternativa descritiva, sem promoção a hipótese primária. A referência dinâmica usa as amostras de treino F5F2 elegíveis e a média das anomalias por **amostra**, conforme código; a âncora vem de nível recente, portanto muda por emissão.

## Seleção, validação, congelamento e teste

As fórmulas e suporte foram fixados antes da avaliação externa pela D079. Não se ajustou α, arquitetura, épocas ou pesos. No desenvolvimento 2017–2022, os mesmos cortes e avaliador comuns permitiram comparar o papel das referências. F7 P0 conserva os parâmetros climatológicos T1; F7 P1 os recalcula causalmente a cada corte anual com a mesma fórmula e regras de suporte. As persistências são P0=P1 por construção. MAX externo 2023–2026 contém 5.476 pares por braço e 2.548 chuvosos; MIN completo 2023–2025 contém 21 emissões em apenas três anos independentes. A avaliação é pareada pelas mesmas chaves que os especializados; RMSE, MAE, MSE e viés são expressos em metros, metros quadrados para MSE. Não há teste formal MIN. Nenhuma previsão MIN 2026 foi congelada.

**Por quê e limites.** A persistência pergunta se o modelo supera o último nível/rótulo conhecido. A climatologia pergunta se supera um padrão histórico do alvo com treino anterior ao corte. A âncora + anomalia separa nível recente de desvio sazonal médio e serve de referência específica para a LSTM. Essas comparações evitam atribuir ganhos a arquitetura quando uma regra simples bastaria; entretanto, não demonstram estabilidade futura. O ano hidrológico MAX 2023 é parcial, a MIN tem n=3, cotas críticas são descritivas, e datum/*as-of*/FR03/D042 seguem pendentes. Evidências: contrato, código, recibos B0/F7, pares individuais e inventário SHA deste pacote.
