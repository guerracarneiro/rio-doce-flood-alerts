# Ficha metodológica — TimesFM 2.5 e 3.0

**Identidade.** TimesFM 2.5: FWF-D075, `google/timesfm-2.5-200m-pytorch`, revisão `1d952420…`, pesos SHA-256 `2f776efe…`, licença Apache-2.0. TimesFM 3.0: emenda FWF-D076 pós-resultados TF25, revisão `43046b85…`, pesos SHA `a7592b0a…`, licença não comercial restrita a pesquisa acadêmica nesta campanha; sem redistribuição de pesos ou uso produtivo. Contratos `workflow/config/ec2_timesfm_zs.yaml` e `_d076.yaml`; código `src/framework_unificado/ec2_timesfm_zs/{entradas,nucleo,modelo,avaliacao}.py` e `src/framework_unificado/ec2_f7_v1/tf_entradas.py`. P0/P1 externos são registrados nas runs de estágio F7 `fdef32a8…`/`a1806b2a…`, com previsões individuais em `dados_individuais/F7_PREVISOES_PAREADAS_*`; identidades de inferência individuais e Manifests estão na raiz privada TF/F7.

| Braço exato F7 | Entrada efetiva | Ajuste feito nesta campanha | MAX e MIN | Papel |
|---|---|---|---|---|
| `TF25_U` | nível histórico univariado | **Nenhum** no backbone | Ambos | Controle zero-shot |
| `TF25_XREG` (`TF25-P34-XREG`) | nível e P34 histórica + cenário climatológico futuro | Regressão auxiliar XReg **por origem**, sem fine-tuning do backbone | Ambos | Comparador especializado |
| `TF30_U` | nível histórico univariado | Nenhum | Ambos | Controle zero-shot TF3.0 |
| `TF30_P34_PAST` | nível e chuva P34 **somente passada**, alinhados | Nenhum | Ambos | Comparador multivariado nativo TF3.0 |

## O que foi previsto

O modelo foundation produz **trajetória diária pontual mediana**, não diretamente o máximo ou o mínimo. O histórico termina em D0−1; o passo 0 da trajetória corresponde a D0 e é descartado na MAX. `M̂(D0,h)=max{N̂(D0+1),…,N̂(D0+h)}`, h=1/3/7/15, com 16 passos até D0+15. Na MIN sazonal, `Ŝ(Y,e)` é o mínimo dos passos da trajetória que cobrem 01/08–30/11 do ano-alvo, com horizonte exato por emissão e ano bissexto. **Mínimo da trajetória de medianas diárias não é mediana da distribuição do mínimo.** A data física do mínimo não foi alvo validado. Não há saída LSTM MIN curta comparável nesta campanha.

## Dados, janelas e covariáveis

Fonte de desenvolvimento: snapshot D2B/D2A P34 `b7f3bbd2e60e`, 8.401 dias até 2022; externo F7 só usa prefixos anteriores a cada origem/emissão. Contextos candidatos TF25-U foram 365, 730 e 1024 dias **sem escolha pelo erro**; o contexto principal comum da comparação é **730 dias**, utilizado também pelos outros três braços. Há mínimo de 32 dias de nível observado para elegibilidade; lacunas internas do contexto são interpoladas somente entre pontos já disponíveis no histórico. Essa limpeza não consulta o alvo futuro. As 7 emissões MIN são E08–E12 de Y−1 e E01/E02 de Y. O par só é avaliado se a janela real 01/08–30/11 está completa; 2026 não está.

TF25-U usa apenas nível. TF25-XReg recebe `chuva_x`, somas 7/30/90 dias da P34 e climatologia mensal P34 futura ajustada somente antes do corte do fold (MAX) ou antes da emissão (MIN), nunca chuva futura observada. A regressão XReg do pacote TimesFM usa modo `xreg + timesfm`, ridge auxiliar **0,0**, alvo auxiliar normalizado por entrada, CPU e **lote 1** porque o pacote estima um beta compartilhado por lote; isso é ajuste local in-context, não treino do backbone. TF30-P34-PAST recebe `chuva_x` como `past_only_covariates` nos mesmos 730 dias, terminando em D0−1; não usa `past_future`. TF30-U é univariado. O regime A da TF30-P34-PAST indica ausência de chuva futura e não deve ser confundido com ausência de chuva passada.

## Arquitetura, seleção, validação e teste

Os pesos foundation são pré-treinados e **não** sofrem fine-tuning, Optuna, Early Stopping nem seleção de época nesta campanha. TF25 usa `ForecastConfig` com normalização de entrada, quantil 0,5 no índice 5, `force_flip_invariance`, `infer_is_positive=false`, lote univariado 32; XReg lote 1. TF30 usa quantil mediano índice 4, `use_symmetric_averaging`, `make_positive=false`, `use_znorm=false`, lote 1; a licença foi registrada por aceite individual para escopo acadêmico, sem autorização institucional presumida. Os pesos e código do pacote foram fixados por revisão e SHA nos contratos. Os horizontes foram derivados das trajetórias gravadas antes da avaliação; pares, métricas e replay estão nos recibos TF/F7 e nos Manifests. Diferenças de lote/GPU não devem ser apagadas por arredondamento; a réplica F7 é limitada pela tolerância de seu contrato.

O desenvolvimento 2017–2022 comparou os braços com LSTM/persistência em população comum; TF30 foi acrescido depois de TF25 sob emenda explícita. F7 usa as previsões sem nova seleção: 2023–2026 MAX, 5.476 pares/modelo (2023 hidrológico parcial; 2.548 pares chuvosos); MIN 2023–2025, 21 emissões em apenas três anos. Para TF25-U e TF30-U, **P0=P1 por construção**. Em MIN, todos os braços TimesFM são P0=P1; em MAX, a política climática/covariável do braço ajustável é atualizada por corte no P1, congelada em T1 no P0, sem alterar o backbone. Esta é a razão científica da comparação P0/P1 e não representa retreinamento do foundation model.

**Limites.** Exposição dos dados de pré-treinamento não verificada; TF3.0 restrito a pesquisa acadêmica não comercial; datum e *as-of* da série não verificados; benchmark externo retrospectivo e exploratório. O viés negativo MAX indica subestimação de cheias em vários braços e não autoriza uso operacional. A MIN tem só três anos independentes; nenhum modelo tem previsão MIN 2026 congelada. Não houve upload de dados, fine-tuning nem distribuição de pesos nesta auditoria. Ver contratos, código e Manifests privados para SHA literal de cada inferência.
