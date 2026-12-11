# Guia de modelos e procedimentos

**Como usar:** `CATALOGO_MODELOS_VARIANTES.csv` é o índice de **31 entradas**. As 21 entradas com `F7_P1_E_P0` correspondem a 10 braços MAX e 11 MIN observados nos CSVs F7; as demais são alternativas/controles de desenvolvimento ou um controle planejado não implementado. Uma entrada agrupada de pilotos LSTM representa três configurações do contrato base, identificadas no campo `modelo`. A presença em desenvolvimento não implica previsão externa. O agrupamento e a unidade por tarefa evitam ocultar resultados desfavoráveis.

| Família | O que / entrada | Como foi ajustado ou usado | Por que comparar | Ficha e prova |
|---|---|---|---|---|
| LSTM MAX | F4F2 A_clim/A, histórico 30×18 e forçante 16×3; F4F1 alternativa | F4T 24 trials, F4C 6 folds×3 sementes, ES e checkpoint; F6 F4F2, F7 P0/P1 | Memória temporal, chuva causal, restrição de máximos e regimes de informação | `02A`; YAML F6 e `modelos.py`/`amostras.py` |
| LSTM MIN | F5F2 52 semanas×17 + 8 estáticos, âncora; F5F1/G5 alternativas | F5T 32 trials, F5C 6×3, ES; F6 F5F2 por g0/g1, F7 P0/P1 | Anomalia sazonal e regularização com poucos anos | `02A`; YAML F5R/F6 |
| Ridge | R-U e R-NP por MAX/MIN; R-NP-clim só desenvolvimento | SVD determinístico, 17 α e 918 ajustes R4, R5 confirmação, R6 T1, F7 P0/P1 | Quantificar ganho de chuva e comparar com método linear | `02B`; R4 seleção JSON, YAML D077 |
| TimesFM 2.5 | U ou P34-XReg | Backbone zero-shot; XReg auxiliar local por origem | Comparar generalização foundation e covariável futura causal | `02C`; YAML D075, código `nucleo.py` |
| TimesFM 3.0 | U ou P34 passada | Backbone zero-shot sem fine-tuning, contexto 730 d | Comparar univariado e multivariado sem futuro | `02C`; overlay D076, licença acadêmica |
| Baselines | Persistência, climatologia média/mediana, âncora+anomalia | Fórmulas fechadas, suporte e maturação estritos | Mostrar referência ingênua e padrão histórico antes de atribuir ganho a modelos | `02D`; YAML D079, `baselines.py` |

**Etapas que não se confundem:** treinamento interno produz pesos/coeficientes; validação interna monitorou ES ou avaliou a grade; seleção no desenvolvimento ocorreu em 2017–2022; T1 congelou especificações e objetos; P1 reajustou por cortes anuais sem nova seleção; P0 manteve T1; F7 avaliou 2023–2026 MAX/2023–2025 MIN; F8 auditou sem novos modelos. TimesFM-U e persistência podem ter P0=P1 idênticos por construção. Ridge não tem ES; TimesFM não teve fine-tuning; a média de três métricas LSTM não é ensemble. Qualquer run individual não localizada no pacote é rastreada pelo Manifest privado de sua campanha, não inventada aqui.
